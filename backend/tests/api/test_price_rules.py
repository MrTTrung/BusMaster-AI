import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.price_rule import PriceRule
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/price-rules"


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
    created = {"users": [], "customers": [], "bookings": [], "price_rules": []}

    def make_user(role: str = "ADMIN", is_active: bool = True) -> User:
        token = _token()
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Pricing {role.title()} {token}",
            email=f"pytest.pricing.{token.lower()}.{role.lower()}@example.com",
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
                else f"Pytest Pricing Customer {token}"
            ),
            "phone": user.phone if user and user.phone else _phone(),
            "email": (
                user.email
                if user
                else f"pytest.pricing.guest.{token.lower()}@example.com"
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
            # Numeric(12, 2) money columns. The exact values are used to
            # prove price-rule CRUD does not rewrite booking prices.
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

    def make_price_rule(**overrides) -> PriceRule:
        values = {
            "vehicle_type": f"PytestCoach{_token()}",
            "seat_capacity": None,
            "rule_payload": {"note": "opaque pytest payload"},
            "is_active": True,
            "effective_from": None,
            "effective_to": None,
        }
        values.update(overrides)
        rule = PriceRule(id=uuid.uuid4(), **values)
        db.add(rule)
        db.commit()
        db.refresh(rule)
        created["price_rules"].append(rule.id)
        return rule

    yield {
        "make_user": make_user,
        "make_customer": make_customer,
        "make_booking": make_booking,
        "make_price_rule": make_price_rule,
    }

    db.rollback()
    # API-created rules are not registered in `created`, so the pytest-only
    # selector markers are also matched. Test capacities are far above any
    # real bus seat capacity.
    db.query(PriceRule).filter(
        or_(
            PriceRule.id.in_(created["price_rules"] or [uuid.uuid4()]),
            PriceRule.vehicle_type.like("PytestCoach%"),
            PriceRule.seat_capacity >= 100_000,
        )
    ).delete(synchronize_session=False)
    if created["bookings"]:
        db.query(Booking).filter(
            Booking.id.in_(created["bookings"])
        ).delete(synchronize_session=False)
    if created["customers"]:
        db.query(Customer).filter(
            Customer.id.in_(created["customers"])
        ).delete(synchronize_session=False)
    if created["users"]:
        db.query(User).filter(User.id.in_(created["users"])).delete(
            synchronize_session=False
        )
    db.commit()


def _payload(**overrides) -> dict:
    values = {
        "vehicle_type": f"PytestCoach{_token()}",
        "rule_payload": {"note": "opaque", "nested": {"flag": True}},
        "is_active": True,
    }
    values.update(overrides)
    return values


def test_create_and_get_price_rule(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    vehicle_type = f"PytestCoach{_token()}"
    payload = _payload(
        vehicle_type=vehicle_type,
        rule_payload={
            "reference": "opaque",
            "amount_text": "1500000.50",
        },
        is_active=True,
        effective_from="2026-01-01",
        effective_to="2026-12-31",
    )

    response = client.post(BASE, json=payload, headers=_headers(admin))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["vehicle_type"] == vehicle_type
    assert body["seat_capacity"] is None
    assert body["rule_payload"] == payload["rule_payload"]
    assert body["is_active"] is True
    assert body["effective_from"] == "2026-01-01"
    assert body["effective_to"] == "2026-12-31"
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    detail = client.get(f"{BASE}/{body['id']}", headers=_headers(staff))
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == body["id"]
    assert detail.json()["rule_payload"] == payload["rule_payload"]


def test_create_seat_capacity_rule(factory):
    admin = factory["make_user"]("ADMIN")
    capacity = 100_000 + (uuid.uuid4().int % 800_000)

    response = client.post(
        BASE,
        json=_payload(
            vehicle_type=None,
            seat_capacity=capacity,
            is_active=False,
        ),
        headers=_headers(admin),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["vehicle_type"] is None
    assert body["seat_capacity"] == capacity
    assert body["is_active"] is False
    assert body["effective_from"] is None
    assert body["effective_to"] is None


def test_create_validation(factory):
    admin = factory["make_user"]("ADMIN")
    headers = _headers(admin)
    valid = _payload()

    assert (
        client.post(
            BASE,
            json=valid | {"vehicle_type": None},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE,
            json=valid | {"seat_capacity": 29},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"vehicle_type": "   "}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"seat_capacity": 0}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE,
            json=valid | {"effective_from": "2026-06-01", "effective_to": "2026-05-01"},
            headers=headers,
        ).status_code
        == 422
    )

    missing_payload = dict(valid)
    missing_payload.pop("rule_payload")
    assert (
        client.post(BASE, json=missing_payload, headers=headers).status_code
        == 422
    )

    missing_active = dict(valid)
    missing_active.pop("is_active")
    assert (
        client.post(BASE, json=missing_active, headers=headers).status_code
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
            BASE, json=valid | {"rule_payload": "not-an-object"}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"rule_payload": None}, headers=headers
        ).status_code
        == 422
    )


