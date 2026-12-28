import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/bookings"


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

    def make_user(role: str = "CUSTOMER", is_active: bool = True) -> User:
        token = _token()
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Booking {role.title()} {token}",
            email=f"pytest.booking.{token.lower()}.{role.lower()}@example.com",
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
                user.full_name if user else f"Pytest Guest Customer {token}"
            ),
            "phone": user.phone if user and user.phone else _phone(),
            "email": (
                user.email
                if user
                else f"pytest.booking.guest.{token.lower()}@example.com"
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
            "destination": "Thai Nguyen",
            "departure_time": now + timedelta(days=1),
            "return_time": now + timedelta(days=2),
            "passenger_count": 20,
            "requested_seat_capacity": 29,
            "quoted_price": None,
            "confirmed_price": None,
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

    yield {
        "make_user": make_user,
        "make_customer": make_customer,
        "make_booking": make_booking,
    }

    db.rollback()
    # Delete every booking that belongs to a customer/user created by this
    # fixture, not only rows created directly by make_booking. The API also
    # creates booking rows during tests, and those are owned by these
    # customers, so they must be removed before the customer rows.
    booking_filters = []
    if created["bookings"]:
        booking_filters.append(Booking.id.in_(created["bookings"]))
    if created["customers"]:
        booking_filters.append(Booking.customer_id.in_(created["customers"]))
    if created["users"]:
        user_customer_ids = [
            row[0]
            for row in db.query(Customer.id)
            .filter(Customer.user_id.in_(created["users"]))
            .all()
        ]
        if user_customer_ids:
            booking_filters.append(
                Booking.customer_id.in_(user_customer_ids)
            )
    if booking_filters:
        db.query(Booking).filter(or_(*booking_filters)).delete(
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


def _payload(**overrides) -> dict:
    now = datetime.now(timezone.utc)
    values = {
        "pickup_address": "Ha Noi",
        "destination": "Thai Nguyen",
        "departure_time": (now + timedelta(days=1)).isoformat(),
        "return_time": (now + timedelta(days=2)).isoformat(),
        "passenger_count": 20,
        "requested_seat_capacity": 29,
        "notes": "pytest booking",
    }
    values.update(overrides)
    return values


def test_create_booking_as_customer(factory):
    user = factory["make_user"]("CUSTOMER")
    customer = factory["make_customer"](user)

    response = client.post(BASE, json=_payload(), headers=_headers(user))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["customer_id"] == str(customer.id)
    assert body["customer_name"] == customer.full_name
    assert body["customer_phone"] == customer.phone
    assert body["status"] == "PENDING"
    assert body["quoted_price"] is None
    assert body["confirmed_price"] is None
    assert body["pickup_address"] == "Ha Noi"
    assert body["destination"] == "Thai Nguyen"


def test_staff_can_create_for_customer(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()

    response = client.post(
        BASE,
        json=_payload(customer_id=str(customer.id), quoted_price=5000000),
        headers=_headers(staff),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["customer_id"] == str(customer.id)
    assert body["quoted_price"] == "5000000.00"
    assert body["confirmed_price"] is None


def test_staff_create_requires_customer_id(factory):
    staff = factory["make_user"]("ADMIN")
    response = client.post(BASE, json=_payload(), headers=_headers(staff))
    assert response.status_code == 422, response.text
    assert "customer_id is required" in response.json()["detail"]


def test_staff_create_with_unknown_customer_returns_404(factory):
    staff = factory["make_user"]("STAFF")
    response = client.post(
        BASE,
        json=_payload(customer_id=str(uuid.uuid4())),
        headers=_headers(staff),
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Customer not found"


def test_customer_without_profile_returns_409(factory):
    user = factory["make_user"]("CUSTOMER")
    response = client.post(BASE, json=_payload(), headers=_headers(user))
    assert response.status_code == 409, response.text
    assert "Customer profile not found" in response.json()["detail"]


@pytest.mark.parametrize("field", ["quoted_price", "confirmed_price"])
def test_customer_cannot_set_prices(factory, field):
    user = factory["make_user"]("CUSTOMER")
    factory["make_customer"](user)
    response = client.post(
        BASE,
        json=_payload(**{field: 1000000}),
        headers=_headers(user),
    )
    assert response.status_code == 403, response.text
    assert "cannot set booking prices" in response.json()["detail"]


def test_customer_cannot_book_for_another_customer(factory):
    user = factory["make_user"]("CUSTOMER")
    factory["make_customer"](user)
    other = factory["make_customer"]()

    response = client.post(
        BASE,
        json=_payload(customer_id=str(other.id)),
        headers=_headers(user),
    )
    assert response.status_code == 403, response.text


def test_create_validation(factory):
    user = factory["make_user"]("CUSTOMER")
    factory["make_customer"](user)
    headers = _headers(user)

    missing_pickup = _payload()
    missing_pickup.pop("pickup_address")
    assert client.post(BASE, json=missing_pickup, headers=headers).status_code == 422

    blank_destination = _payload(destination="   ")
    assert client.post(BASE, json=blank_destination, headers=headers).status_code == 422

    now = datetime.now(timezone.utc)
    bad_return = _payload(
        departure_time=(now + timedelta(days=2)).isoformat(),
        return_time=(now + timedelta(days=1)).isoformat(),
    )
    assert client.post(BASE, json=bad_return, headers=headers).status_code == 422

    assert client.post(
        BASE, json=_payload(passenger_count=0), headers=headers
    ).status_code == 422
    assert client.post(
        BASE, json=_payload(requested_seat_capacity=0), headers=headers
    ).status_code == 422
    assert client.post(
        BASE, json=_payload(quoted_price=-1), headers=headers
    ).status_code == 422
    assert client.post(
        BASE, json=_payload(customer_id="not-a-uuid"), headers=headers
    ).status_code == 422
    assert client.post(
        BASE, json=_payload(status="CONFIRMED"), headers=headers
    ).status_code == 422

    assert client.post(BASE, json=_payload()).status_code == 401

    driver = factory["make_user"]("DRIVER")
    assert client.post(
        BASE, json=_payload(), headers=_headers(driver)
    ).status_code == 403


def test_list_bookings_scope_and_pagination(factory):
    user_a = factory["make_user"]("CUSTOMER")
    customer_a = factory["make_customer"](user_a)
    user_b = factory["make_user"]("CUSTOMER")
    customer_b = factory["make_customer"](user_b)
    staff = factory["make_user"]("STAFF")
    driver = factory["make_user"]("DRIVER")

    # Staff see all bookings, so capture the current global total before this
    # test adds its own. The database may legitimately contain other bookings
    # from earlier work, and the assertion must not depend on a clean table.
    staff_before = client.get(BASE, headers=_headers(staff))
    assert staff_before.status_code == 200, staff_before.text
    total_before = staff_before.json()["total"]

    bookings_a = [
        factory["make_booking"](customer_a, destination=f"Alpha {index}")
        for index in range(3)
    ]
    factory["make_booking"](customer_b, destination="Beta")

    response_a = client.get(BASE, headers=_headers(user_a))
    assert response_a.status_code == 200, response_a.text
    assert response_a.json()["total"] == 3
    assert {item["id"] for item in response_a.json()["items"]} == {
        str(booking.id) for booking in bookings_a
    }

    response_b = client.get(BASE, headers=_headers(user_b))
    assert response_b.status_code == 200, response_b.text
    assert response_b.json()["total"] == 1

    response_staff = client.get(BASE, headers=_headers(staff))
    assert response_staff.status_code == 200, response_staff.text
    assert response_staff.json()["total"] == total_before + 4

    page = client.get(
        BASE,
        params={"skip": 2, "limit": 2},
        headers=_headers(user_a),
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 3
    assert page.json()["skip"] == 2
    assert page.json()["limit"] == 2
    assert len(page.json()["items"]) == 1

    assert client.get(BASE).status_code == 401
    assert client.get(BASE, headers=_headers(driver)).status_code == 403
    assert client.get(BASE + "/", headers=_headers(user_a)).status_code == 200


def test_search_and_status_filter(factory):
    staff = factory["make_user"]("STAFF")
    token = _token()
    unique_name = f"Pytest Search Customer {token}"
    unique_destination = f"Pytest Unique Destination {token}"
    unique_status = f"P{token[:8]}"
    customer = factory["make_customer"](
        full_name=unique_name, phone=_phone()
    )
    booking = factory["make_booking"](
        customer,
        destination=unique_destination,
        status=unique_status,
    )

    by_destination = client.get(
        BASE,
        params={"search": unique_destination},
        headers=_headers(staff),
    )
    assert by_destination.status_code == 200, by_destination.text
    assert by_destination.json()["total"] == 1
    assert by_destination.json()["items"][0]["id"] == str(booking.id)

    by_name = client.get(
        BASE,
        params={"search": unique_name},
        headers=_headers(staff),
    )
    assert by_name.status_code == 200, by_name.text
    assert by_name.json()["total"] == 1

    by_phone = client.get(
        BASE,
        params={"search": customer.phone},
        headers=_headers(staff),
    )
    assert by_phone.status_code == 200, by_phone.text
    assert by_phone.json()["total"] == 1

    by_status = client.get(
        BASE,
        params={"status": unique_status.lower()},
        headers=_headers(staff),
    )
    assert by_status.status_code == 200, by_status.text
    assert by_status.json()["total"] == 1
    assert by_status.json()["items"][0]["status"] == unique_status


def test_get_booking_detail_scope(factory):
    user_a = factory["make_user"]("CUSTOMER")
    customer_a = factory["make_customer"](user_a)
    user_b = factory["make_user"]("CUSTOMER")
    customer_b = factory["make_customer"](user_b)
    staff = factory["make_user"]("STAFF")
    driver = factory["make_user"]("DRIVER")

    booking_a = factory["make_booking"](customer_a)
    booking_b = factory["make_booking"](customer_b)

    own = client.get(f"{BASE}/{booking_a.id}", headers=_headers(user_a))
    assert own.status_code == 200, own.text
    assert own.json()["id"] == str(booking_a.id)

    other = client.get(f"{BASE}/{booking_b.id}", headers=_headers(user_a))
    assert other.status_code == 403, other.text
    assert "do not have access" in other.json()["detail"]

    staff_view = client.get(f"{BASE}/{booking_b.id}", headers=_headers(staff))
    assert staff_view.status_code == 200, staff_view.text

    missing = client.get(f"{BASE}/{uuid.uuid4()}", headers=_headers(staff))
    assert missing.status_code == 404, missing.text

    invalid = client.get(f"{BASE}/not-a-uuid", headers=_headers(staff))
    assert invalid.status_code == 422, invalid.text

    assert client.get(f"{BASE}/{booking_a.id}").status_code == 401
    assert (
        client.get(
            f"{BASE}/{booking_a.id}", headers=_headers(driver)
        ).status_code
        == 403
    )


def test_update_booking_staff(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)

    response = client.put(
        f"{BASE}/{booking.id}",
        json={
            "pickup_address": "  Updated Pickup  ",
            "destination": "Updated Destination",
            "passenger_count": 25,
            "requested_seat_capacity": 35,
            "quoted_price": 6000000,
            "confirmed_price": 5800000,
            "notes": "updated notes",
        },
        headers=_headers(staff),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["pickup_address"] == "Updated Pickup"
    assert body["destination"] == "Updated Destination"
    assert body["passenger_count"] == 25
    assert body["requested_seat_capacity"] == 35
    assert body["quoted_price"] == "6000000.00"
    assert body["confirmed_price"] == "5800000.00"
    assert body["notes"] == "updated notes"
    assert body["status"] == "PENDING"

    missing = client.put(
        f"{BASE}/{uuid.uuid4()}",
        json={"notes": "missing"},
        headers=_headers(staff),
    )
    assert missing.status_code == 404


def test_customer_cannot_update_booking(factory):
    user = factory["make_user"]("CUSTOMER")
    customer = factory["make_customer"](user)
    booking = factory["make_booking"](customer)

    response = client.put(
        f"{BASE}/{booking.id}",
        json={"pickup_address": "Customer Change"},
        headers=_headers(user),
    )
    assert response.status_code == 403, response.text


def test_update_clears_optional_fields(factory):
    staff = factory["make_user"]("ADMIN")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](
        customer,
        quoted_price=1000000,
        confirmed_price=900000,
        notes="to clear",
    )

    response = client.put(
        f"{BASE}/{booking.id}",
        json={
            "return_time": None,
            "quoted_price": None,
            "confirmed_price": None,
            "notes": None,
        },
        headers=_headers(staff),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["return_time"] is None
    assert body["quoted_price"] is None
    assert body["confirmed_price"] is None
    assert body["notes"] is None

    bad = client.put(
        f"{BASE}/{booking.id}",
        json={"pickup_address": None},
        headers=_headers(staff),
    )
    assert bad.status_code == 422, bad.text


def test_update_time_validation(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    now = datetime.now(timezone.utc)

    both_invalid = client.put(
        f"{BASE}/{booking.id}",
        json={
            "departure_time": (now + timedelta(days=3)).isoformat(),
            "return_time": (now + timedelta(days=2)).isoformat(),
        },
        headers=_headers(staff),
    )
    assert both_invalid.status_code == 422, both_invalid.text

    return_invalid = client.put(
        f"{BASE}/{booking.id}",
        json={"return_time": (now + timedelta(hours=1)).isoformat()},
        headers=_headers(staff),
    )
    assert return_invalid.status_code == 422, return_invalid.text

    departure_invalid = client.put(
        f"{BASE}/{booking.id}",
        json={"departure_time": (now + timedelta(days=5)).isoformat()},
        headers=_headers(staff),
    )
    assert departure_invalid.status_code == 422, departure_invalid.text


def test_patch_status_validation_and_roles(factory):
    # D-10: the full state machine is covered by test_charter_states.py.
    staff = factory["make_user"]("STAFF")
    customer_user = factory["make_user"]("CUSTOMER")
    factory["make_customer"](customer_user)
    driver = factory["make_user"]("DRIVER")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)

    quoted = client.patch(
        f"{BASE}/{booking.id}/status",
        json={"status": "quoted", "quoted_price": "1000000"},
        headers=_headers(staff),
    )
    assert quoted.status_code == 200, quoted.text
    assert quoted.json()["status"] == "QUOTED"

    assert client.patch(
        f"{BASE}/{booking.id}/status",
        json={"status": "   "},
        headers=_headers(staff),
    ).status_code == 422
    assert client.patch(
        f"{BASE}/{booking.id}/status",
        json={"status": "X" * 21},
        headers=_headers(staff),
    ).status_code == 422
    assert client.patch(
        f"{BASE}/{uuid.uuid4()}/status",
        json={"status": "PENDING"},
        headers=_headers(staff),
    ).status_code == 404
    assert client.patch(
        f"{BASE}/{booking.id}/status",
        json={"status": "CONFIRMED"},
        headers=_headers(customer_user),
    ).status_code == 403
    assert client.patch(
        f"{BASE}/{booking.id}/status",
        json={"status": "CONFIRMED"},
        headers=_headers(driver),
    ).status_code == 403
    assert client.patch(
        f"{BASE}/{booking.id}/status", json={"status": "CONFIRMED"}
    ).status_code == 401


def test_delete_booking_not_implemented(factory):
    staff = factory["make_user"]("ADMIN")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)

    response = client.delete(
        f"{BASE}/{booking.id}", headers=_headers(staff)
    )
    assert response.status_code == 405, response.text


def test_existing_internal_endpoints_require_staff_auth(factory):
    """These endpoints were public in Task 11; API_SPEC 3.2/3.3/3.11
    requires Admin/Staff authentication for the internal reads."""
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)

    for path in ("/api/v1/vehicles/", "/api/v1/drivers", "/api/v1/customers"):
        assert client.get(path).status_code == 401, path
        assert client.get(path, headers=headers).status_code == 200, path


def test_booking_prices_are_exact_decimal_strings(factory, db):
    """TASK 18 BUG-05: prices leave the API as Decimal strings, never floats."""
    from decimal import Decimal

    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    headers = _headers(staff)

    created = client.post(
        BASE,
        json=_payload(
            customer_id=str(customer.id),
            quoted_price="1234567.89",
            confirmed_price="1234567.89",
        ),
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["quoted_price"] == "1234567.89"
    assert body["confirmed_price"] == "1234567.89"
    assert isinstance(body["quoted_price"], str)
    booking_id = body["id"]

    detail = client.get(f"{BASE}/{booking_id}", headers=headers).json()
    assert detail["quoted_price"] == "1234567.89"
    assert detail["confirmed_price"] == "1234567.89"

    listed = client.get(
        BASE, params={"search": customer.full_name, "limit": 1000}, headers=headers
    ).json()["items"]
    row = next(item for item in listed if item["id"] == booking_id)
    assert row["quoted_price"] == "1234567.89"
    assert row["confirmed_price"] == "1234567.89"

    # Largest value the column allows (numeric(12,2)) keeps every digit.
    updated = client.put(
        f"{BASE}/{booking_id}",
        json={"quoted_price": "9999999999.99", "confirmed_price": None},
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["quoted_price"] == "9999999999.99"
    assert updated.json()["confirmed_price"] is None

    status_changed = client.patch(
        f"{BASE}/{booking_id}/status", json={"status": "QUOTED"}, headers=headers
    )
    assert status_changed.status_code == 200, status_changed.text
    assert status_changed.json()["quoted_price"] == "9999999999.99"

    stored = db.get(Booking, uuid.UUID(booking_id))
    db.refresh(stored)
    assert stored.quoted_price == Decimal("9999999999.99")
    assert stored.confirmed_price is None
