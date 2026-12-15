"""Vehicle/driver overlap guard on every Trip write path (TASK 17).

Runs against the development database like the other API tests. Every row is
created with fresh UUIDs and removed in the fixture teardown; pre-existing rows
are never read for assertions or modified.
"""

import threading
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import or_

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
TRIPS = "/api/v1/trips"
BOOKINGS = "/api/v1/bookings"


def _token() -> str:
    return uuid.uuid4().hex[:8].upper()


def _headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


@pytest.fixture
def env():
    db = SessionLocal()
    created = {k: [] for k in ("users", "customers", "vehicles", "drivers", "bookings", "schedules")}
    # Far in the future so no real operational data can share the window.
    t0 = (datetime.now(timezone.utc) + timedelta(days=400)).replace(minute=0, second=0, microsecond=0)

    def add(kind, obj):
        db.add(obj)
        db.commit()
        db.refresh(obj)
        created[kind].append(obj.id)
        return obj

    def user(role="STAFF"):
        t = _token()
        return add("users", User(id=uuid.uuid4(), full_name=f"Pytest Guard {role} {t}", email=f"pytest.guard.{t.lower()}@example.com",
                                 phone=f"09{uuid.uuid4().int % 100_000_000:08d}", password_hash=hash_password("Pytest-Passw0rd-123", rounds=4),
                                 role=role, is_active=True))

    def vehicle():
        return add("vehicles", Vehicle(id=uuid.uuid4(), license_plate=f"PYTGD{_token()}", vehicle_type="Coach", seat_capacity=45,
                                       brand="Pytest", model=None, manufacture_year=2024, fuel_consumption=Decimal("20"),
                                       status="AVAILABLE", registration_expiry=None, insurance_expiry=None,
                                       current_odometer=Decimal("1"), is_active=True))

    def driver():
        u = user("DRIVER")
        return add("drivers", Driver(id=uuid.uuid4(), user_id=u.id, license_number=f"PYTGD-{_token()}", license_class="E",
                                     license_expiry=(t0 + timedelta(days=365)).date(), status="ACTIVE"))

    def booking(start_h, end_h):
        c = add("customers", Customer(id=uuid.uuid4(), user_id=None, full_name=f"Pytest Guard Customer {_token()}",
                                      phone=f"09{uuid.uuid4().int % 100_000_000:08d}", email=None, loyalty_class=None, notes=None))
        return add("bookings", Booking(id=uuid.uuid4(), customer_id=c.id, pickup_address="A", destination="B",
                                       departure_time=t0 + timedelta(hours=start_h), return_time=t0 + timedelta(hours=end_h),
                                       passenger_count=10, requested_seat_capacity=29, status="PENDING"))

    def schedule(v, d, start_h, end_h, status):
        return add("schedules", Schedule(id=uuid.uuid4(), vehicle_id=v.id, driver_id=d.id, start_time=t0 + timedelta(hours=start_h),
                                         end_time=t0 + timedelta(hours=end_h), status=status, include_deadhead=False))

    yield {"db": db, "t0": t0, "user": user, "vehicle": vehicle, "driver": driver, "booking": booking, "schedule": schedule}

    db.rollback()
    trip_filters = []
    if created["vehicles"]:
        trip_filters.append(Trip.vehicle_id.in_(created["vehicles"]))
    if created["drivers"]:
        trip_filters.append(Trip.driver_id.in_(created["drivers"]))
    if created["bookings"]:
        trip_filters.append(Trip.booking_id.in_(created["bookings"]))
    if trip_filters:
        db.query(Trip).filter(or_(*trip_filters)).delete(synchronize_session=False)
    for model, key in ((Schedule, "schedules"), (Booking, "bookings"), (Customer, "customers"),
                       (Driver, "drivers"), (Vehicle, "vehicles"), (User, "users")):
        if created[key]:
            db.query(model).filter(model.id.in_(created[key])).delete(synchronize_session=False)
    db.commit()
    db.close()


def _trip(booking, vehicle, driver, status="PLANNED"):
    return {"booking_id": str(booking.id), "vehicle_id": str(vehicle.id), "driver_id": str(driver.id), "status": status}


def test_create_trip_rejects_vehicle_or_driver_overlap(env):
    staff = _headers(env["user"]())
    v1, v2 = env["vehicle"](), env["vehicle"]()
    d1, d2 = env["driver"](), env["driver"]()
    b1 = env["booking"](0, 4)
    b2 = env["booking"](2, 6)   # overlaps b1
    b3 = env["booking"](5, 7)   # after b1

    assert client.post(TRIPS, json=_trip(b1, v1, d1), headers=staff).status_code == 201

    same_vehicle = client.post(TRIPS, json=_trip(b2, v1, d2), headers=staff)
    assert same_vehicle.status_code == 409 and "Trùng giờ" in same_vehicle.json()["detail"]
    assert v1.license_plate in same_vehicle.json()["detail"]

    same_driver = client.post(TRIPS, json=_trip(b2, v2, d1), headers=staff)
    assert same_driver.status_code == 409 and "Tài xế" in same_driver.json()["detail"]

    assert client.post(TRIPS, json=_trip(b2, v2, d2), headers=staff).status_code == 201
    assert client.post(TRIPS, json=_trip(b3, v1, d1), headers=staff).status_code == 201

    db = env["db"]
    db.expire_all()
    assert db.query(Trip).filter(Trip.vehicle_id.in_([v1.id, v2.id])).count() == 3