def test_update_and_patch_status(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    rule = factory["make_price_rule"]()
    headers = _headers(admin)
    capacity = 200_000 + (uuid.uuid4().int % 700_000)

    updated = client.put(
        f"{BASE}/{rule.id}",
        json={
            "vehicle_type": None,
            "seat_capacity": capacity,
            "rule_payload": {"changed": True, "nested": [1, 2, 3]},
            "is_active": False,
            "effective_from": "2026-02-01",
            "effective_to": "2026-03-01",
        },
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["vehicle_type"] is None
    assert body["seat_capacity"] == capacity
    assert body["rule_payload"] == {"changed": True, "nested": [1, 2, 3]}
    assert body["is_active"] is False
    assert body["effective_from"] == "2026-02-01"
    assert body["effective_to"] == "2026-03-01"

    # Partial update merges with the stored row.
    partial = client.put(
        f"{BASE}/{rule.id}",
        json={"rule_payload": {"partial": True}},
        headers=headers,
    )
    assert partial.status_code == 200, partial.text
    assert partial.json()["rule_payload"] == {"partial": True}
    assert partial.json()["seat_capacity"] == capacity
    assert partial.json()["effective_to"] == "2026-03-01"

    # Stored effective_to is used when only effective_from is supplied.
    conflicting_from = client.put(
        f"{BASE}/{rule.id}",
        json={"effective_from": "2026-04-01"},
        headers=headers,
    )
    assert conflicting_from.status_code == 422, conflicting_from.text

    # Setting the selector that is already occupied breaks the XOR.
    both_selectors = client.put(
        f"{BASE}/{rule.id}",
        json={"vehicle_type": "PytestBus"},
        headers=headers,
    )
    assert both_selectors.status_code == 422, both_selectors.text

    null_payload = client.put(
        f"{BASE}/{rule.id}",
        json={"rule_payload": None},
        headers=headers,
    )
    assert null_payload.status_code == 422, null_payload.text

    missing = client.put(
        f"{BASE}/{uuid.uuid4()}",
        json={"is_active": True},
        headers=headers,
    )
    assert missing.status_code == 404, missing.text

    assert (
        client.put(
            f"{BASE}/not-a-uuid", json={"is_active": True}, headers=headers
        ).status_code
        == 422
    )

    for flag in (True, False):
        response = client.patch(
            f"{BASE}/{rule.id}/status",
            json={"is_active": flag},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["is_active"] is flag

    assert (
        client.patch(
            f"{BASE}/{rule.id}/status", json={}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{rule.id}/status",
            json={"is_active": None},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{uuid.uuid4()}/status",
            json={"is_active": True},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{BASE}/not-a-uuid/status",
            json={"is_active": True},
            headers=headers,
        ).status_code
        == 422
    )

    # Staff may read but not manage.
    assert (
        client.put(
            f"{BASE}/{rule.id}",
            json={"is_active": True},
            headers=_headers(staff),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{BASE}/{rule.id}/status",
            json={"is_active": True},
            headers=_headers(staff),
        ).status_code
        == 403
    )


def test_list_filters_and_pagination(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    token = _token()
    vehicle_type = f"PytestCoach{token}"
    other_type = f"PytestCoachOther{_token()}"
    capacity = 300_000 + (uuid.uuid4().int % 600_000)

    rules = [
        factory["make_price_rule"](
            vehicle_type=vehicle_type, is_active=True
        ),
        factory["make_price_rule"](
            vehicle_type=vehicle_type, is_active=False
        ),
        factory["make_price_rule"](
            vehicle_type=vehicle_type, is_active=True
        ),
        factory["make_price_rule"](
            vehicle_type=None,
            seat_capacity=capacity,
            is_active=True,
        ),
        factory["make_price_rule"](
            vehicle_type=other_type, is_active=True
        ),
    ]

    by_type = client.get(
        BASE,
        params={"vehicle_type": vehicle_type.lower()},
        headers=_headers(staff),
    )
    assert by_type.status_code == 200, by_type.text
    assert by_type.json()["total"] == 3

    by_active = client.get(
        BASE,
        params={"vehicle_type": vehicle_type, "is_active": "true"},
        headers=_headers(staff),
    )
    assert by_active.status_code == 200, by_active.text
    assert by_active.json()["total"] == 2
    assert {item["id"] for item in by_active.json()["items"]} == {
        str(rules[0].id),
        str(rules[2].id),
    }

    by_inactive = client.get(
        BASE,
        params={"vehicle_type": vehicle_type, "is_active": "false"},
        headers=_headers(admin),
    )
    assert by_inactive.status_code == 200, by_inactive.text
    assert by_inactive.json()["total"] == 1
    assert by_inactive.json()["items"][0]["id"] == str(rules[1].id)

    by_capacity = client.get(
        BASE,
        params={"seat_capacity": capacity},
        headers=_headers(staff),
    )
    assert by_capacity.status_code == 200, by_capacity.text
    assert by_capacity.json()["total"] == 1
    assert by_capacity.json()["items"][0]["id"] == str(rules[3].id)

    page = client.get(
        BASE,
        params={
            "vehicle_type": vehicle_type,
            "skip": 1,
            "limit": 1,
            "is_active": "true",
        },
        headers=_headers(staff),
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 2
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1

    assert (
        client.get(
            BASE, params={"seat_capacity": 0}, headers=_headers(staff)
        ).status_code
        == 422
    )
    assert (
        client.get(
            BASE, params={"limit": 0}, headers=_headers(staff)
        ).status_code
        == 422
    )


def test_duplicate_selector_is_allowed_until_rules_confirmed(factory):
    # DATABASE.md §4.4 does not confirm rule uniqueness or precedence (Q5).
    # Duplicate selectors must therefore not be rejected by invented logic.
    admin = factory["make_user"]("ADMIN")
    vehicle_type = f"PytestCoach{_token()}"
    headers = _headers(admin)

    first = client.post(
        BASE,
        json=_payload(vehicle_type=vehicle_type),
        headers=headers,
    )
    second = client.post(
        BASE,
        json=_payload(vehicle_type=vehicle_type, is_active=False),
        headers=headers,
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] != second.json()["id"]

    listing = client.get(
        BASE, params={"vehicle_type": vehicle_type}, headers=headers
    )
    assert listing.status_code == 200, listing.text
    assert listing.json()["total"] == 2


def test_authentication_and_authorization(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    customer_user = factory["make_user"]("CUSTOMER")
    driver_user = factory["make_user"]("DRIVER")
    rule = factory["make_price_rule"]()
    payload = _payload()

    assert client.post(BASE, json=payload).status_code == 401
    assert (
        client.post(
            BASE,
            json=payload,
            headers={"Authorization": "Bearer not-a-real-token"},
        ).status_code
        == 401
    )
    for user in (staff, customer_user, driver_user):
        assert (
            client.post(BASE, json=payload, headers=_headers(user)).status_code
            == 403
        )
        assert (
            client.put(
                f"{BASE}/{rule.id}",
                json={"is_active": True},
                headers=_headers(user),
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"{BASE}/{rule.id}/status",
                json={"is_active": True},
                headers=_headers(user),
            ).status_code
            == 403
        )

    assert client.get(BASE).status_code == 401
    assert (
        client.get(f"{BASE}/{rule.id}").status_code == 401
    )
    assert (
        client.get(BASE, headers=_headers(customer_user)).status_code == 403
    )
    assert (
        client.get(BASE, headers=_headers(driver_user)).status_code == 403
    )
    assert (
        client.get(
            f"{BASE}/{rule.id}", headers=_headers(customer_user)
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"{BASE}/{rule.id}", headers=_headers(driver_user)
        ).status_code
        == 403
    )
    assert client.get(BASE, headers=_headers(staff)).status_code == 200
    assert client.get(BASE, headers=_headers(admin)).status_code == 200
    assert (
        client.get(
            f"{BASE}/{uuid.uuid4()}", headers=_headers(staff)
        ).status_code
        == 404
    )


def test_booking_prices_are_decimal_and_unchanged(factory, db):
    admin = factory["make_user"]("ADMIN")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    headers = _headers(admin)

    quoted_before = booking.quoted_price
    confirmed_before = booking.confirmed_price
    assert quoted_before == Decimal("1234567890.12")
    assert confirmed_before == Decimal("0.01")
    assert Booking.__table__.c.quoted_price.type.precision == 12
    assert Booking.__table__.c.quoted_price.type.scale == 2
    assert Booking.__table__.c.confirmed_price.type.precision == 12
    assert Booking.__table__.c.confirmed_price.type.scale == 2

    created = client.post(
        BASE,
        json=_payload(
            rule_payload={"opaque": "1500000.50"},
        ),
        headers=headers,
    )
    assert created.status_code == 201, created.text
    rule_id = created.json()["id"]

    updated = client.put(
        f"{BASE}/{rule_id}",
        json={"rule_payload": {"opaque": "9999999.99"}, "is_active": False},
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    assert (
        client.patch(
            f"{BASE}/{rule_id}/status",
            json={"is_active": True},
            headers=headers,
        ).status_code
        == 200
    )

    factory["make_price_rule"](
        vehicle_type=f"PytestCoach{_token()}",
        rule_payload={"opaque": "1234567890.12"},
    )
    assert client.get(BASE, headers=headers).status_code == 200

    db.expire_all()
    fresh = db.query(Booking).filter(Booking.id == booking.id).one()
    assert isinstance(fresh.quoted_price, Decimal)
    assert isinstance(fresh.confirmed_price, Decimal)
    assert fresh.quoted_price == quoted_before
    assert fresh.confirmed_price == confirmed_before

    # Reading through the booking API must not mutate the stored values.
    listing = client.get("/api/v1/bookings", headers=headers)
    assert listing.status_code == 200, listing.text
    db.expire_all()
    again = db.query(Booking).filter(Booking.id == booking.id).one()
    assert again.quoted_price == quoted_before
    assert again.confirmed_price == confirmed_before


def test_regressions_previous_modules(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)
    capacity = 400_000 + (uuid.uuid4().int % 500_000)

    for path in ("/api/v1/vehicles/", "/api/v1/drivers", "/api/v1/customers"):
        assert client.get(path, headers=headers).status_code == 200, path

    bookings = client.get("/api/v1/bookings", headers=headers)
    assert bookings.status_code == 200, bookings.text

    trips = client.get("/api/v1/trips", headers=headers)
    assert trips.status_code == 200, trips.text

    schedules = client.get("/api/v1/schedules", headers=headers)
    assert schedules.status_code == 200, schedules.text

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    assert me.json()["role"] == "STAFF"

    created = client.post(
        BASE,
        json=_payload(vehicle_type=None, seat_capacity=capacity),
        headers=_headers(admin),
    )
    assert created.status_code == 201, created.text
    rule_id = created.json()["id"]

    assert client.get(BASE, headers=headers).status_code == 200
    assert (
        client.get(f"{BASE}/{rule_id}", headers=headers).status_code == 200
    )
    assert (
        client.put(
            f"{BASE}/{rule_id}",
            json={"is_active": False},
            headers=_headers(admin),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"{BASE}/{rule_id}/status",
            json={"is_active": True},
            headers=_headers(admin),
        ).status_code
        == 200
    )

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": staff.email, "password": "wrong"},
    )
    assert bad_login.status_code == 401
