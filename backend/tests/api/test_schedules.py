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
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
BASE = "/api/v1/schedules"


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
        "schedules": [],
    }

    def make_user(role: str = "STAFF", is_active: bool = True) -> User:
        token = _token()
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Schedule {role.title()} {token}",
            email=f"pytest.schedule.{token.lower()}.{role.lower()}@example.com",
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
                else f"Pytest Schedule Customer {token}"
            ),
            "phone": user.phone if user and user.phone else _phone(),
            "email": (
                user.email
                if user
                else f"pytest.schedule.guest.{token.lower()}@example.com"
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
            "license_plate": f"PYS{token[:8]}",
            "vehicle_type": "Coach",
            "seat_capacity": 29,
            "brand": "Pytest",
            "model": "ScheduleModel",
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
            "license_number": f"PYS-{token}",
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
        booking: Booking, vehicle: Vehicle, driver: Driver, **overrides
    ) -> Trip:
        values = {
            "booking_id": booking.id,
            "vehicle_id": vehicle.id,
            "driver_id": driver.id,
            "status": f"T{_token()[:8]}",
        }
        values.update(overrides)
        trip = Trip(id=uuid.uuid4(), **values)
        db.add(trip)
        db.commit()
        db.refresh(trip)
        created["trips"].append(trip.id)
        return trip

    def make_schedule(
        vehicle: Vehicle,
        driver: Driver,
        trip: Trip | None = None,
        booking: Booking | None = None,
        **overrides,
    ) -> Schedule:
        base = datetime.now(timezone.utc) + timedelta(days=1)
        values = {
            "vehicle_id": vehicle.id,
            "driver_id": driver.id,
            "trip_id": trip.id if trip else None,
            "booking_id": booking.id if booking else None,
            "start_time": base,
            "end_time": base + timedelta(hours=4),
            "status": f"S{_token()[:8]}",
            "include_deadhead": False,
        }
        values.update(overrides)
        schedule = Schedule(id=uuid.uuid4(), **values)
        db.add(schedule)
        db.commit()
        db.refresh(schedule)
        created["schedules"].append(schedule.id)
        return schedule

    yield {
        "make_user": make_user,
        "make_customer": make_customer,
        "make_vehicle": make_vehicle,
        "make_driver": make_driver,
        "make_booking": make_booking,
        "make_trip": make_trip,
        "make_schedule": make_schedule,
    }

    db.rollback()
    schedule_filters = []
    if created["schedules"]:
        schedule_filters.append(Schedule.id.in_(created["schedules"]))
    if created["vehicles"]:
        schedule_filters.append(
            Schedule.vehicle_id.in_(created["vehicles"])
        )
    if created["drivers"]:
        schedule_filters.append(Schedule.driver_id.in_(created["drivers"]))
    if created["trips"]:
        schedule_filters.append(Schedule.trip_id.in_(created["trips"]))
    if created["bookings"]:
        schedule_filters.append(
            Schedule.booking_id.in_(created["bookings"])
        )
    if schedule_filters:
        db.query(Schedule).filter(or_(*schedule_filters)).delete(
            synchronize_session=False
        )

    trip_filters = []
    if created["trips"]:
        trip_filters.append(Trip.id.in_(created["trips"]))
    if created["bookings"]:
        trip_filters.append(Trip.booking_id.in_(created["bookings"]))
    if created["vehicles"]:
        trip_filters.append(Trip.vehicle_id.in_(created["vehicles"]))
    if created["drivers"]:
        trip_filters.append(Trip.driver_id.in_(created["drivers"]))
    if trip_filters:
        db.query(Trip).filter(or_(*trip_filters)).delete(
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


def _base_times(offset_days: int = 1):
    start = (
        datetime.now(timezone.utc) + timedelta(days=offset_days)
    ).replace(hour=9, minute=0, second=0, microsecond=0)
    return start, start + timedelta(hours=4)


def _payload(vehicle, driver, **overrides) -> dict:
    start, end = _base_times()
    values = {
        "vehicle_id": str(vehicle.id),
        "driver_id": str(driver.id),
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "status": f"S{_token()[:8]}",
    }
    values.update(overrides)
    return values


def _stack(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    trip = factory["make_trip"](booking, vehicle, driver)
    return staff, booking, vehicle, driver, trip


def test_create_schedule_without_trip_or_booking(factory):
    staff, _, vehicle, driver, _ = _stack(factory)
    status = f"S{_token()[:8]}"
    # Module 7.1 (D-01): the stack's trip occupies this vehicle/driver during
    # its booking window (days 1-2), so the schedule is placed after it.
    start, end = _base_times(offset_days=5)

    response = client.post(
        BASE,
        json=_payload(
            vehicle,
            driver,
            status=status,
            start_time=start.isoformat(),
            end_time=end.isoformat(),
        ),
        headers=_headers(staff),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["vehicle_id"] == str(vehicle.id)
    assert body["driver_id"] == str(driver.id)
    assert body["trip_id"] is None
    assert body["booking_id"] is None
    assert body["vehicle_license_plate"] == vehicle.license_plate
    assert body["driver_name"] == driver.user.full_name
    assert body["status"] == status
    assert body["include_deadhead"] is False
    assert body["start_time"] is not None
    assert body["end_time"] is not None

    # Creating a schedule must not mutate the linked resources.
    assert vehicle.status == "AVAILABLE"
    assert driver.status == "ACTIVE"


def test_create_schedule_with_links_as_admin(factory):
    admin = factory["make_user"]("ADMIN")
    _, booking, vehicle, driver, trip = _stack(factory)

    response = client.post(
        BASE,
        json=_payload(
            vehicle,
            driver,
            trip_id=str(trip.id),
            booking_id=str(booking.id),
            include_deadhead=True,
        ),
        headers=_headers(admin),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["trip_id"] == str(trip.id)
    assert body["booking_id"] == str(booking.id)
    assert body["include_deadhead"] is True


def test_create_schedule_missing_links(factory):
    staff, _, vehicle, driver, _ = _stack(factory)
    headers = _headers(staff)

    missing_vehicle = client.post(
        BASE,
        json=_payload(vehicle, driver, vehicle_id=str(uuid.uuid4())),
        headers=headers,
    )
    assert missing_vehicle.status_code == 404, missing_vehicle.text
    assert missing_vehicle.json()["detail"] == "Vehicle not found"

    missing_driver = client.post(
        BASE,
        json=_payload(vehicle, driver, driver_id=str(uuid.uuid4())),
        headers=headers,
    )
    assert missing_driver.status_code == 404, missing_driver.text
    assert missing_driver.json()["detail"] == "Driver not found"

    missing_trip = client.post(
        BASE,
        json=_payload(vehicle, driver, trip_id=str(uuid.uuid4())),
        headers=headers,
    )
    assert missing_trip.status_code == 404, missing_trip.text
    assert missing_trip.json()["detail"] == "Trip not found"

    missing_booking = client.post(
        BASE,
        json=_payload(vehicle, driver, booking_id=str(uuid.uuid4())),
        headers=headers,
    )
    assert missing_booking.status_code == 404, missing_booking.text
    assert missing_booking.json()["detail"] == "Booking not found"


def test_create_schedule_validation(factory):
    staff, _, vehicle, driver, _ = _stack(factory)
    headers = _headers(staff)
    valid = _payload(vehicle, driver)

    missing_status = dict(valid)
    missing_status.pop("status")
    assert (
        client.post(BASE, json=missing_status, headers=headers).status_code
        == 422
    )

    missing_vehicle = dict(valid)
    missing_vehicle.pop("vehicle_id")
    assert (
        client.post(BASE, json=missing_vehicle, headers=headers).status_code
        == 422
    )

    missing_start = dict(valid)
    missing_start.pop("start_time")
    assert (
        client.post(BASE, json=missing_start, headers=headers).status_code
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
    assert (
        client.post(
            BASE, json=valid | {"vehicle_id": "not-a-uuid"}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE, json=valid | {"unexpected_field": 1}, headers=headers
        ).status_code
        == 422
    )

    start, end = _base_times()
    assert (
        client.post(
            BASE,
            json=valid
            | {
                "start_time": end.isoformat(),
                "end_time": start.isoformat(),
            },
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            BASE,
            json=valid
            | {
                "start_time": start.isoformat(),
                "end_time": start.isoformat(),
            },
            headers=headers,
        ).status_code
        == 422
    )


def test_create_schedule_authorization(factory):
    _, _, vehicle, driver, _ = _stack(factory)
    customer_user = factory["make_user"]("CUSTOMER")
    driver_user = driver.user
    payload = _payload(vehicle, driver)

    assert client.post(BASE, json=payload).status_code == 401
    assert (
        client.post(
            BASE,
            json=payload,
            headers={"Authorization": "Bearer not-a-real-token"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            BASE, json=payload, headers=_headers(customer_user)
        ).status_code
        == 403
    )
    assert (
        client.post(
            BASE, json=payload, headers=_headers(driver_user)
        ).status_code
        == 403
    )


def test_list_search_filter_pagination(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](
        customer, pickup_address="Pytest Schedule Pickup"
    )
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    trip = factory["make_trip"](booking, vehicle, driver)
    token = _token()
    status = f"S{token[:8]}"

    day_one_start, day_one_end = _base_times(1)
    day_two_start, day_two_end = _base_times(3)

    schedules = [
        factory["make_schedule"](
            vehicle,
            driver,
            trip=trip,
            booking=booking,
            status=status,
            start_time=day_one_start,
            end_time=day_one_end,
        ),
        factory["make_schedule"](
            vehicle,
            driver,
            trip=trip,
            booking=booking,
            status=status,
            start_time=day_one_start + timedelta(hours=5),
            end_time=day_one_end + timedelta(hours=5),
        ),
        factory["make_schedule"](
            vehicle,
            driver,
            trip=trip,
            booking=booking,
            status=status,
            start_time=day_two_start,
            end_time=day_two_end,
        ),
    ]

    by_search_plate = client.get(
        BASE, params={"search": vehicle.license_plate}, headers=_headers(staff)
    )
    assert by_search_plate.status_code == 200, by_search_plate.text
    assert by_search_plate.json()["total"] == 3

    by_search_driver = client.get(
        BASE,
        params={"search": driver.user.full_name},
        headers=_headers(staff),
    )
    assert by_search_driver.status_code == 200, by_search_driver.text
    assert by_search_driver.json()["total"] == 3

    by_date = client.get(
        BASE,
        params={
            "search": vehicle.license_plate,
            "date": day_two_start.date().isoformat(),
        },
        headers=_headers(staff),
    )
    assert by_date.status_code == 200, by_date.text
    assert by_date.json()["total"] == 1
    assert by_date.json()["items"][0]["id"] == str(schedules[2].id)

    by_status = client.get(
        BASE,
        params={"status": status.lower(), "vehicle_id": str(vehicle.id)},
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

    by_driver = client.get(
        BASE, params={"driver_id": str(driver.id)}, headers=_headers(staff)
    )
    assert by_driver.status_code == 200, by_driver.text
    assert by_driver.json()["total"] == 3

    by_trip = client.get(
        BASE, params={"trip_id": str(trip.id)}, headers=_headers(staff)
    )
    assert by_trip.status_code == 200, by_trip.text
    assert by_trip.json()["total"] == 3

    by_booking_search = client.get(
        BASE,
        params={
            "search": "Pytest Schedule Pickup",
            "vehicle_id": str(vehicle.id),
        },
        headers=_headers(staff),
    )
    assert by_booking_search.status_code == 200, by_booking_search.text
    assert by_booking_search.json()["total"] == 3

    page = client.get(
        BASE,
        params={"skip": 1, "limit": 1, "vehicle_id": str(vehicle.id)},
        headers=_headers(staff),
    )
    assert page.status_code == 200, page.text
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1
    assert page.json()["items"][0]["id"] == str(schedules[1].id)

    assert (
        client.get(BASE, params={"date": "not-a-date"}).status_code == 401
    )
    assert (
        client.get(
            BASE, params={"date": "not-a-date"}, headers=_headers(staff)
        ).status_code
        == 422
    )


def test_detail_and_authorization(factory):
    staff = factory["make_user"]("STAFF")
    _, _, vehicle, driver, _ = _stack(factory)
    schedule = factory["make_schedule"](vehicle, driver)
    customer_user = factory["make_user"]("CUSTOMER")

    response = client.get(
        f"{BASE}/{schedule.id}", headers=_headers(staff)
    )
    assert response.status_code == 200, response.text
    assert response.json()["id"] == str(schedule.id)
    assert (
        response.json()["vehicle_license_plate"] == vehicle.license_plate
    )

    assert (
        client.get(
            f"{BASE}/{schedule.id}", headers=_headers(customer_user)
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"{BASE}/{schedule.id}", headers=_headers(driver.user)
        ).status_code
        == 403
    )
    assert client.get(f"{BASE}/{schedule.id}").status_code == 401
    assert (
        client.get(f"{BASE}/{uuid.uuid4()}", headers=_headers(staff)).status_code
        == 404
    )
    assert (
        client.get(f"{BASE}/not-a-uuid", headers=_headers(staff)).status_code
        == 422
    )
    assert (
        client.get(f"{BASE}/{uuid.uuid4()}").status_code
        == 401
    )


def test_update_schedule(factory):
    staff = factory["make_user"]("STAFF")
    _, booking, vehicle, driver, trip = _stack(factory)
    other_vehicle = factory["make_vehicle"]()
    other_driver = factory["make_driver"]()
    original_status = f"S{_token()[:8]}"
    schedule = factory["make_schedule"](
        vehicle,
        driver,
        trip=trip,
        booking=booking,
        status=original_status,
    )
    new_start, new_end = _base_times(4)

    response = client.put(
        f"{BASE}/{schedule.id}",
        json={
            "vehicle_id": str(other_vehicle.id),
            "driver_id": str(other_driver.id),
            "start_time": new_start.isoformat(),
            "end_time": new_end.isoformat(),
            "include_deadhead": True,
        },
        headers=_headers(staff),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["vehicle_id"] == str(other_vehicle.id)
    assert body["driver_id"] == str(other_driver.id)
    assert body["vehicle_license_plate"] == other_vehicle.license_plate
    assert body["driver_name"] == other_driver.user.full_name
    assert body["include_deadhead"] is True
    assert body["status"] == original_status
    assert body["trip_id"] == str(trip.id)

    # Nullable links can be cleared explicitly.
    cleared = client.put(
        f"{BASE}/{schedule.id}",
        json={"trip_id": None, "booking_id": None},
        headers=_headers(staff),
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["trip_id"] is None
    assert cleared.json()["booking_id"] is None


def test_update_validation_and_authorization(factory):
    staff = factory["make_user"]("STAFF")
    _, _, vehicle, driver, _ = _stack(factory)
    # Store the schedule on the same fixed-hour window the assertions below
    # use. The factory default starts at "now + 1 day", so whether the partial
    # update further down (start = end + 1h) passed the stored end_time used to
    # depend on the time of day the suite ran.
    start, end = _base_times(1)
    schedule = factory["make_schedule"](
        vehicle, driver, start_time=start, end_time=end
    )
    customer_user = factory["make_user"]("CUSTOMER")
    headers = _headers(staff)

    assert (
        client.put(
            f"{BASE}/{uuid.uuid4()}",
            json={"include_deadhead": True},
            headers=headers,
        ).status_code
        == 404
    )

    missing_vehicle = client.put(
        f"{BASE}/{schedule.id}",
        json={"vehicle_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert missing_vehicle.status_code == 404, missing_vehicle.text
    assert missing_vehicle.json()["detail"] == "Vehicle not found"

    missing_trip = client.put(
        f"{BASE}/{schedule.id}",
        json={"trip_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert missing_trip.status_code == 404, missing_trip.text
    assert missing_trip.json()["detail"] == "Trip not found"

    null_vehicle = client.put(
        f"{BASE}/{schedule.id}",
        json={"vehicle_id": None},
        headers=headers,
    )
    assert null_vehicle.status_code == 422, null_vehicle.text

    inverted = client.put(
        f"{BASE}/{schedule.id}",
        json={
            "start_time": end.isoformat(),
            "end_time": start.isoformat(),
        },
        headers=headers,
    )
    assert inverted.status_code == 422, inverted.text

    # Partial update is validated against the stored other boundary.
    partial = client.put(
        f"{BASE}/{schedule.id}",
        json={"start_time": (end + timedelta(hours=1)).isoformat()},
        headers=headers,
    )
    assert partial.status_code == 422, partial.text

    assert (
        client.put(
            f"{BASE}/{schedule.id}",
            json={"include_deadhead": True},
            headers=_headers(customer_user),
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{BASE}/{schedule.id}",
            json={"include_deadhead": True},
            headers=_headers(driver.user),
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"{BASE}/{schedule.id}", json={"include_deadhead": True}
        ).status_code
        == 401
    )


def test_patch_status(factory):
    staff = factory["make_user"]("STAFF")
    _, _, vehicle, driver, _ = _stack(factory)
    schedule = factory["make_schedule"](vehicle, driver)
    customer_user = factory["make_user"]("CUSTOMER")
    headers = _headers(staff)

    for status_value in ("DRAFT", "  CONFIRMED  ", "CANCELLED"):
        response = client.patch(
            f"{BASE}/{schedule.id}/status",
            json={"status": status_value},
            headers=headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status_value.strip()

    assert (
        client.patch(
            f"{BASE}/{schedule.id}/status",
            json={"status": "   "},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{schedule.id}/status",
            json={"status": "X" * 21},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{uuid.uuid4()}/status",
            json={"status": "DRAFT"},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{BASE}/not-a-uuid/status",
            json={"status": "DRAFT"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{BASE}/{schedule.id}/status",
            json={"status": "DRAFT"},
            headers=_headers(customer_user),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{BASE}/{schedule.id}/status",
            json={"status": "DRAFT"},
            headers=_headers(driver.user),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"{BASE}/{schedule.id}/status", json={"status": "DRAFT"}
        ).status_code
        == 401
    )


def test_regressions_other_modules(factory):
    staff = factory["make_user"]("STAFF")

    for path in ("/api/v1/vehicles/", "/api/v1/drivers", "/api/v1/customers"):
        assert (
            client.get(path, headers=_headers(staff)).status_code == 200
        ), path

    bookings = client.get("/api/v1/bookings", headers=_headers(staff))
    assert bookings.status_code == 200, bookings.text

    trips = client.get("/api/v1/trips", headers=_headers(staff))
    assert trips.status_code == 200, trips.text

    me = client.get("/api/v1/auth/me", headers=_headers(staff))
    assert me.status_code == 200, me.text
    assert me.json()["role"] == "STAFF"
