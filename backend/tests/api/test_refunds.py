import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.refund import Refund
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/refunds"
PAYMENTS = "/api/v1/payments"


def _token() -> str:
    return uuid.uuid4().hex[:10].upper()


def _phone() -> str:
    return f"09{uuid.uuid4().int % 100_000_000:08d}"


def _headers(user: User) -> dict:
    token = create_access_token(user.id, user.role)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def factory(db: Session):
    created = {"users": [], "customers": [], "bookings": []}

    def make_user(role: str = "ADMIN", is_active: bool = True) -> User:
        token = _token()
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Refund {role.title()} {token}",
            email=f"pytest.refund.{token.lower()}.{role.lower()}@example.com",
            phone=_phone(),
            password_hash=hash_password("Pytest-Passw0rd-123", rounds=4),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created["users"].append(user.id)
        return user

    def make_customer(user: User | None = None, **overrides) -> Customer:
        token = _token()
        values = {
            "full_name": (
                user.full_name
                if user
                else f"Pytest Refund Customer {token}"
            ),
            "phone": user.phone if user and user.phone else _phone(),
            "email": (
                user.email
                if user
                else f"pytest.refund.guest.{token.lower()}@example.com"
            ),
            "loyalty_class": None,
            "notes": None,
        }
        values.update(overrides)
        customer = Customer(
            id=uuid.uuid4(),
            user_id=user.id if user else None,
            **values,
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
        created["customers"].append(customer.id)
        return customer

    def make_booking(customer: Customer, **overrides) -> Booking:
        now = datetime.now(timezone.utc)
        values = {
            "customer_id": customer.id,
            "pickup_address": "Ha Noi",
            "destination": "Hai Phong",
            "departure_time": now + timedelta(days=1),
            "return_time": now + timedelta(days=2),
            "passenger_count": 20,
            "requested_seat_capacity": 29,
            "quoted_price": Decimal("2000.00"),
            "confirmed_price": Decimal("1500.00"),
            "status": "PENDING",
            "notes": None,
        }
        values.update(overrides)
        booking = Booking(id=uuid.uuid4(), **values)
        db.add(booking)
        db.commit()
        db.refresh(booking)
        created["bookings"].append(booking.id)
        return booking

    def make_payment(booking: Booking, **overrides) -> Payment:
        values = {
            "booking_id": booking.id,
            "amount": Decimal("1000.00"),
            "payment_method": f"cash-{_token()}",
            "payment_type": "payment",
            "payment_date": datetime.now(timezone.utc),
            "status": "PAID",
        }
        values.update(overrides)
        payment = Payment(id=uuid.uuid4(), **values)
        db.add(payment)
        db.commit()
        db.refresh(payment)
        return payment

    yield {
        "make_user": make_user,
        "make_customer": make_customer,
        "make_booking": make_booking,
        "make_payment": make_payment,
    }

    db.rollback()
    booking_ids = created["bookings"] or [uuid.uuid4()]
    payment_ids = [
        row[0]
        for row in db.query(Payment.id)
        .filter(Payment.booking_id.in_(booking_ids))
        .all()
    ]
    if payment_ids:
        db.query(Refund).filter(
            Refund.payment_id.in_(payment_ids)
        ).delete(synchronize_session=False)
        db.query(Payment).filter(Payment.id.in_(payment_ids)).delete(
            synchronize_session=False
        )
    db.query(Booking).filter(Booking.id.in_(booking_ids)).delete(
        synchronize_session=False
    )
    if created["customers"]:
        db.query(Customer).filter(
            Customer.id.in_(created["customers"])
        ).delete(synchronize_session=False)
    if created["users"]:
        db.query(User).filter(User.id.in_(created["users"])).delete(
            synchronize_session=False
        )
    db.commit()


def _create_refund(payment: Payment, amount, headers: dict) -> dict:
    response = client.post(
        BASE,
        json={"payment_id": str(payment.id), "amount": str(amount)},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def _patch_status(refund_id, status: str, headers: dict):
    return client.patch(
        f"{BASE}/{refund_id}/status",
        json={"status": status},
        headers=headers,
    )


def _payment_body(payment: Payment, headers: dict) -> dict:
    response = client.get(f"{PAYMENTS}/{payment.id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_create_refund_starts_pending(factory, db):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    headers = _headers(admin)

    body = _create_refund(payment, "400.00", headers)
    assert body["payment_id"] == str(payment.id)
    assert body["booking_id"] == str(booking.id)
    assert Decimal(body["amount"]) == Decimal("400.00")
    assert body["status"] == "PENDING"
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    detail = client.get(f"{BASE}/{body['id']}", headers=_headers(staff))
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "PENDING"

    # A new PENDING refund is committed but not actual refunded money.
    payment_body = _payment_body(payment, headers)
    assert Decimal(payment_body["refunded_amount"]) == Decimal("0.00")
    assert Decimal(payment_body["committed_refund_amount"]) == Decimal(
        "400.00"
    )
    assert Decimal(payment_body["remaining_refundable_amount"]) == Decimal(
        "600.00"
    )
    assert payment_body["status"] == "PAID"

    stored = db.query(Refund).filter(Refund.id == body["id"]).one()
    assert isinstance(stored.amount, Decimal)
    assert stored.amount == Decimal("400.00")
    assert Refund.__table__.c.amount.type.precision == 12
    assert Refund.__table__.c.amount.type.scale == 2


def test_create_refund_validation(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    headers = _headers(admin)
    valid = {"payment_id": str(payment.id), "amount": "100.00"}

    for amount in ("0", "-1", "1.001"):
        assert (
            client.post(
                BASE, json=valid | {"amount": amount}, headers=headers
            ).status_code
            == 422
        )

    for missing in ("payment_id", "amount"):
        body = dict(valid)
        body.pop(missing)
        assert client.post(BASE, json=body, headers=headers).status_code == 422

    assert (
        client.post(
            BASE,
            json=valid | {"payment_id": str(uuid.uuid4())},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            BASE,
            json=valid | {"payment_id": "not-a-uuid"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"unexpected_field": 1}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"status": "APPROVED"}, headers=headers
        ).status_code
        == 422
    )


def test_refund_status_transitions_and_terminal_states(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("10000.00"))
    headers = _headers(admin)

    # PENDING -> APPROVED -> SUCCEEDED
    first = _create_refund(payment, "100.00", headers)
    assert (
        _patch_status(first["id"], "SUCCEEDED", headers).status_code == 409
    )
    assert (
        _patch_status(first["id"], "APPROVED", headers).status_code == 200
    )
    assert (
        _patch_status(first["id"], "APPROVED", headers).status_code == 409
    )
    assert (
        _patch_status(first["id"], "SUCCEEDED", headers).status_code == 200
    )
    assert (
        _patch_status(first["id"], "FAILED", headers).status_code == 409
    )
    assert (
        _patch_status(first["id"], "REJECTED", headers).status_code == 409
    )

    # PENDING -> REJECTED is terminal.
    second = _create_refund(payment, "100.00", headers)
    assert (
        _patch_status(second["id"], "REJECTED", headers).status_code == 200
    )
    assert (
        _patch_status(second["id"], "APPROVED", headers).status_code == 409
    )
    assert (
        _patch_status(second["id"], "SUCCEEDED", headers).status_code == 409
    )

    # APPROVED -> FAILED is terminal.
    third = _create_refund(payment, "100.00", headers)
    assert (
        _patch_status(third["id"], "APPROVED", headers).status_code == 200
    )
    assert (
        _patch_status(third["id"], "FAILED", headers).status_code == 200
    )
    assert (
        _patch_status(third["id"], "APPROVED", headers).status_code == 409
    )
    assert (
        _patch_status(third["id"], "SUCCEEDED", headers).status_code == 409
    )

    # Unknown targets are rejected by validation, not applied.
    assert (
        _patch_status(first["id"], "CANCELLED", headers).status_code == 422
    )
    assert _patch_status(first["id"], "PENDING", headers).status_code == 422
    assert _patch_status(first["id"], "   ", headers).status_code == 422

    # Target values are normalized to uppercase.
    fourth = _create_refund(payment, "100.00", headers)
    assert (
        _patch_status(fourth["id"], "approved", headers).status_code == 200
    )

    assert (
        client.patch(
            f"{BASE}/{uuid.uuid4()}/status",
            json={"status": "APPROVED"},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{BASE}/not-a-uuid/status",
            json={"status": "APPROVED"},
            headers=headers,
        ).status_code
        == 422
    )


def test_over_refund_is_blocked_and_rejected_releases_hold(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    headers = _headers(admin)

    first = _create_refund(payment, "600.00", headers)

    over = client.post(
        BASE,
        json={"payment_id": str(payment.id), "amount": "500.00"},
        headers=headers,
    )
    assert over.status_code == 409, over.text
    assert "remaining refundable" in over.json()["detail"]

    listing = client.get(
        BASE, params={"payment_id": str(payment.id)}, headers=headers
    )
    assert listing.status_code == 200, listing.text
    assert listing.json()["total"] == 1

    assert (
        _patch_status(first["id"], "REJECTED", headers).status_code == 200
    )

    second = _create_refund(payment, "1000.00", headers)

    over_again = client.post(
        BASE,
        json={"payment_id": str(payment.id), "amount": "0.01"},
        headers=headers,
    )
    assert over_again.status_code == 409, over_again.text

    payment_body = _payment_body(payment, headers)
    assert Decimal(payment_body["committed_refund_amount"]) == Decimal(
        "1000.00"
    )
    assert Decimal(payment_body["refunded_amount"]) == Decimal("0.00")
    assert Decimal(payment_body["remaining_refundable_amount"]) == Decimal(
        "0.00"
    )
    assert payment_body["status"] == "PAID"

    assert (
        _patch_status(second["id"], "APPROVED", headers).status_code == 200
    )
    assert (
        _patch_status(second["id"], "SUCCEEDED", headers).status_code == 200
    )

    payment_body = _payment_body(payment, headers)
    assert Decimal(payment_body["refunded_amount"]) == Decimal("1000.00")
    assert payment_body["status"] == "REFUNDED"

    fully_refunded = client.post(
        BASE,
        json={"payment_id": str(payment.id), "amount": "1.00"},
        headers=headers,
    )
    assert fully_refunded.status_code == 409, fully_refunded.text


def test_pending_approved_rejected_failed_are_not_actual_refunds(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    headers = _headers(admin)

    pending = _create_refund(payment, "200.00", headers)
    approved = _create_refund(payment, "100.00", headers)
    rejected = _create_refund(payment, "50.00", headers)
    failed = _create_refund(payment, "70.00", headers)

    assert (
        _patch_status(approved["id"], "APPROVED", headers).status_code == 200
    )
    assert (
        _patch_status(rejected["id"], "REJECTED", headers).status_code == 200
    )
    assert (
        _patch_status(failed["id"], "APPROVED", headers).status_code == 200
    )
    assert (
        _patch_status(failed["id"], "FAILED", headers).status_code == 200
    )

    body = _payment_body(payment, headers)
    # PENDING + APPROVED are committed, but nothing has actually been refunded.
    assert Decimal(body["committed_refund_amount"]) == Decimal("300.00")
    assert Decimal(body["refunded_amount"]) == Decimal("0.00")
    assert Decimal(body["remaining_refundable_amount"]) == Decimal("700.00")
    assert body["status"] == "PAID"

    assert (
        _patch_status(pending["id"], "APPROVED", headers).status_code == 200
    )
    body = _payment_body(payment, headers)
    assert Decimal(body["refunded_amount"]) == Decimal("0.00")
    assert body["status"] == "PAID"

    assert (
        _patch_status(pending["id"], "SUCCEEDED", headers).status_code == 200
    )
    body = _payment_body(payment, headers)
    assert Decimal(body["refunded_amount"]) == Decimal("200.00")
    assert Decimal(body["committed_refund_amount"]) == Decimal("300.00")
    assert Decimal(body["remaining_refundable_amount"]) == Decimal("700.00")
    assert body["status"] == "PARTIALLY_REFUNDED"

    assert (
        _patch_status(approved["id"], "SUCCEEDED", headers).status_code == 200
    )
    body = _payment_body(payment, headers)
    assert Decimal(body["refunded_amount"]) == Decimal("300.00")
    # REJECTED and FAILED stay excluded from both committed and actual.
    assert Decimal(body["committed_refund_amount"]) == Decimal("300.00")

    top_up = _create_refund(payment, "700.00", headers)
    assert (
        _patch_status(top_up["id"], "APPROVED", headers).status_code == 200
    )
    assert (
        _patch_status(top_up["id"], "SUCCEEDED", headers).status_code == 200
    )
    body = _payment_body(payment, headers)
    assert Decimal(body["refunded_amount"]) == Decimal("1000.00")
    assert Decimal(body["committed_refund_amount"]) == Decimal("1000.00")
    assert body["status"] == "REFUNDED"


def test_payment_status_recalculated_only_from_succeeded(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](
        booking, amount=Decimal("1000.00"), status="SETTLED"
    )
    headers = _headers(admin)

    first = _create_refund(payment, "400.00", headers)
    assert _payment_body(payment, headers)["status"] == "SETTLED"

    assert (
        _patch_status(first["id"], "APPROVED", headers).status_code == 200
    )
    assert _payment_body(payment, headers)["status"] == "SETTLED"

    rejected = _create_refund(payment, "100.00", headers)
    assert (
        _patch_status(rejected["id"], "REJECTED", headers).status_code == 200
    )
    assert _payment_body(payment, headers)["status"] == "SETTLED"

    assert (
        _patch_status(first["id"], "SUCCEEDED", headers).status_code == 200
    )
    assert (
        _payment_body(payment, headers)["status"] == "PARTIALLY_REFUNDED"
    )

    # A manual operator value is allowed and is only replaced again when a
    # refund actually succeeds.
    assert (
        client.patch(
            f"{PAYMENTS}/{payment.id}/status",
            json={"status": "SETTLED"},
            headers=headers,
        ).status_code
        == 200
    )
    second = _create_refund(payment, "600.00", headers)
    assert _payment_body(payment, headers)["status"] == "SETTLED"

    assert (
        _patch_status(second["id"], "APPROVED", headers).status_code == 200
    )
    assert _payment_body(payment, headers)["status"] == "SETTLED"

    assert (
        _patch_status(second["id"], "SUCCEEDED", headers).status_code == 200
    )
    assert _payment_body(payment, headers)["status"] == "REFUNDED"


def test_transaction_rollback_leaves_no_partial_rows(factory, db):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    headers = _headers(admin)

    over = client.post(
        BASE,
        json={"payment_id": str(payment.id), "amount": "1000.01"},
        headers=headers,
    )
    assert over.status_code == 409, over.text
    assert (
        db.query(Refund)
        .filter(Refund.payment_id == payment.id)
        .count()
        == 0
    )

    missing = client.post(
        BASE,
        json={"payment_id": str(uuid.uuid4()), "amount": "10.00"},
        headers=headers,
    )
    assert missing.status_code == 404, missing.text

    refund = _create_refund(payment, "100.00", headers)
    invalid = _patch_status(refund["id"], "SUCCEEDED", headers)
    assert invalid.status_code == 409, invalid.text
    db.expire_all()
    stored = db.query(Refund).filter(Refund.id == refund["id"]).one()
    assert stored.status == "PENDING"
    assert _payment_body(payment, headers)["status"] == "PAID"


def test_refund_limit_is_per_payment(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    first_payment = factory["make_payment"](
        booking, amount=Decimal("1000.00")
    )
    second_payment = factory["make_payment"](
        booking, amount=Decimal("1000.00")
    )
    headers = _headers(admin)

    first_refund = _create_refund(first_payment, "1000.00", headers)
    second_refund = _create_refund(second_payment, "1000.00", headers)
    assert first_refund["payment_id"] == str(first_payment.id)
    assert second_refund["payment_id"] == str(second_payment.id)

    over = client.post(
        BASE,
        json={"payment_id": str(first_payment.id), "amount": "0.01"},
        headers=headers,
    )
    assert over.status_code == 409, over.text

    assert Decimal(
        _payment_body(first_payment, headers)["committed_refund_amount"]
    ) == Decimal("1000.00")
    assert Decimal(
        _payment_body(second_payment, headers)["committed_refund_amount"]
    ) == Decimal("1000.00")


def test_list_filters_and_pagination(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    other_booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    other_payment = factory["make_payment"](
        other_booking, amount=Decimal("1000.00")
    )
    headers = _headers(admin)

    pending = _create_refund(payment, "100.00", headers)
    approved = _create_refund(payment, "100.00", headers)
    other = _create_refund(other_payment, "100.00", headers)
    assert (
        _patch_status(approved["id"], "APPROVED", headers).status_code == 200
    )

    by_payment = client.get(
        BASE, params={"payment_id": str(payment.id)}, headers=headers
    )
    assert by_payment.status_code == 200, by_payment.text
    assert by_payment.json()["total"] == 2
    assert {item["id"] for item in by_payment.json()["items"]} == {
        pending["id"],
        approved["id"],
    }

    by_booking = client.get(
        BASE, params={"booking_id": str(booking.id)}, headers=headers
    )
    assert by_booking.status_code == 200, by_booking.text
    assert by_booking.json()["total"] == 2

    by_status = client.get(
        BASE,
        params={"booking_id": str(booking.id), "status": "approved"},
        headers=headers,
    )
    assert by_status.status_code == 200, by_status.text
    assert by_status.json()["total"] == 1
    assert by_status.json()["items"][0]["id"] == approved["id"]

    page = client.get(
        BASE,
        params={"payment_id": str(payment.id), "skip": 1, "limit": 1},
        headers=headers,
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 2
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1

    all_refunds = client.get(BASE, headers=headers)
    assert all_refunds.status_code == 200, all_refunds.text
    assert all_refunds.json()["total"] == 3
    assert any(
        item["id"] == other["id"] for item in all_refunds.json()["items"]
    )

    assert (
        client.get(
            BASE, params={"limit": 0}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.get(
            BASE, params={"payment_id": "not-a-uuid"}, headers=headers
        ).status_code
        == 422
    )


def test_concurrent_refund_creation_respects_limit(factory, db):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    token = create_access_token(admin.id, admin.role)
    workers = 4
    barrier = Barrier(workers)

    def create_refund(_):
        barrier.wait(timeout=20)
        with TestClient(app) as thread_client:
            response = thread_client.post(
                BASE,
                json={
                    "payment_id": str(payment.id),
                    "amount": "400.00",
                },
                headers={"Authorization": f"Bearer {token}"},
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=workers) as executor:
        codes = list(executor.map(create_refund, range(workers)))

    assert sorted(codes) == [201, 201, 409, 409], codes

    db.expire_all()
    refunds = (
        db.query(Refund).filter(Refund.payment_id == payment.id).all()
    )
    assert len(refunds) == 2
    total = (
        db.query(func.coalesce(func.sum(Refund.amount), 0))
        .filter(
            Refund.payment_id == payment.id,
            Refund.status.in_(("PENDING", "APPROVED", "SUCCEEDED")),
        )
        .scalar()
    )
    assert Decimal(total) == Decimal("800.00")
    assert Decimal(total) <= payment.amount


def test_concurrent_refund_approval_is_serialized(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, amount=Decimal("1000.00"))
    headers = _headers(admin)
    refund = _create_refund(payment, "500.00", headers)
    token = create_access_token(admin.id, admin.role)
    barrier = Barrier(2)

    def approve(_):
        barrier.wait(timeout=20)
        with TestClient(app) as thread_client:
            response = thread_client.patch(
                f"{BASE}/{refund['id']}/status",
                json={"status": "APPROVED"},
                headers={"Authorization": f"Bearer {token}"},
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        codes = list(executor.map(approve, range(2)))

    assert sorted(codes) == [200, 409], codes
    assert (
        client.get(f"{BASE}/{refund['id']}", headers=headers).json()[
            "status"
        ]
        == "APPROVED"
    )


def test_authorization_and_customer_isolation(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    customer_user = factory["make_user"]("CUSTOMER")
    customer = factory["make_customer"](customer_user)
    driver_user = factory["make_user"]("DRIVER")
    booking = factory["make_booking"](customer)
    payment = factory["make_payment"](booking)
    headers = _headers(admin)
    refund = _create_refund(payment, "100.00", headers)
    valid = {"payment_id": str(payment.id), "amount": "10.00"}

    assert client.get(BASE).status_code == 401
    assert client.get(f"{BASE}/{refund['id']}").status_code == 401
    assert client.post(BASE, json=valid).status_code == 401
    assert (
        client.patch(
            f"{BASE}/{refund['id']}/status", json={"status": "APPROVED"}
        ).status_code
        == 401
    )

    for user in (customer_user, driver_user):
        user_headers = _headers(user)
        assert client.get(BASE, headers=user_headers).status_code == 403
        assert (
            client.get(
                f"{BASE}/{refund['id']}", headers=user_headers
            ).status_code
            == 403
        )
        assert (
            client.post(BASE, json=valid, headers=user_headers).status_code
            == 403
        )
        assert (
            client.patch(
                f"{BASE}/{refund['id']}/status",
                json={"status": "APPROVED"},
                headers=user_headers,
            ).status_code
            == 403
        )
        # The documented finance API also denies payment reads to non-staff.
        assert (
            client.get("/api/v1/payments", headers=user_headers).status_code
            == 403
        )

    assert (
        client.get(f"{BASE}/{refund['id']}", headers=_headers(staff)).json()[
            "status"
        ]
        == "PENDING"
    )
    assert client.get(BASE, headers=_headers(staff)).status_code == 200
    assert (
        client.post(BASE, json=valid, headers=_headers(staff)).status_code
        == 201
    )
    assert (
        client.patch(
            f"{BASE}/{refund['id']}/status",
            json={"status": "APPROVED"},
            headers=_headers(staff),
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"{BASE}/{uuid.uuid4()}", headers=_headers(staff)
        ).status_code
        == 404
    )


def test_regressions_previous_modules(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)

    for path in ("/api/v1/vehicles/", "/api/v1/drivers", "/api/v1/customers"):
        assert client.get(path, headers=headers).status_code == 200, path
    assert client.get("/api/v1/bookings", headers=headers).status_code == 200
    assert client.get("/api/v1/trips", headers=headers).status_code == 200
    assert (
        client.get("/api/v1/schedules", headers=headers).status_code == 200
    )
    assert (
        client.get("/api/v1/price-rules", headers=headers).status_code
        == 200
    )

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    assert me.json()["role"] == "STAFF"

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": staff.email, "password": "wrong"},
    )
    assert bad_login.status_code == 401

    assert (
        client.get("/api/v1/payments", headers=_headers(admin)).status_code
        == 200
    )
    assert client.get(BASE, headers=_headers(admin)).status_code == 200