def test_update_trip_rechecks_overlap_but_not_against_itself(env):
    staff = _headers(env["user"]())
    v1, v2 = env["vehicle"](), env["vehicle"]()
    d1, d2 = env["driver"](), env["driver"]()
    b1, b2 = env["booking"](0, 4), env["booking"](2, 6)
    trip_a = client.post(TRIPS, json=_trip(b1, v1, d1), headers=staff).json()
    trip_b = client.post(TRIPS, json=_trip(b2, v2, d2), headers=staff).json()

    moved = client.put(f"{TRIPS}/{trip_b['id']}", json={"vehicle_id": str(v1.id)}, headers=staff)
    assert moved.status_code == 409
    # Re-saving the trip's own assignment is not a conflict with itself.
    assert client.put(f"{TRIPS}/{trip_a['id']}", json={"vehicle_id": str(v1.id), "driver_id": str(d1.id)},
                      headers=staff).status_code == 200
    # Fields that do not touch the assignment are not re-checked.
    assert client.put(f"{TRIPS}/{trip_b['id']}", json={"distance_km": 12.5}, headers=staff).status_code == 200

    db = env["db"]
    db.expire_all()
    assert db.get(Trip, uuid.UUID(trip_b["id"])).vehicle_id == v2.id  # rejected update wrote nothing


def test_booking_time_change_cannot_create_overlap(env):
    staff = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    b1, b3 = env["booking"](0, 4), env["booking"](5, 7)
    assert client.post(TRIPS, json=_trip(b1, v, d), headers=staff).status_code == 201
    assert client.post(TRIPS, json=_trip(b3, v, d), headers=staff).status_code == 201
    t0 = env["t0"]

    clash = client.put(f"{BOOKINGS}/{b3.id}", json={"departure_time": (t0 + timedelta(hours=3)).isoformat()}, headers=staff)
    assert clash.status_code == 409 and "Trùng giờ" in clash.json()["detail"]

    later = client.put(f"{BOOKINGS}/{b3.id}", json={"departure_time": (t0 + timedelta(hours=6)).isoformat(),
                                                    "return_time": (t0 + timedelta(hours=8)).isoformat()}, headers=staff)
    assert later.status_code == 200, later.text

    db = env["db"]
    db.expire_all()
    assert db.get(Booking, b3.id).departure_time == t0 + timedelta(hours=6)


def test_schedule_occupies_unless_cancelled(env):
    staff = _headers(env["user"]())
    v1, v2 = env["vehicle"](), env["vehicle"]()
    d1, d2 = env["driver"](), env["driver"]()
    env["schedule"](v1, d1, 1, 3, "DRAFT")
    env["schedule"](v2, d2, 1, 3, "CANCELLED")
    b = env["booking"](0, 4)

    blocked = client.post(TRIPS, json=_trip(b, v1, d2), headers=staff)
    assert blocked.status_code == 409 and "lịch" in blocked.json()["detail"]
    assert client.post(TRIPS, json=_trip(b, v2, d2), headers=staff).status_code == 201


def test_concurrent_creates_on_same_vehicle_only_one_wins(env):
    staff = _headers(env["user"]())
    v = env["vehicle"]()
    d1, d2 = env["driver"](), env["driver"]()
    payloads = [_trip(env["booking"](0, 4), v, d1), _trip(env["booking"](1, 5), v, d2)]
    barrier = threading.Barrier(len(payloads))
    codes: list[int] = []

    def send(payload):
        local = TestClient(app)
        barrier.wait()
        codes.append(local.post(TRIPS, json=payload, headers=staff).status_code)

    threads = [threading.Thread(target=send, args=(p,)) for p in payloads]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert sorted(codes) == [201, 409]
    db = env["db"]
    db.expire_all()
    assert db.query(Trip).filter(Trip.vehicle_id == v.id).count() == 1


def test_invalid_trip_status_is_rejected(env):
    staff = _headers(env["user"]())
    v, d, b = env["vehicle"](), env["driver"](), env["booking"](0, 2)
    assert client.post(TRIPS, json=_trip(b, v, d, status="DONE"), headers=staff).status_code == 422
    created = client.post(TRIPS, json=_trip(b, v, d, status="planned"), headers=staff)
    assert created.status_code == 201 and created.json()["status"] == "PLANNED"
    trip_id = created.json()["id"]
    assert client.patch(f"{TRIPS}/{trip_id}/status", json={"status": "RUNNING"}, headers=staff).status_code == 422
    assert client.patch(f"{TRIPS}/{trip_id}/status", json={"status": "incident"}, headers=staff).json()["status"] == "INCIDENT"
