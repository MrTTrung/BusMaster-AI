"""Module 7.1: shared Schedule <-> Trip conflict guard (D-01, D-02, D-03).

Overlap rule under test (unchanged trip_guard rule): two windows overlap when
a.start <= b.end and a.end >= b.start, so touching boundaries conflict; no
buffer is added. CANCELLED (any case) rows do not occupy.

Every row is created with fresh UUIDs and removed in the fixture teardown
(schedules/trips created through the API are found by vehicle/driver id).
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
SCHEDULES = "/api/v1/schedules"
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
    t0 = (datetime.now(timezone.utc) + timedelta(days=500)).replace(minute=0, second=0, microsecond=0)

    def add(kind, obj):
        db.add(obj)
        db.commit()
        db.refresh(obj)
        created[kind].append(obj.id)
        return obj

    def user(role="STAFF"):
        t = _token()
        return add("users", User(id=uuid.uuid4(), full_name=f"Pytest Conflict {role} {t}",
                                 email=f"pytest.conflict.{t.lower()}@example.com",
                                 phone=f"09{uuid.uuid4().int % 100_000_000:08d}",
                                 password_hash=hash_password("Pytest-Passw0rd-123", rounds=4), role=role, is_active=True))

    def vehicle():
        return add("vehicles", Vehicle(id=uuid.uuid4(), license_plate=f"PYSCF{_token()}", vehicle_type="Coach", seat_capacity=45,
                                       brand="Pytest", model=None, manufacture_year=2024, fuel_consumption=Decimal("20"),
                                       status="AVAILABLE", registration_expiry=None, insurance_expiry=None,
                                       current_odometer=Decimal("1"), is_active=True))

    def driver():
        u = user("DRIVER")
        return add("drivers", Driver(id=uuid.uuid4(), user_id=u.id, license_number=f"PYSCF-{_token()}", license_class="E",
                                     license_expiry=(t0 + timedelta(days=365)).date(), status="ACTIVE"))

    def booking(start_h, end_h):
        c = add("customers", Customer(id=uuid.uuid4(), user_id=None, full_name=f"Pytest Conflict Customer {_token()}",
                                      phone=f"09{uuid.uuid4().int % 100_000_000:08d}", email=None, loyalty_class=None, notes=None))
        return add("bookings", Booking(id=uuid.uuid4(), customer_id=c.id, pickup_address="A", destination="B",
                                       departure_time=t0 + timedelta(hours=start_h), return_time=t0 + timedelta(hours=end_h),
                                       passenger_count=10, requested_seat_capacity=29, status="PENDING"))

    def raw_schedule(v, d, start, end, status="DRAFT", trip_id=None):
        """Direct insert, bypassing the API guard (to build pre-existing overlaps)."""
        return add("schedules", Schedule(id=uuid.uuid4(), vehicle_id=v.id, driver_id=d.id, trip_id=trip_id,
                                         start_time=start, end_time=end, status=status, include_deadhead=False))

    yield {"db": db, "t0": t0, "user": user, "vehicle": vehicle, "driver": driver, "booking": booking,
           "raw_schedule": raw_schedule}

    db.rollback()
    v_ids, d_ids = created["vehicles"], created["drivers"]
    sched_filters = [Schedule.id.in_(created["schedules"])] if created["schedules"] else []
    trip_filters = []
    if v_ids:
        sched_filters.append(Schedule.vehicle_id.in_(v_ids))
        trip_filters.append(Trip.vehicle_id.in_(v_ids))
    if d_ids:
        sched_filters.append(Schedule.driver_id.in_(d_ids))
        trip_filters.append(Trip.driver_id.in_(d_ids))
    if created["bookings"]:
        sched_filters.append(Schedule.booking_id.in_(created["bookings"]))
        trip_filters.append(Trip.booking_id.in_(created["bookings"]))
    if sched_filters:
        db.query(Schedule).filter(or_(*sched_filters)).delete(synchronize_session=False)
    if trip_filters:
        db.query(Trip).filter(or_(*trip_filters)).delete(synchronize_session=False)
    for model, key in ((Booking, "bookings"), (Customer, "customers"), (Driver, "drivers"),
                       (Vehicle, "vehicles"), (User, "users")):
        if created[key]:
            db.query(model).filter(model.id.in_(created[key])).delete(synchronize_session=False)
    db.commit()
    db.close()


def _at(env, hours: float) -> datetime:
    return env["t0"] + timedelta(hours=hours)


def _sched(env, v, d, start_h, end_h, status="DRAFT", **extra) -> dict:
    body = {"vehicle_id": str(v.id), "driver_id": str(d.id), "start_time": _at(env, start_h).isoformat(),
            "end_time": _at(env, end_h).isoformat(), "status": status}
    body.update({k: (str(val) if val is not None else None) for k, val in extra.items()})
    return body


def _trip(booking, v, d) -> dict:
    return {"booking_id": str(booking.id), "vehicle_id": str(v.id), "driver_id": str(d.id), "status": "PLANNED"}


def _count_schedules(env, v) -> int:
    db = env["db"]
    db.expire_all()
    return db.query(Schedule).filter(Schedule.vehicle_id == v.id).count()


def _get(env, schedule_id) -> Schedule:
    db = env["db"]
    db.expire_all()
    return db.get(Schedule, uuid.UUID(str(schedule_id)))


# 1
def test_create_schedule_overlapping_active_schedule_is_409(env):
    h = _headers(env["user"]())
    v, d, v2, d2 = env["vehicle"](), env["driver"](), env["vehicle"](), env["driver"]()
    first = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4), headers=h)
    assert first.status_code == 201

    same_vehicle = client.post(SCHEDULES, json=_sched(env, v, d2, 2, 6), headers=h)
    assert same_vehicle.status_code == 409
    # Existing trip_guard format: schedule conflicts name the schedule id (no plate).
    detail = same_vehicle.json()["detail"]
    assert detail.startswith("Trùng giờ: Xe") and first.json()["id"] in detail
    same_driver = client.post(SCHEDULES, json=_sched(env, v2, d, 1, 2), headers=h)
    assert same_driver.status_code == 409 and "Tài xế" in same_driver.json()["detail"]

    assert _count_schedules(env, v) == 1  # nothing written
    assert _count_schedules(env, v2) == 0


# 2 + 11
def test_create_schedule_overlapping_trip_is_409(env):
    h = _headers(env["user"]())
    v, d, d2 = env["vehicle"](), env["driver"](), env["driver"]()
    assert client.post(TRIPS, json=_trip(env["booking"](0, 4), v, d), headers=h).status_code == 201

    r = client.post(SCHEDULES, json=_sched(env, v, d2, 3, 5), headers=h)
    assert r.status_code == 409 and "chuyến" in r.json()["detail"]
    assert _count_schedules(env, v) == 0


# 3
def test_update_schedule_into_other_schedule_is_409(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    a = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4), headers=h).json()
    b = client.post(SCHEDULES, json=_sched(env, v, d, 10, 12), headers=h).json()

    r = client.put(f"{SCHEDULES}/{b['id']}", json={"start_time": _at(env, 3).isoformat()}, headers=h)
    assert r.status_code == 409 and a["id"] in r.json()["detail"]
    stored = _get(env, b["id"])
    assert stored.start_time == _at(env, 10) and stored.end_time == _at(env, 12)  # unchanged

    # Moving the other schedule onto another vehicle/driver that is busy is also rejected.
    v2, d2 = env["vehicle"](), env["driver"]()
    c = client.post(SCHEDULES, json=_sched(env, v2, d2, 0, 4), headers=h).json()
    r2 = client.put(f"{SCHEDULES}/{c['id']}", json={"vehicle_id": str(v.id)}, headers=h)
    assert r2.status_code == 409
    assert _get(env, c["id"]).vehicle_id == v2.id


# 4
def test_update_schedule_into_trip_window_is_409(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    trip = client.post(TRIPS, json=_trip(env["booking"](0, 4), v, d), headers=h).json()
    s = client.post(SCHEDULES, json=_sched(env, v, d, 10, 12), headers=h).json()

    r = client.put(f"{SCHEDULES}/{s['id']}", json={"start_time": _at(env, 2).isoformat(), "end_time": _at(env, 5).isoformat()},
                   headers=h)
    assert r.status_code == 409 and trip["id"] in r.json()["detail"]
    assert _get(env, s["id"]).start_time == _at(env, 10)


# 5
def test_cancelled_schedule_does_not_block_trip_and_is_not_checked(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    active = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4), headers=h).json()
    # A schedule created as CANCELLED occupies nothing, so it is accepted even when overlapping.
    cancelled = client.post(SCHEDULES, json=_sched(env, v, d, 1, 3, status="Cancelled"), headers=h)
    assert cancelled.status_code == 201

    assert client.post(TRIPS, json=_trip(env["booking"](1, 2), v, d), headers=h).status_code == 409
    # Cancelling the active schedule is always allowed and frees the window.
    p = client.patch(f"{SCHEDULES}/{active['id']}/status", json={"status": "CANCELLED"}, headers=h)
    assert p.status_code == 200 and p.json()["status"] == "CANCELLED"
    assert client.post(TRIPS, json=_trip(env["booking"](1, 2), v, d), headers=h).status_code == 201


def test_cancel_is_allowed_even_when_rows_overlap(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    # Pre-existing overlap written before the guard existed (direct insert).
    a = env["raw_schedule"](v, d, _at(env, 0), _at(env, 4))
    env["raw_schedule"](v, d, _at(env, 1), _at(env, 3))
    r = client.patch(f"{SCHEDULES}/{a.id}/status", json={"status": "CANCELLED"}, headers=h)
    assert r.status_code == 200
    assert _get(env, a.id).status == "CANCELLED"


# 6
def test_reactivating_cancelled_schedule_with_overlap_is_409(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    s = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4, status="CANCELLED"), headers=h).json()
    assert client.post(TRIPS, json=_trip(env["booking"](2, 6), v, d), headers=h).status_code == 201

    r = client.patch(f"{SCHEDULES}/{s['id']}/status", json={"status": "DRAFT"}, headers=h)
    assert r.status_code == 409 and "Trùng giờ" in r.json()["detail"]
    assert _get(env, s["id"]).status == "CANCELLED"  # not updated


# 7
def test_reactivating_cancelled_schedule_without_overlap_succeeds(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    s = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4, status="CANCELLED"), headers=h).json()
    assert client.post(SCHEDULES, json=_sched(env, v, d, 5, 6), headers=h).status_code == 201

    r = client.patch(f"{SCHEDULES}/{s['id']}/status", json={"status": "DRAFT"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "DRAFT"
    assert _get(env, s["id"]).status == "DRAFT"


# 8
def test_schedule_linked_to_trip_does_not_conflict_with_that_trip(env):
    h = _headers(env["user"]())
    v, d, d2 = env["vehicle"](), env["driver"](), env["driver"]()
    b = env["booking"](0, 4)
    trip = client.post(TRIPS, json=_trip(b, v, d), headers=h).json()

    # Schedule -> own trip: creating and moving it inside the trip window is allowed.
    s = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4, trip_id=trip["id"], booking_id=b.id), headers=h)
    assert s.status_code == 201, s.text
    moved = client.put(f"{SCHEDULES}/{s.json()['id']}", json={"end_time": _at(env, 5).isoformat()}, headers=h)
    assert moved.status_code == 200, moved.text

    # Trip -> own schedule: re-assigning the driver or moving the booking window is allowed.
    r = client.put(f"{TRIPS}/{trip['id']}", json={"driver_id": str(d2.id)}, headers=h)
    assert r.status_code == 200, r.text
    rb = client.put(f"{BOOKINGS}/{b.id}", json={"return_time": _at(env, 4.5).isoformat()}, headers=h)
    assert rb.status_code == 200, rb.text
    db = env["db"]
    db.expire_all()
    assert db.get(Trip, uuid.UUID(trip["id"])).driver_id == d2.id

    # Unlinking the schedule makes the trip a real conflict again.
    unlink = client.put(f"{SCHEDULES}/{s.json()['id']}", json={"trip_id": None, "driver_id": str(d2.id)}, headers=h)
    assert unlink.status_code == 409
    assert str(_get(env, s.json()["id"]).trip_id) == trip["id"]


# 9 + 11
def test_schedule_of_another_trip_still_conflicts(env):
    h = _headers(env["user"]())
    v, d, v2, d2 = env["vehicle"](), env["driver"](), env["vehicle"](), env["driver"]()
    trip_x = client.post(TRIPS, json=_trip(env["booking"](0, 4), v, d), headers=h).json()
    trip_y = client.post(TRIPS, json=_trip(env["booking"](10, 12), v2, d2), headers=h).json()

    # A schedule linked to trip Y is still checked against trip X.
    r = client.post(SCHEDULES, json=_sched(env, v, d2, 1, 2, trip_id=trip_y["id"]), headers=h)
    assert r.status_code == 409 and trip_x["id"] in r.json()["detail"]

    # A schedule of trip Y blocks moving trip X onto its vehicle/window.
    sy = client.post(SCHEDULES, json=_sched(env, v2, d2, 2, 3, trip_id=trip_y["id"]), headers=h)
    assert sy.status_code == 201, sy.text
    r2 = client.put(f"{TRIPS}/{trip_x['id']}", json={"vehicle_id": str(v2.id)}, headers=h)
    assert r2.status_code == 409 and sy.json()["id"] in r2.json()["detail"]
    db = env["db"]
    db.expire_all()
    assert db.get(Trip, uuid.UUID(trip_x["id"])).vehicle_id == v.id


def test_other_schedules_of_same_trip_are_still_checked(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    trip = client.post(TRIPS, json=_trip(env["booking"](0, 4), v, d), headers=h).json()
    s1 = client.post(SCHEDULES, json=_sched(env, v, d, 0, 2, trip_id=trip["id"]), headers=h)
    assert s1.status_code == 201
    s2 = client.post(SCHEDULES, json=_sched(env, v, d, 1, 3, trip_id=trip["id"]), headers=h)
    assert s2.status_code == 409 and s1.json()["id"] in s2.json()["detail"]
    s3 = client.post(SCHEDULES, json=_sched(env, v, d, 2.5, 3.5, trip_id=trip["id"]), headers=h)
    assert s3.status_code == 201
    r = client.put(f"{SCHEDULES}/{s3.json()['id']}", json={"start_time": _at(env, 1.5).isoformat()}, headers=h)
    assert r.status_code == 409
    assert _count_schedules(env, v) == 2


# 10
def test_updated_schedule_does_not_conflict_with_itself(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    s = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4), headers=h).json()
    r = client.put(f"{SCHEDULES}/{s['id']}", json={"start_time": _at(env, 1).isoformat(), "end_time": _at(env, 5).isoformat()},
                   headers=h)
    assert r.status_code == 200, r.text
    stored = _get(env, s["id"])
    assert stored.start_time == _at(env, 1) and stored.end_time == _at(env, 5)
    # Re-sending the same resources is not a conflict either.
    assert client.put(f"{SCHEDULES}/{s['id']}", json={"vehicle_id": str(v.id), "driver_id": str(d.id)},
                      headers=h).status_code == 200
    # Fields outside the guard are not re-checked.
    assert client.put(f"{SCHEDULES}/{s['id']}", json={"include_deadhead": True}, headers=h).status_code == 200


# 12 + 13 + 14
def test_boundary_and_no_buffer(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    assert client.post(SCHEDULES, json=_sched(env, v, d, 0, 4), headers=h).status_code == 201

    # Current trip_guard rule is inclusive (start <= end): touching the boundary conflicts.
    touching = client.post(SCHEDULES, json=_sched(env, v, d, 4, 6), headers=h)
    assert touching.status_code == 409
    touching_before = client.post(SCHEDULES, json=_sched(env, v, d, -2, 0), headers=h)
    assert touching_before.status_code == 409

    # No buffer: one second after the end (or before the start) is free.
    one_second = 1 / 3600
    after = client.post(SCHEDULES, json=_sched(env, v, d, 4 + one_second, 6), headers=h)
    assert after.status_code == 201, after.text
    before = client.post(SCHEDULES, json=_sched(env, v, d, -2, -one_second), headers=h)
    assert before.status_code == 201, before.text

    # Same rule for a trip next to a schedule.
    b_touch, b_free = env["booking"](6, 8), env["booking"](6 + one_second, 8)
    assert client.post(TRIPS, json=_trip(b_touch, v, d), headers=h).status_code == 409
    assert client.post(TRIPS, json=_trip(b_free, v, d), headers=h).status_code == 201
    assert _count_schedules(env, v) == 3


# 15
def test_concurrent_schedule_creates_only_one_wins(env):
    h = _headers(env["user"]())
    v, d1, d2 = env["vehicle"](), env["driver"](), env["driver"]()
    payloads = [_sched(env, v, d1, 0, 4), _sched(env, v, d2, 1, 5)]
    codes = _race([(SCHEDULES, p) for p in payloads], h)
    assert sorted(codes) == [201, 409]
    assert _count_schedules(env, v) == 1


def test_concurrent_schedule_and_trip_create_only_one_wins(env):
    h = _headers(env["user"]())
    v, d1, d2 = env["vehicle"](), env["driver"](), env["driver"]()
    codes = _race([(SCHEDULES, _sched(env, v, d1, 0, 4)), (TRIPS, _trip(env["booking"](1, 5), v, d2))], h)
    assert sorted(codes) == [201, 409]
    db = env["db"]
    db.expire_all()
    assert _count_schedules(env, v) + db.query(Trip).filter(Trip.vehicle_id == v.id).count() == 1


def test_concurrent_reactivations_only_one_wins(env):
    h = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    a = client.post(SCHEDULES, json=_sched(env, v, d, 0, 4, status="CANCELLED"), headers=h).json()
    b = client.post(SCHEDULES, json=_sched(env, v, d, 1, 5, status="CANCELLED"), headers=h).json()
    results: list[int] = []
    barrier = threading.Barrier(2)

    def send(schedule_id):
        local = TestClient(app)
        barrier.wait()
        results.append(local.patch(f"{SCHEDULES}/{schedule_id}/status", json={"status": "DRAFT"}, headers=h).status_code)

    threads = [threading.Thread(target=send, args=(sid,)) for sid in (a["id"], b["id"])]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert sorted(results) == [200, 409]
    statuses = sorted([_get(env, a["id"]).status, _get(env, b["id"]).status])
    assert statuses == ["CANCELLED", "DRAFT"]


def _race(requests: list[tuple[str, dict]], headers: dict) -> list[int]:
    barrier = threading.Barrier(len(requests))
    codes: list[int] = []

    def send(path, payload):
        local = TestClient(app)
        barrier.wait()
        codes.append(local.post(path, json=payload, headers=headers).status_code)

    threads = [threading.Thread(target=send, args=req) for req in requests]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    return codes
