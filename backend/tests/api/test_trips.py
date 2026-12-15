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
from app.models.driver import Driver
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
BASE = "/api/v1/trips"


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
    created = {
        "users": [],
        "customers": [],
        "bookings": [],
        "vehicles": [],
        "drivers": [],
        "trips": [],
    }

    def make_user(role: str = "STAFF", is_active: bool = True) -> User:
        token = _token()
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Trip {role.title()} {token}",
            email=f"pytest.trip.{token.lower()}.{role.lower()}@example.com",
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
                user.full_name if user else f"Pytest Trip Customer {token}"
            ),
            "phone": user.phone if user and user.phone else _phone(),
            "email": (
                user.email
                if user
                else f"pytest.trip.guest.{token.lower()}@example.com"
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

    def make_vehicle(**overrides) -> Vehicle:
        token = _token()
        values = {
            "license_plate": f"PYT{token[:8]}",
            "vehicle_type": "Coach",
            "seat_capacity": 29,
            "brand": "Pytest",
            "model": "TripModel",
            "manufacture_year": 2024,
            "fuel_consumption": Decimal("25.00"),
            "status": "AVAILABLE",
            "registration_expiry": None,
            "insurance_expiry": None,
            "current_odometer": Decimal("1000.00"),
            "is_active": True,
        }
        values.update(overrides)
        vehicle = Vehicle(id=uuid.uuid4(), **values)
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)
        created["vehicles"].append(vehicle.id)
        return vehicle

    def make_driver(user: User | None = None, **overrides) -> Driver:
        if user is None:
            user = make_user("DRIVER")
        token = _token()
        values = {
            "user_id": user.id,
            "license_number": f"PYT-{token}",
            "license_class": "D",
            "license_expiry": datetime.now(timezone.utc).date()
            + timedelta(days=365),
            "status": "ACTIVE",
        }
        values.update(overrides)
        driver = Driver(id=uuid.uuid4(), **values)
        db.add(driver)
        db.commit()
        db.refresh(driver)
        created["drivers"].append(driver.id)
        return driver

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

    def make_trip(
        booking: Booking,
        vehicle: Vehicle,
        driver: Driver,
        **overrides,
    ) -> Trip:
        values = {
            "booking_id": booking.id,
            "vehicle_id": vehicle.id,
            "driver_id": driver.id,
            "actual_start": None,
            "actual_end": None,
            "distance_km": None,
            "status": f"T{_token()[:8]}",
        }
        values.update(overrides)
        trip = Trip(id=uuid.uuid4(), **values)
        db.add(trip)
        db.commit()
        db.refresh(trip)
        created["trips"].append(trip.id)
        return trip

    def make_stop(trip: Trip, **overrides) -> TripStop:
        values = {
            "trip_id": trip.id,
            "stop_order": 1,
            "stop_type": "pickup",
            "address": "Stop address",
            "lat": None,
            "lng": None,
            "planned_time": None,
        }
        values.update(overrides)
        stop = TripStop(id=uuid.uuid4(), **values)
        db.add(stop)
        db.commit()
        db.refresh(stop)
        return stop

    yield {
        "make_user": make_user,
        "make_customer": make_customer,
        "make_vehicle": make_vehicle,
        "make_driver": make_driver,
        "make_booking": make_booking,
        "make_trip": make_trip,
        "make_stop": make_stop,
    }

    db.rollback()
    # Collect trips that are explicitly tracked or that reference tracked
    # resources (the API creates rows the fixture does not see directly).
    trip_filters = []
    if created["trips"]:
        trip_filters.append(Trip.id.in_(created["trips"]))
    if created["bookings"]:
        trip_filters.append(Trip.booking_id.in_(created["bookings"]))
    if created["vehicles"]:
        trip_filters.append(Trip.vehicle_id.in_(created["vehicles"]))
    if created["drivers"]:
        trip_filters.append(Trip.driver_id.in_(created["drivers"]))
    trip_ids = []
    if trip_filters:
        trip_ids = [
            row[0]
            for row in db.query(Trip.id).filter(or_(*trip_filters)).all()
        ]
    if trip_ids:
        db.query(TripStop).filter(
            TripStop.trip_id.in_(trip_ids)
        ).delete(synchronize_session=False)
        db.query(Trip).filter(Trip.id.in_(trip_ids)).delete(
            synchronize_session=False
        )

    booking_filters = []
    if created["bookings"]:
        booking_filters.append(Booking.id.in_(created["bookings"]))
    if created["customers"]:
        booking_filters.append(
            Booking.customer_id.in_(created["customers"])
        )
    if booking_filters:
        db.query(Booking).filter(or_(*booking_filters)).delete(
            synchronize_session=False
        )
    if created["customers"]:
        db.query(Customer).filter(
            Customer.id.in_(created["customers"])
        ).delete(synchronize_session=False)
    if created["drivers"]:
        db.query(Driver).filter(Driver.id.in_(created["drivers"])).delete(
            synchronize_session=False
        )
    if created["vehicles"]:
        db.query(Vehicle).filter(
            Vehicle.id.in_(created["vehicles"])
        ).delete(synchronize_session=False)
    if created["users"]:
        db.query(User).filter(User.id.in_(created["users"])).delete(
            synchronize_session=False
        )
    db.commit()


