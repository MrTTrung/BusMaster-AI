import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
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
BASE = "/api/v1/payments"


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
            full_name=f"Pytest Payment {role.title()} {token}",
            email=f"pytest.payment.{token.lower()}.{role.lower()}@example.com",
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
                else f"Pytest Payment Customer {token}"
            ),
            "phone": user.phone if user and user.phone else _phone(),
            "email": (
                user.email
                if user
                else f"pytest.payment.guest.{token.lower()}@example.com"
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
            "quoted_price": Decimal("1234567890.12"),
            "confirmed_price": Decimal("0.01"),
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


def _payload(booking: Booking, **overrides) -> dict:
    values = {
        "booking_id": str(booking.id),
        "amount": "1000.00",
        "payment_method": "cash",
        "payment_type": "payment",
        "payment_date": datetime.now(timezone.utc).isoformat(),
        "status": "PAID",
    }
    values.update(overrides)
    return values


def test_create_and_get_payment(factory, db):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    booking = factory["make_booking"](factory["make_customer"]())

    response = client.post(
        BASE, json=_payload(booking), headers=_headers(admin)
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["booking_id"] == str(booking.id)
    assert Decimal(body["amount"]) == Decimal("1000.00")
    assert body["payment_method"] == "cash"
    assert body["payment_type"] == "payment"
    assert body["status"] == "PAID"
    assert Decimal(body["refunded_amount"]) == Decimal("0.00")
    assert Decimal(body["committed_refund_amount"]) == Decimal("0.00")
    assert Decimal(body["remaining_refundable_amount"]) == Decimal("1000.00")
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    detail = client.get(f"{BASE}/{body['id']}", headers=_headers(staff))
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == body["id"]
    assert Decimal(detail.json()["amount"]) == Decimal("1000.00")

    stored = db.query(Payment).filter(Payment.id == body["id"]).one()
    assert isinstance(stored.amount, Decimal)
    assert stored.amount == Decimal("1000.00")
    assert Payment.__table__.c.amount.type.precision == 12
    assert Payment.__table__.c.amount.type.scale == 2


def test_create_validation(factory):
    admin = factory["make_user"]("ADMIN")
    booking = factory["make_booking"](factory["make_customer"]())
    headers = _headers(admin)
    valid = _payload(booking)

    for missing in (
        "booking_id",
        "amount",
        "payment_method",
        "payment_type",
        "payment_date",
        "status",
    ):
        body = dict(valid)
        body.pop(missing)
        assert client.post(BASE, json=body, headers=headers).status_code == 422

    for amount in ("0", "-1", "1.001"):
        assert (
            client.post(
                BASE, json=valid | {"amount": amount}, headers=headers
            ).status_code
            == 422
        )

    for field in ("payment_method", "payment_type", "status"):
        assert (
            client.post(
                BASE, json=valid | {field: "   "}, headers=headers
            ).status_code
            == 422
        )

    assert (
        client.post(
            BASE,
            json=valid | {"booking_id": str(uuid.uuid4())},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.post(
            BASE,
            json=valid | {"booking_id": "not-a-uuid"},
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


def test_list_filters_search_and_pagination(factory):
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)
    tag = _token()
    customer_a = factory["make_customer"](
        full_name=f"Pytest Payment Alpha {tag}"
    )
    customer_b = factory["make_customer"](
        full_name=f"Pytest Payment Beta {tag}"
    )
    booking_a = factory["make_booking"](
        customer_a, destination=f"Search-Alpha-{tag}"
    )
    booking_b = factory["make_booking"](
        customer_b, destination=f"Search-Beta-{tag}"
    )

    p1 = factory["make_payment"](booking_a, status="PAID")
    p2 = factory["make_payment"](booking_a, status="SETTLED")
    p3 = factory["make_payment"](booking_a, status="PAID")
    p4 = factory["make_payment"](booking_b, status="PAID")

    by_booking = client.get(
        BASE, params={"booking_id": str(booking_a.id)}, headers=headers
    )
    assert by_booking.status_code == 200, by_booking.text
    assert by_booking.json()["total"] == 3
    assert {item["id"] for item in by_booking.json()["items"]} == {
        str(p1.id),
        str(p2.id),
        str(p3.id),
    }

    by_status = client.get(
        BASE,
        params={"booking_id": str(booking_a.id), "status": "paid"},
        headers=headers,
    )
    assert by_status.status_code == 200, by_status.text
    assert by_status.json()["total"] == 2
    assert {item["id"] for item in by_status.json()["items"]} == {
        str(p1.id),
        str(p3.id),
    }

    by_search = client.get(
        BASE, params={"search": f"Search-Alpha-{tag}"}, headers=headers
    )
    assert by_search.status_code == 200, by_search.text
    assert by_search.json()["total"] == 3

    by_customer = client.get(
        BASE, params={"search": f"Alpha {tag}"}, headers=headers
    )
    assert by_customer.status_code == 200, by_customer.text
    assert by_customer.json()["total"] == 3

    by_method = client.get(
        BASE, params={"search": p4.payment_method}, headers=headers
    )
    assert by_method.status_code == 200, by_method.text
    assert by_method.json()["total"] == 1
    assert by_method.json()["items"][0]["id"] == str(p4.id)

    page = client.get(
        BASE,
        params={
            "booking_id": str(booking_a.id),
            "skip": 1,
            "limit": 1,
        },
        headers=headers,
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 3
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1

    assert (
        client.get(
            BASE, params={"limit": 0}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.get(
            BASE, params={"booking_id": "not-a-uuid"}, headers=headers
        ).status_code
        == 422
    )


def test_patch_payment_status(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    booking = factory["make_booking"](factory["make_customer"]())
    payment = factory["make_payment"](booking, status="PAID")
    headers = _headers(admin)

    changed = client.patch(
        f"{BASE}/{payment.id}/status",
        json={"status": "SETTLED"},
        headers=headers,
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["status"] == "SETTLED"

    assert (
        client.patch(
            f"{BASE}/{payment.id}/status",
            json={"status": "   "},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{payment.id}/status", json={}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{payment.id}/status",
            json={"status": "X" * 31},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{uuid.uuid4()}/status",
            json={"status": "SETTLED"},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{BASE}/not-a-uuid/status",
            json={"status": "SETTLED"},
            headers=headers,
        ).status_code
        == 422
    )

    staff_changed = client.patch(
        f"{BASE}/{payment.id}/status",
        json={"status": "PAID"},
        headers=_headers(staff),
    )
    assert staff_changed.status_code == 200, staff_changed.text


def test_authorization_and_customer_isolation(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    customer_user = factory["make_user"]("CUSTOMER")
    customer = factory["make_customer"](customer_user)
    driver_user = factory["make_user"]("DRIVER")
    booking = factory["make_booking"](customer)
    payment = factory["make_payment"](booking)
    payload = _payload(booking)

    assert client.get(BASE).status_code == 401
    assert client.get(f"{BASE}/{payment.id}").status_code == 401
    assert client.post(BASE, json=payload).status_code == 401
    assert (
        client.patch(
            f"{BASE}/{payment.id}/status", json={"status": "X"}
        ).status_code
        == 401
    )
    assert (
        client.get(
            BASE, headers={"Authorization": "Bearer not-a-real-token"}
        ).status_code
        == 401
    )

    for user in (customer_user, driver_user):
        headers = _headers(user)
        # The documented finance API allows only ADMIN and STAFF, so a
        # customer cannot even read payments for their own booking.
        assert client.get(BASE, headers=headers).status_code == 403
        assert (
            client.get(
                f"{BASE}/{payment.id}", headers=headers
            ).status_code
            == 403
        )
        assert (
            client.post(BASE, json=payload, headers=headers).status_code
            == 403
        )
        assert (
            client.patch(
                f"{BASE}/{payment.id}/status",
                json={"status": "SETTLED"},
                headers=headers,
            ).status_code
            == 403
        )

    assert client.get(BASE, headers=_headers(staff)).status_code == 200
    assert client.get(BASE, headers=_headers(admin)).status_code == 200
    assert (
        client.get(
            f"{BASE}/{payment.id}", headers=_headers(staff)
        ).status_code
        == 200
    )
    assert (
        client.post(BASE, json=payload, headers=_headers(staff)).status_code
        == 201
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

    # Payment endpoints still work after the regression reads.
    assert client.get(BASE, headers=headers).status_code == 200
    assert (
        client.get(
            "/api/v1/refunds", headers=_headers(admin)
        ).status_code
        == 200
    )


def test_create_rejects_refund_derived_status(factory, db):
    """TASK 18.1.1: a new payment cannot start as REFUNDED/PARTIALLY_REFUNDED.

    Those values are written only by the refund service; the refund workflow,
    PATCH /status and the absence of a default/enum are unchanged.
    """
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)
    booking = factory["make_booking"](factory["make_customer"]())
    valid = _payload(booking)

    for status in (
        "REFUNDED",
        "PARTIALLY_REFUNDED",
        "refunded",
        "  Partially_Refunded  ",
    ):
        response = client.post(
            BASE, json=valid | {"status": status}, headers=headers
        )
        assert response.status_code == 422, (status, response.text)
        locs = [tuple(e["loc"]) for e in response.json()["detail"]]
        assert ("body", "status") in locs
    # Nothing was written for the rejected requests.
    assert (
        db.query(Payment).filter(Payment.booking_id == booking.id).count()
        == 0
    )

    # Other free-text values are still accepted as-is (no enum, no default).
    for status in ("PAID", "Đã thu", "REFUND_PENDING"):
        created = client.post(
            BASE, json=valid | {"status": status}, headers=headers
        )
        assert created.status_code == 201, created.text
        assert created.json()["status"] == status

    # TASK 18 BUG-01: PATCH /status rejects the same values (it used to
    # accept them, which let a payment look refunded without any refund).
    payment = factory["make_payment"](booking, status="PAID")
    patched = client.patch(
        f"{BASE}/{payment.id}/status",
        json={"status": "REFUNDED"},
        headers=headers,
    )
    assert patched.status_code == 422, patched.text
    db.refresh(payment)
    assert payment.status == "PAID"
