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
from app.models.incident import Incident
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
BASE = "/api/v1/incidents"
TRIPS = "/api/v1/trips"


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
            full_name=f"Pytest Incident {role.title()} {token}",
            email=(
                f"pytest.incident.{token.lower()}.{role.lower()}"
                "@example.com"
            ),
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

    def make_customer(**overrides) -> Customer:
        token = _token()
        values = {
            "user_id": None,
            "full_name": f"Pytest Incident Customer {token}",
            "phone": _phone(),
            "email": (
                f"pytest.incident.guest.{token.lower()}@example.com"
            ),
            "loyalty_class": None,
            "notes": None,
        }
        values.update(overrides)
        customer = Customer(id=uuid.uuid4(), **values)
        db.add(customer)
        db.commit()
        db.refresh(customer)
        created["customers"].append(customer.id)
        return customer

    def make_vehicle(**overrides) -> Vehicle:
        token = _token()
        values = {
            "license_plate": f"PIC{token[:8]}",
            "vehicle_type": "Coach",
            "seat_capacity": 29,
            "brand": "Pytest",
            "model": "IncidentModel",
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
            "license_number": f"PIC-{token}",
            "license_class": "D",
            "license_expiry": (
                datetime.now(timezone.utc).date() + timedelta(days=365)
            ),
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
            "destination": "Hai Phong",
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
            "actual_start": None,
            "actual_end": None,
            "distance_km": None,
            "status": "CONFIRMED",
        }
        values.update(overrides)
        trip = Trip(id=uuid.uuid4(), **values)
        db.add(trip)
        db.commit()
        db.refresh(trip)
        created["trips"].append(trip.id)
        return trip

    def make_schedule(trip: Trip, **overrides) -> Schedule:
        start = datetime.now(timezone.utc) + timedelta(days=1)
        values = {
            "vehicle_id": trip.vehicle_id,
            "driver_id": trip.driver_id,
            "trip_id": trip.id,
            "booking_id": trip.booking_id,
            "start_time": start,
            "end_time": start + timedelta(hours=4),
            "status": "CONFIRMED",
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
    incident_filters = [Incident.description.like("Pytest Incident%")]
    for key, column in (
        ("vehicles", Incident.vehicle_id),
        ("drivers", Incident.driver_id),
        ("trips", Incident.trip_id),
        ("schedules", Incident.schedule_id),
    ):
        if created[key]:
            incident_filters.append(column.in_(created[key]))
    db.query(Incident).filter(or_(*incident_filters)).delete(
        synchronize_session=False
    )

    if created["schedules"]:
        db.query(Schedule).filter(
            Schedule.id.in_(created["schedules"])
        ).delete(synchronize_session=False)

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
        db.query(Schedule).filter(
            Schedule.trip_id.in_(trip_ids)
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


def _payload(**overrides) -> dict:
    values = {
        "incident_type": "VEHICLE",
        "category": "BREAKDOWN",
        "description": f"Pytest Incident {_token()}",
    }
    values.update(overrides)
    return values


def _create(headers: dict, **overrides) -> dict:
    response = client.post(BASE, json=_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def _stack(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    trip = factory["make_trip"](booking, vehicle, driver)
    schedule = factory["make_schedule"](trip)
    return staff, customer, booking, vehicle, driver, trip, schedule


def test_create_incident_with_links(factory):
    staff, _, _, vehicle, driver, trip, schedule = _stack(factory)
    occurred_at = datetime.now(timezone.utc) - timedelta(hours=2)
    description = f"Pytest Incident collision {_token()}"

    response = client.post(
        BASE,
        json=_payload(
            incident_type="VEHICLE",
            category="COLLISION",
            description=description,
            occurred_at=occurred_at.isoformat(),
            vehicle_id=str(vehicle.id),
            driver_id=str(driver.id),
            trip_id=str(trip.id),
            schedule_id=str(schedule.id),
        ),
        headers=_headers(staff),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["incident_type"] == "VEHICLE"
    assert body["category"] == "COLLISION"
    assert body["description"] == description
    assert body["vehicle_id"] == str(vehicle.id)
    assert body["driver_id"] == str(driver.id)
    assert body["trip_id"] == str(trip.id)
    assert body["schedule_id"] == str(schedule.id)
    assert body["occurred_at"] is not None

    detail = client.get(f"{BASE}/{body['id']}", headers=_headers(staff))
    assert detail.status_code == 200, detail.text
    assert detail.json()["description"] == description

    # Recording an incident must not change the vehicle status automatically.
    vehicle_response = client.get(
        f"/api/v1/vehicles/{vehicle.id}", headers=_headers(staff)
    )
    assert vehicle_response.status_code == 200, vehicle_response.text
    assert vehicle_response.json()["status"] == "AVAILABLE"


def test_create_standalone_incident(factory):
    staff = factory["make_user"]("STAFF")
    body = _create(
        _headers(staff),
        incident_type="route",
        category="severe_traffic",
        description=f"Pytest Incident standalone {_token()}",
    )
    assert body["incident_type"] == "ROUTE"
    assert body["category"] == "SEVERE_TRAFFIC"
    assert body["vehicle_id"] is None
    assert body["driver_id"] is None
    assert body["trip_id"] is None
    assert body["schedule_id"] is None
    assert body["occurred_at"] is not None


def test_create_incident_validation(factory):
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)

    invalid_type = client.post(
        BASE, json=_payload(incident_type="FIRE"), headers=headers
    )
    assert invalid_type.status_code == 422, invalid_type.text

    invalid_category = client.post(
        BASE, json=_payload(category="TRAFFIC"), headers=headers
    )
    assert invalid_category.status_code == 422, invalid_category.text

    empty_description = client.post(
        BASE, json=_payload(description="   "), headers=headers
    )
    assert empty_description.status_code == 422, empty_description.text

    unknown_field = client.post(
        BASE, json=_payload(severity="HIGH"), headers=headers
    )
    assert unknown_field.status_code == 422, unknown_field.text


def test_create_incident_missing_links(factory):
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)

    for field in ("vehicle_id", "driver_id", "trip_id", "schedule_id"):
        response = client.post(
            BASE,
            json=_payload(**{field: str(uuid.uuid4())}),
            headers=headers,
        )
        assert response.status_code == 404, response.text
        expected = {
            "vehicle_id": "Vehicle not found",
            "driver_id": "Driver not found",
            "trip_id": "Trip not found",
            "schedule_id": "Schedule not found",
        }[field]
        assert response.json()["detail"] == expected


def test_incident_permissions(factory):
    customer = factory["make_customer"]()
    customer_user = factory["make_user"]("CUSTOMER")
    driver = factory["make_driver"]()

    anonymous = client.get(BASE)
    assert anonymous.status_code == 401, anonymous.text

    for user in (customer_user, driver.user):
        headers = _headers(user)
        listed = client.get(BASE, headers=headers)
        assert listed.status_code == 403, listed.text
        created = client.post(BASE, json=_payload(), headers=headers)
        assert created.status_code == 403, created.text

    # Unused fixture value keeps the customer cleanup path exercised.
    assert customer.id is not None


def test_list_incidents_filters_and_pagination(factory):
    staff = factory["make_user"]("STAFF")
    headers = _headers(staff)
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle_one = factory["make_vehicle"]()
    vehicle_two = factory["make_vehicle"]()
    driver = factory["make_driver"]()
    trip = factory["make_trip"](booking, vehicle_one, driver)
    now = datetime.now(timezone.utc)
    # TASK 26 (ISSUE-06): every query below is narrowed with search=<run> so it
    # only counts the three incidents this test creates, whatever else the
    # shared test database holds (other tests, E2E runs).
    run = _token()

    first = _create(
        headers,
        incident_type="VEHICLE",
        category="BREAKDOWN",
        description=f"Pytest Incident engine failure {run}",
        occurred_at=(now - timedelta(hours=3)).isoformat(),
        vehicle_id=str(vehicle_one.id),
        driver_id=str(driver.id),
        trip_id=str(trip.id),
    )
    second = _create(
        headers,
        incident_type="DRIVER",
        category="CUSTOMER_LATE",
        description=f"Pytest Incident late arrival {run}",
        occurred_at=(now - timedelta(hours=2)).isoformat(),
        vehicle_id=str(vehicle_two.id),
    )
    third = _create(
        headers,
        incident_type="ROUTE",
        category="SEVERE_TRAFFIC",
        description=f"Pytest Incident traffic jam {run}",
        occurred_at=(now - timedelta(hours=1)).isoformat(),
    )

    by_type = client.get(
        BASE, params={"incident_type": "vehicle", "search": run}, headers=headers
    )
    assert by_type.status_code == 200, by_type.text
    assert by_type.json()["total"] == 1
    assert by_type.json()["items"][0]["id"] == first["id"]

    by_category = client.get(
        BASE, params={"category": "BREAKDOWN", "search": run}, headers=headers
    )
    assert by_category.status_code == 200, by_category.text
    assert by_category.json()["total"] == 1

    by_vehicle = client.get(
        BASE, params={"vehicle_id": str(vehicle_one.id), "search": run}, headers=headers
    )
    assert by_vehicle.status_code == 200, by_vehicle.text
    assert by_vehicle.json()["total"] == 1
    assert by_vehicle.json()["items"][0]["id"] == first["id"]

    by_driver = client.get(
        BASE, params={"driver_id": str(driver.id), "search": run}, headers=headers
    )
    assert by_driver.status_code == 200, by_driver.text
    assert by_driver.json()["total"] == 1

    by_trip = client.get(
        BASE, params={"trip_id": str(trip.id), "search": run}, headers=headers
    )
    assert by_trip.status_code == 200, by_trip.text
    assert by_trip.json()["total"] == 1

    by_search = client.get(
        BASE, params={"search": f"traffic jam {run}"}, headers=headers
    )
    assert by_search.status_code == 200, by_search.text
    assert by_search.json()["total"] == 1
    assert by_search.json()["items"][0]["id"] == third["id"]

    page = client.get(
        BASE, params={"skip": 1, "limit": 1, "search": run}, headers=headers
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 3
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1
    assert page.json()["items"][0]["id"] == second["id"]

    invalid_type = client.get(
        BASE, params={"incident_type": "FIRE"}, headers=headers
    )
    assert invalid_type.status_code == 400, invalid_type.text

    invalid_category = client.get(
        BASE, params={"category": "TRAFFIC"}, headers=headers
    )
    assert invalid_category.status_code == 400, invalid_category.text


def test_get_incident_not_found(factory):
    staff = factory["make_user"]("STAFF")
    response = client.get(
        f"{BASE}/{uuid.uuid4()}", headers=_headers(staff)
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Incident not found"


def test_update_incident(factory):
    staff, _, _, vehicle, driver, trip, schedule = _stack(factory)
    headers = _headers(staff)
    body = _create(
        headers,
        vehicle_id=str(vehicle.id),
        driver_id=str(driver.id),
        trip_id=str(trip.id),
        schedule_id=str(schedule.id),
    )

    new_time = datetime.now(timezone.utc) - timedelta(minutes=30)
    updated = client.put(
        f"{BASE}/{body['id']}",
        json={
            "incident_type": "PASSENGER",
            "category": "OTHER",
            "description": f"Pytest Incident updated {_token()}",
            "occurred_at": new_time.isoformat(),
            "vehicle_id": None,
            "schedule_id": None,
        },
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    updated_body = updated.json()
    assert updated_body["incident_type"] == "PASSENGER"
    assert updated_body["category"] == "OTHER"
    assert updated_body["description"].startswith("Pytest Incident updated")
    assert updated_body["vehicle_id"] is None
    assert updated_body["schedule_id"] is None
    assert updated_body["driver_id"] == str(driver.id)
    assert updated_body["trip_id"] == str(trip.id)

    invalid_enum = client.put(
        f"{BASE}/{body['id']}",
        json={"incident_type": "FIRE"},
        headers=headers,
    )
    assert invalid_enum.status_code == 422, invalid_enum.text

    null_description = client.put(
        f"{BASE}/{body['id']}",
        json={"description": None},
        headers=headers,
    )
    assert null_description.status_code == 422, null_description.text

    missing_link = client.put(
        f"{BASE}/{body['id']}",
        json={"vehicle_id": str(uuid.uuid4())},
        headers=headers,
    )
    assert missing_link.status_code == 404, missing_link.text
    assert missing_link.json()["detail"] == "Vehicle not found"

    driver_headers = _headers(driver.user)
    forbidden = client.put(
        f"{BASE}/{body['id']}",
        json={"description": "Pytest Incident driver edit"},
        headers=driver_headers,
    )
    assert forbidden.status_code == 403, forbidden.text

    missing_incident = client.put(
        f"{BASE}/{uuid.uuid4()}",
        json={"description": "Pytest Incident missing"},
        headers=headers,
    )
    assert missing_incident.status_code == 404, missing_incident.text


def test_report_trip_incident_as_assigned_driver(factory):
    staff = factory["make_user"]("STAFF")
    customer = factory["make_customer"]()
    booking = factory["make_booking"](customer)
    vehicle = factory["make_vehicle"]()
    assigned_driver = factory["make_driver"]()
    other_driver = factory["make_driver"]()
    trip = factory["make_trip"](booking, vehicle, assigned_driver)
    description = f"Pytest Incident trip report {_token()}"

    response = client.post(
        f"{TRIPS}/{trip.id}/incidents",
        json={
            "incident_type": "VEHICLE",
            "category": "COLLISION",
            "description": description,
        },
        headers=_headers(assigned_driver.user),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["trip_id"] == str(trip.id)
    assert body["vehicle_id"] == str(vehicle.id)
    assert body["driver_id"] == str(assigned_driver.id)
    assert body["description"] == description

    other_response = client.post(
        f"{TRIPS}/{trip.id}/incidents",
        json={
            "incident_type": "DRIVER",
            "category": "OTHER",
            "description": f"Pytest Incident other driver {_token()}",
        },
        headers=_headers(other_driver.user),
    )
    assert other_response.status_code == 403, other_response.text

    staff_response = client.post(
        f"{TRIPS}/{trip.id}/incidents",
        json={
            "incident_type": "ROUTE",
            "category": "SEVERE_TRAFFIC",
            "description": f"Pytest Incident staff report {_token()}",
        },
        headers=_headers(staff),
    )
    assert staff_response.status_code == 201, staff_response.text

    driver_without_profile = factory["make_user"]("DRIVER")
    no_profile_response = client.post(
        f"{TRIPS}/{trip.id}/incidents",
        json={
            "incident_type": "DRIVER",
            "category": "OTHER",
            "description": f"Pytest Incident no profile {_token()}",
        },
        headers=_headers(driver_without_profile),
    )
    assert no_profile_response.status_code == 403, no_profile_response.text

    missing_trip = client.post(
        f"{TRIPS}/{uuid.uuid4()}/incidents",
        json={
            "incident_type": "OTHER",
            "category": "OTHER",
            "description": f"Pytest Incident missing trip {_token()}",
        },
        headers=_headers(staff),
    )
    assert missing_trip.status_code == 404, missing_trip.text
    assert missing_trip.json()["detail"] == "Trip not found"

    vehicle_response = client.get(
        f"/api/v1/vehicles/{vehicle.id}", headers=_headers(staff)
    )
    assert vehicle_response.status_code == 200, vehicle_response.text
    assert vehicle_response.json()["status"] == "AVAILABLE"