def _trip_payload(booking, vehicle, driver, **overrides) -> dict:
    values = {
        "booking_id": str(booking.id),
        "vehicle_id": str(vehicle.id),
        "driver_id": str(driver.id),
        "status": "PLANNED",
    }
    values.update(overrides)
    return values


def _stack(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    return staff, customer, booking, vehicle, driver


def test_create_trip_as_staff(factory):
    staff, _, booking, vehicle, driver = _stack(factory)
    status = "PLANNED"

    response = client.post(
        BASE,
        json=_trip_payload(booking, vehicle, driver, status=" planned "),
        headers=_headers(staff),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["booking_id"] == str(booking.id)
    assert body["vehicle_id"] == str(vehicle.id)
    assert body["driver_id"] == str(driver.id)
    assert body["vehicle_license_plate"] == vehicle.license_plate
    assert body["driver_name"] == driver.user.full_name
    assert body["status"] == status
    assert body["actual_start"] is None
    assert body["actual_end"] is None
    assert body["distance_km"] is None


def test_create_trip_as_admin_with_actuals(factory):
    admin = factory["make_user"]("ADMIN")
    _, _, booking, vehicle, driver = _stack(factory)
    now = datetime.now(timezone.utc)

    response = client.post(
        BASE,
        json=_trip_payload(
            booking,
            vehicle,
            driver,
            actual_start=(now + timedelta(hours=1)).isoformat(),
            actual_end=(now + timedelta(hours=4)).isoformat(),
            distance_km=120.5,
        ),
        headers=_headers(admin),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["distance_km"] == 120.5
    assert body["actual_start"] is not None
    assert body["actual_end"] is not None


def test_create_trip_missing_links(factory):
    staff, _, booking, vehicle, driver = _stack(factory)

    missing_booking = client.post(
        BASE,
        json=_trip_payload(booking, vehicle, driver)
        | {"booking_id": str(uuid.uuid4())},
        headers=_headers(staff),
    )
    assert missing_booking.status_code == 404, missing_booking.text
    assert missing_booking.json()["detail"] == "Booking not found"

    missing_vehicle = client.post(
        BASE,
        json=_trip_payload(booking, vehicle, driver)
        | {"vehicle_id": str(uuid.uuid4())},
        headers=_headers(staff),
    )
    assert missing_vehicle.status_code == 404, missing_vehicle.text
    assert missing_vehicle.json()["detail"] == "Vehicle not found"

    missing_driver = client.post(
        BASE,
        json=_trip_payload(booking, vehicle, driver)
        | {"driver_id": str(uuid.uuid4())},
        headers=_headers(staff),
    )
    assert missing_driver.status_code == 404, missing_driver.text
    assert missing_driver.json()["detail"] == "Driver not found"


def test_create_trip_validation(factory):
    staff, _, booking, vehicle, driver = _stack(factory)
    headers = _headers(staff)
    valid = _trip_payload(booking, vehicle, driver)

    missing_status = dict(valid)
    missing_status.pop("status")
    assert (
        client.post(BASE, json=missing_status, headers=headers).status_code
        == 422
    )

    missing_booking = dict(valid)
    missing_booking.pop("booking_id")
    assert (
        client.post(BASE, json=missing_booking, headers=headers).status_code
        == 422
    )

    assert (
        client.post(
            BASE, json=valid | {"status": "   "}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"status": "X" * 21}, headers=headers
        ).status_code
        == 422
    )
    # Only the allowed trip statuses are accepted (trip_guard.TRIP_STATUSES).
    assert (
        client.post(
            BASE, json=valid | {"status": "READY"}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"distance_km": -1}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"booking_id": "not-a-uuid"}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"unexpected_field": 1}, headers=headers
        ).status_code
        == 422
    )

    now = datetime.now(timezone.utc)
    assert (
        client.post(
            BASE,
            json=valid
            | {
                "actual_start": (now + timedelta(hours=5)).isoformat(),
                "actual_end": (now + timedelta(hours=1)).isoformat(),
            },
            headers=headers,
        ).status_code
        == 422
    )


def test_create_trip_authorization(factory):
    _, _, booking, vehicle, driver = _stack(factory)
    customer_user = factory["make_user"]("CUSTOMER")
    driver_user = driver.user

    payload = _trip_payload(booking, vehicle, driver)

    assert client.post(BASE, json=payload).status_code == 401
    assert (
        client.post(
            BASE,
            json=payload,
            headers=_headers(customer_user),
        ).status_code
        == 403
    )
    assert (
        client.post(
            BASE, json=payload, headers=_headers(driver_user)
        ).status_code
        == 403
    )
    assert (
        client.post(
            BASE,
            json=payload,
            headers={"Authorization": "Bearer not-a-real-token"},
        ).status_code
        == 401
    )


def test_list_search_filter_pagination(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    token = _token()
    status = f"T{token[:8]}"

    bookings = [
        factory["make_booking"](
            customer,
            pickup_address=f"Pytest Trip Pickup {token} {index}",
            destination=f"Pytest Trip Destination {token} {index}",
        )
        for index in range(3)
    ]
    trips = [
        factory["make_trip"](
            bookings[index], vehicle, driver, status=status
        )
        for index in range(3)
    ]

    before = client.get(BASE, headers=_headers(staff))
    assert before.status_code == 200, before.text
    total_before = before.json()["total"]
    assert total_before >= 3

    by_search = client.get(
        BASE,
        params={"search": f"Pytest Trip Pickup {token} 1"},
        headers=_headers(staff),
    )
    assert by_search.status_code == 200, by_search.text
    assert by_search.json()["total"] == 1
    assert by_search.json()["items"][0]["id"] == str(trips[1].id)

    by_plate = client.get(
        BASE,
        params={"search": vehicle.license_plate},
        headers=_headers(staff),
    )
    assert by_plate.status_code == 200, by_plate.text
    assert by_plate.json()["total"] == 3

    by_status = client.get(
        BASE,
        params={"status": status.lower()},
        headers=_headers(staff),
    )
    assert by_status.status_code == 200, by_status.text
    assert by_status.json()["total"] == 3

    by_vehicle = client.get(
        BASE,
        params={"vehicle_id": str(vehicle.id)},
        headers=_headers(staff),
    )
    assert by_vehicle.status_code == 200, by_vehicle.text
    assert by_vehicle.json()["total"] == 3

    by_booking = client.get(
        BASE,
        params={"booking_id": str(bookings[0].id)},
        headers=_headers(staff),
    )
    assert by_booking.status_code == 200, by_booking.text
    assert by_booking.json()["total"] == 1

    page = client.get(
        BASE,
        params={"skip": 1, "limit": 1},
        headers=_headers(staff),
    )
    assert page.status_code == 200, page.text
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1


def test_driver_list_scope(factory):
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver_user = factory["make_user"]("DRIVER")
    driver_a = factory["make_driver"](driver_user)
    driver_b = factory["make_driver"]()
    driver_without_profile = factory["make_user"]("DRIVER")
    customer_user = factory["make_user"]("CUSTOMER")

    trip_a = factory["make_trip"](booking, vehicle, driver_a)
    factory["make_trip"](booking, vehicle, driver_b)

    own = client.get(BASE, headers=_headers(driver_user))
    assert own.status_code == 200, own.text
    assert own.json()["total"] == 1
    assert own.json()["items"][0]["id"] == str(trip_a.id)

    # A driver cannot widen scope via the driver_id query parameter; their
    # own assignment filter always wins.
    widened = client.get(
        BASE,
        params={"driver_id": str(driver_b.id)},
        headers=_headers(driver_user),
    )
    assert widened.status_code == 200, widened.text
    assert widened.json()["total"] == 1
    assert widened.json()["items"][0]["id"] == str(trip_a.id)

    no_profile = client.get(
        BASE, headers=_headers(driver_without_profile)
    )
    assert no_profile.status_code == 200, no_profile.text
    assert no_profile.json()["total"] == 0

    assert (
        client.get(BASE, headers=_headers(customer_user)).status_code == 403
    )
    assert client.get(BASE).status_code == 401


def test_detail_scope(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver_a_user = factory["make_user"]("DRIVER")
    driver_a = factory["make_driver"](driver_a_user)
    driver_b_user = factory["make_user"]("DRIVER")
    driver_b = factory["make_driver"](driver_b_user)
    customer_user = factory["make_user"]("CUSTOMER")

    trip_a = factory["make_trip"](booking, vehicle, driver_a)
    trip_b = factory["make_trip"](booking, vehicle, driver_b)

    staff_view = client.get(
        f"{BASE}/{trip_a.id}", headers=_headers(staff)
    )
    assert staff_view.status_code == 200, staff_view.text
    assert staff_view.json()["id"] == str(trip_a.id)

    own = client.get(f"{BASE}/{trip_a.id}", headers=_headers(driver_a_user))
    assert own.status_code == 200, own.text

    other = client.get(
        f"{BASE}/{trip_b.id}", headers=_headers(driver_a_user)
    )
    assert other.status_code == 403, other.text
    assert "do not have access" in other.json()["detail"]

    assert (
        client.get(
            f"{BASE}/{trip_a.id}", headers=_headers(customer_user)
        ).status_code
        == 403
    )
    assert (
        client.get(f"{BASE}/{uuid.uuid4()}", headers=_headers(staff)).status_code
        == 404
    )
    assert (
        client.get(f"{BASE}/not-a-uuid", headers=_headers(staff)).status_code
        == 422
    )
    assert client.get(f"{BASE}/{trip_a.id}").status_code == 401


def test_update_trip(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    other_booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    other_vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    other_driver = factory["make_driver"]()
    original_status = f"T{_token()[:8]}"
    trip = factory["make_trip"](
        booking, vehicle, driver, status=original_status
    )
    now = datetime.now(timezone.utc)

    response = client.put(
        f"{BASE}/{trip.id}",
        json={
            "booking_id": str(other_booking.id),
            "vehicle_id": str(other_vehicle.id),
            "driver_id": str(other_driver.id),
            "actual_start": (now + timedelta(hours=1)).isoformat(),
            "actual_end": (now + timedelta(hours=6)).isoformat(),
            "distance_km": 210.25,
        },
        headers=_headers(staff),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["booking_id"] == str(other_booking.id)
    assert body["vehicle_id"] == str(other_vehicle.id)
    assert body["driver_id"] == str(other_driver.id)
    assert body["vehicle_license_plate"] == other_vehicle.license_plate
    assert body["driver_name"] == other_driver.user.full_name
    assert body["distance_km"] == 210.25
    assert body["status"] == original_status


def test_update_validation_and_authorization(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    trip = factory["make_trip"](booking, vehicle, driver)
    customer_user = factory["make_user"]("CUSTOMER")
    now = datetime.now(timezone.utc)

    missing = client.put(
        f"{BASE}/{uuid.uuid4()}",
        json={"distance_km": 10},
        headers=_headers(staff),
    )
    assert missing.status_code == 404, missing.text

    missing_vehicle = client.put(
        f"{BASE}/{trip.id}",
        json={"vehicle_id": str(uuid.uuid4())},
        headers=_headers(staff),
    )
    assert missing_vehicle.status_code == 404, missing_vehicle.text
    assert missing_vehicle.json()["detail"] == "Vehicle not found"

    missing_booking = client.put(
        f"{BASE}/{trip.id}",
        json={"booking_id": str(uuid.uuid4())},
        headers=_headers(staff),
    )
    assert missing_booking.status_code == 404, missing_booking.text
    assert missing_booking.json()["detail"] == "Booking not found"

    missing_driver = client.put(
        f"{BASE}/{trip.id}",
        json={"driver_id": str(uuid.uuid4())},
        headers=_headers(staff),
    )
    assert missing_driver.status_code == 404, missing_driver.text
    assert missing_driver.json()["detail"] == "Driver not found"

    null_vehicle = client.put(
        f"{BASE}/{trip.id}",
        json={"vehicle_id": None},
        headers=_headers(staff),
    )
    assert null_vehicle.status_code == 422, null_vehicle.text

    inverted = client.put(
        f"{BASE}/{trip.id}",
        json={
            "actual_start": (now + timedelta(hours=5)).isoformat(),
            "actual_end": (now + timedelta(hours=2)).isoformat(),
        },
        headers=_headers(staff),
    )
    assert inverted.status_code == 422, inverted.text

    assert (
        client.put(
            f"{BASE}/{trip.id}",
            json={"distance_km": 1},
            headers=_headers(customer_user),
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{BASE}/{trip.id}",
            json={"distance_km": 1},
            headers=_headers(driver.user),
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{BASE}/{trip.id}", json={"distance_km": 1}
        ).status_code
        == 401
    )


def test_update_partial_time_validation(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    now = datetime.now(timezone.utc)
    trip = factory["make_trip"](
        booking,
        vehicle,
        driver,
        actual_start=now + timedelta(hours=1),
        actual_end=now + timedelta(hours=4),
    )

    response = client.put(
        f"{BASE}/{trip.id}",
        json={"actual_start": (now + timedelta(hours=6)).isoformat()},
        headers=_headers(staff),
    )
    assert response.status_code == 422, response.text

    cleared = client.put(
        f"{BASE}/{trip.id}",
        json={"actual_end": None},
        headers=_headers(staff),
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["actual_end"] is None


def test_patch_status(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    customer_user = factory["make_user"]("CUSTOMER")
    trip = factory["make_trip"](booking, vehicle, driver)
    headers = _headers(staff)

    for status in ("STARTED", "  arrived_pickup  ", "COMPLETED"):
        response = client.patch(
            f"{BASE}/{trip.id}/status",
            json={"status": status},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status.strip().upper()

    assert (
        client.patch(
            f"{BASE}/{trip.id}/status",
            json={"status": "READY"},
            headers=headers,
        ).status_code
        == 422
    )

    assert (
        client.patch(
            f"{BASE}/{trip.id}/status",
            json={"status": "   "},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{trip.id}/status",
            json={"status": "X" * 21},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{uuid.uuid4()}/status",
            json={"status": "PLANNED"},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{BASE}/{trip.id}/status",
            json={"status": "PLANNED"},
            headers=_headers(customer_user),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{BASE}/{trip.id}/status",
            json={"status": "PLANNED"},
            headers=_headers(driver.user),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{BASE}/{trip.id}/status", json={"status": "PLANNED"}
        ).status_code
        == 401
    )


def test_get_stops(factory, db):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver_user = factory["make_user"]("DRIVER")
    driver = factory["make_driver"](driver_user)
    other_driver_user = factory["make_user"]("DRIVER")
    factory["make_driver"](other_driver_user)
    trip = factory["make_trip"](booking, vehicle, driver)

    factory["make_stop"](
        trip,
        stop_order=2,
        stop_type="drop",
        address="Destination stop",
        lat=Decimal("21.027764"),
        lng=Decimal("105.834160"),
        planned_time=datetime.now(timezone.utc) + timedelta(hours=3),
    )
    factory["make_stop"](
        trip,
        stop_order=1,
        stop_type="pickup",
        address="Pickup stop",
        lat=Decimal("21.000000"),
        lng=Decimal("105.800000"),
    )

    response = client.get(f"{BASE}/{trip.id}/stops", headers=_headers(staff))
    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["stop_order"] for item in body] == [1, 2]
    assert body[0]["address"] == "Pickup stop"
    assert body[1]["stop_type"] == "drop"
    assert body[0]["lat"] == 21.0
    assert body[1]["lng"] == 105.83416

    own_driver = client.get(
        f"{BASE}/{trip.id}/stops", headers=_headers(driver_user)
    )
    assert own_driver.status_code == 200, own_driver.text

    other_driver = client.get(
        f"{BASE}/{trip.id}/stops", headers=_headers(other_driver_user)
    )
    assert other_driver.status_code == 403, other_driver.text

    assert (
        client.get(f"{BASE}/{uuid.uuid4()}/stops", headers=_headers(staff))
        .status_code
        == 404
    )
    assert client.get(f"{BASE}/{trip.id}/stops").status_code == 401

    empty_trip = factory["make_trip"](booking, vehicle, driver)
    empty = client.get(
        f"{BASE}/{empty_trip.id}/stops", headers=_headers(staff)
    )
    assert empty.status_code == 200, empty.text
    assert empty.json() == []


def test_regressions_other_modules(factory):
    staff = factory["make_user"]("STAFF")

    for path in ("/api/v1/vehicles/", "/api/v1/drivers", "/api/v1/customers"):
        assert (
            client.get(path, headers=_headers(staff)).status_code == 200
        ), path

    bookings = client.get("/api/v1/bookings", headers=_headers(staff))
    assert bookings.status_code == 200, bookings.text

    me = client.get("/api/v1/auth/me", headers=_headers(staff))
    assert me.status_code == 200, me.text
    assert me.json()["role"] == "STAFF"
