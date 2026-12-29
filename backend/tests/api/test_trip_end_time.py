"""P1 schedule conflict: a trip needs the booking's expected end time.

The booking's return_time is when the vehicle and driver are free again. No
trip is assigned without it, two trips may touch but not overlap, and an old
unfinished trip without an end keeps its vehicle and driver until one is given.

The races are forced: one request is held just before it commits while the
other one runs, so the result does not depend on luck.
"""

import threading
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.models.booking import Booking
from app.models.trip import Trip
from app.repositories.booking import booking_repo
from app.repositories.trip import trip_repo
from tests.api.test_trip_guard import BOOKINGS, TRIPS, _headers, _trip, env  # noqa: F401 (env is a fixture)

client = TestClient(app)
MINUTE = 1 / 60
SECOND = 1 / 3600


def _booking(env, start, end):
    """A booking as an operator may have left it: ``end`` None means no return time."""
    b = env["booking"](start, end if end is not None else start + 1)
    if end is None:
        b.return_time = None
        env["db"].commit()
    return b


def _old_trip(env, start, end, vehicle, driver, status="PLANNED", actual_end=None):
    """A row written before the rule existed: straight to the table, not through the API."""
    b = _booking(env, start, end)
    t = Trip(id=uuid.uuid4(), booking_id=b.id, vehicle_id=vehicle.id, driver_id=driver.id, status=status,
             actual_end=env["t0"] + timedelta(hours=actual_end) if actual_end is not None else None)
    env["db"].add(t)
    env["db"].commit()
    return b, t


def _post(env, booking, vehicle, driver, who=None, **extra):
    return client.post(TRIPS, json={**_trip(booking, vehicle, driver), **extra}, headers=who or _headers(env["user"]()))


def _iso(env, hours):
    return (env["t0"] + timedelta(hours=hours)).isoformat()


def _trips_of(env, booking):
    env["db"].expire_all()
    return env["db"].query(Trip).filter(Trip.booking_id == booking.id).count()


# ---- the end time is required -------------------------------------------------
@pytest.mark.parametrize("role", ["ADMIN", "STAFF"])
def test_trip_is_refused_while_the_booking_has_no_end(env, role):
    who = _headers(env["user"](role))
    v, d, b = env["vehicle"](), env["driver"](), _booking(env, 0, None)
    r = _post(env, b, v, d, who)
    assert r.status_code == 422 and r.json()["code"] == "TRIP_END_REQUIRED" and "giờ về" in r.json()["message"]
    assert _trips_of(env, b) == 0

    # The operator adds it, nothing is guessed, and the same request works.
    assert client.put(f"{BOOKINGS}/{b.id}", json={"return_time": _iso(env, 5)}, headers=who).status_code == 200
    assert _post(env, b, v, d, who).status_code == 201


def test_reported_case_two_trips_one_minute_apart(env):
    """Phase 2.5 F-01: same vehicle and driver, one minute apart, no return time."""
    v, d = env["vehicle"](), env["driver"]()
    first, second = _booking(env, 0, None), _booking(env, MINUTE, None)
    assert [_post(env, b, v, d).status_code for b in (first, second)] == [422, 422]
    who = _headers(env["user"]())
    for b, end in ((first, 4), (second, 5)):
        assert client.put(f"{BOOKINGS}/{b.id}", json={"return_time": _iso(env, end)}, headers=who).status_code == 200
    assert [_post(env, b, v, d).status_code for b in (first, second)] == [201, 409]


def test_only_managers_create_trips(env):
    v, d, b = env["vehicle"](), env["driver"](), _booking(env, 0, 2)
    for role in ("DRIVER", "CUSTOMER"):
        assert _post(env, b, v, d, _headers(env["user"](role))).status_code == 403


def test_end_must_be_after_the_start(env):
    who = _headers(env["user"]())
    v, d, b = env["vehicle"](), env["driver"](), _booking(env, 0, 4)
    for end in (0, -1):
        r = client.put(f"{BOOKINGS}/{b.id}", json={"return_time": _iso(env, end)}, headers=who)
        assert r.status_code == 422 and r.json()["code"] == "TIME_RANGE_INVALID", r.text
    same = {"customer_id": str(b.customer_id), "pickup_address": "Đón", "destination": "Trả", "passenger_count": 5,
            "requested_seat_capacity": 16, "departure_time": _iso(env, 0), "return_time": _iso(env, 0)}
    assert client.post(BOOKINGS, json=same, headers=who).status_code == 422
    # An old row with a zero-length window cannot get a trip, but stays editable.
    b.return_time = b.departure_time
    env["db"].commit()
    assert _post(env, b, v, d).status_code == 422
    assert client.put(f"{BOOKINGS}/{b.id}", json={"notes": "vẫn sửa được"}, headers=who).status_code == 200


# ---- overlap ------------------------------------------------------------------
@pytest.mark.parametrize("start,end,code", [
    (2, 6, 409), (-2, 1, 409), (1, 3, 409), (-1, 5, 409), (0, 4, 409),  # partial, inside, around, equal
    (4, 6, 201), (-2, 0, 201),                                         # touching is allowed
    (4 - SECOND, 6, 409), (-2, SECOND, 409),                            # one second of overlap is not
])
def test_vehicle_and_driver_windows(env, start, end, code):
    v, d, v2, d2 = env["vehicle"](), env["driver"](), env["vehicle"](), env["driver"]()
    assert _post(env, _booking(env, 0, 4), v, d).status_code == 201
    by_vehicle = _post(env, _booking(env, start, end), v, d2)
    by_driver = _post(env, _booking(env, start, end), v2, d)
    assert (by_vehicle.status_code, by_driver.status_code) == (code, code)
    if code == 409:
        assert v.license_plate in by_vehicle.json()["detail"] and "Tài xế" in by_driver.json()["detail"]


def test_trips_across_midnight(env):
    # t0 is moved to 22:00 Vietnam time: 22:00 - 04:00 next day.
    v, d = env["vehicle"](), env["driver"]()
    shift = (22 - (env["t0"].hour + 7)) % 24
    assert _post(env, _booking(env, shift, shift + 6), v, d).status_code == 201
    assert _post(env, _booking(env, shift + 5, shift + 8), v, d).status_code == 409   # 03:00
    assert _post(env, _booking(env, shift + 6, shift + 8), v, d).status_code == 201   # 04:00


def test_several_trips_of_one_booking_share_its_window(env):
    b = _booking(env, 0, 4)
    v1, d1, v2, d2 = env["vehicle"](), env["driver"](), env["vehicle"](), env["driver"]()
    assert _post(env, b, v1, d1).status_code == 201
    assert _post(env, b, v2, d2).status_code == 201
    assert _post(env, b, v1, env["driver"]()).status_code == 409
    who = _headers(env["user"]())
    # Moving the booking moves both trips, and they are not a conflict with each other.
    assert client.put(f"{BOOKINGS}/{b.id}", json={"return_time": _iso(env, 6)}, headers=who).status_code == 200


@pytest.mark.parametrize("status,code", [
    ("PLANNED", 409), ("STARTED", 409), ("ARRIVED_PICKUP", 409), ("INCIDENT", 409), ("COMPLETED", 409), ("CANCELLED", 201)])
def test_which_statuses_occupy(env, status, code):
    v, d = env["vehicle"](), env["driver"]()
    _old_trip(env, 0, 4, v, d, status)
    assert _post(env, _booking(env, 2, 6), v, d).status_code == code


# ---- old rows without an end ----------------------------------------------------
@pytest.mark.parametrize("status", ["PLANNED", "STARTED", "ARRIVED_PICKUP", "INCIDENT"])
def test_old_unfinished_trip_keeps_its_resources(env, status):
    v, d = env["vehicle"](), env["driver"]()
    old, trip = _old_trip(env, 0, None, v, d, status)
    assert _post(env, _booking(env, -3, 0), v, d).status_code == 201  # over when the old one starts
    for start, end in ((-1, 1), (0, 2), (MINUTE, 3), (500, 503)):
        r = _post(env, _booking(env, start, end), v, d)
        assert r.status_code == 409, (start, end)
        detail = r.json()["detail"]
        assert "chưa có giờ kết thúc" in detail and f"#{str(old.id)[:8]}" in detail and f"#{str(trip.id)[:8]}" in detail
    env["db"].expire_all()
    assert env["db"].get(Booking, old.id).return_time is None  # nothing was filled in

    who = _headers(env["user"]())
    assert client.put(f"{BOOKINGS}/{old.id}", json={"return_time": _iso(env, 2)}, headers=who).status_code == 200
    assert _post(env, _booking(env, 2, 4), v, d).status_code == 201


def test_old_finished_trip_uses_its_real_end_or_nothing(env):
    v, d = env["vehicle"](), env["driver"]()
    _old_trip(env, 0, None, v, d, "COMPLETED", actual_end=3)
    assert _post(env, _booking(env, 2, 5), v, d).status_code == 409
    assert _post(env, _booking(env, 3, 5), v, d).status_code == 201
    v2, d2 = env["vehicle"](), env["driver"]()
    _old_trip(env, 0, None, v2, d2, "COMPLETED")
    assert _post(env, _booking(env, -1, 5), v2, d2).status_code == 201


def test_old_rows_stay_workable(env):
    who = _headers(env["user"]("ADMIN"))
    v, d = env["vehicle"](), env["driver"]()
    b, t = _old_trip(env, 0, None, v, d)
    put = lambda url, body: client.put(url, json=body, headers=who)  # noqa: E731
    status = lambda value, **kw: client.patch(f"{TRIPS}/{t.id}/status", json={"status": value, **kw}, headers=who)  # noqa: E731
    assert put(f"{BOOKINGS}/{b.id}", {"notes": "ghi chú"}).status_code == 200
    assert put(f"{BOOKINGS}/{b.id}", {"departure_time": _iso(env, 1)}).status_code == 422  # a new window needs an end
    assert put(f"{TRIPS}/{t.id}", {"vehicle_id": str(env["vehicle"]().id)}).json()["code"] == "TRIP_END_REQUIRED"
    assert put(f"{TRIPS}/{t.id}", {"distance_km": 5}).status_code == 200
    assert status("INCIDENT").status_code == 200
    assert status("COMPLETED").status_code == 200
    assert status("PLANNED").json()["code"] == "TRIP_END_REQUIRED"  # it would hold the vehicle with no end
    b2, t2 = _old_trip(env, 0, None, env["vehicle"](), env["driver"]())
    r = client.patch(f"{TRIPS}/{t2.id}/status", json={"status": "CANCELLED", "reason": "khách huỷ"}, headers=who)
    assert r.status_code == 200, r.text


def test_end_cannot_be_removed_while_trips_hold_it(env):
    who = _headers(env["user"]())
    b = _booking(env, 0, 4)
    clear = lambda: client.put(f"{BOOKINGS}/{b.id}", json={"return_time": None}, headers=who)  # noqa: E731
    trip = _post(env, b, env["vehicle"](), env["driver"]()).json()
    r = clear()
    assert r.status_code == 409 and r.json()["code"] == "TRIP_END_IN_USE"
    client.patch(f"{TRIPS}/{trip['id']}/status", json={"status": "CANCELLED", "reason": "đổi kế hoạch"}, headers=who)
    assert clear().status_code == 200


def test_message_uses_vietnam_time_and_short_codes(env):
    """The database session may use UTC (Docker) or another zone: the text must not change."""
    assert env["db"].execute(text("show timezone")).scalar()
    v, d = env["vehicle"](), env["driver"]()
    b = _booking(env, 0, 4)
    trip = _post(env, b, v, d).json()
    r = _post(env, _booking(env, 1, 2), v, d)
    vn = lambda h: f"{env['t0'] + timedelta(hours=h + 7):%d/%m/%Y %H:%M}"  # noqa: E731 (t0 is UTC)
    assert r.json()["detail"] == (
        f"Trùng giờ: Xe {v.license_plate} và tài xế đã có chuyến #{trip['id'][:8]} từ {vn(0)} đến {vn(4)} (giờ Việt Nam)")


# ---- concurrency ----------------------------------------------------------------
def _hold(monkeypatch, repo, method):
    """Hold the first call of ``repo.method`` (all checks done, nothing committed)."""
    reached, release, original, first = threading.Event(), threading.Event(), getattr(repo, method), threading.Lock()

    def held(*args, **kwargs):
        if first.acquire(blocking=False):
            reached.set()
            release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(repo, method, held)
    return reached, release


def _race(reached, release, slow, fast):
    """Run ``slow`` until it is held, let ``fast`` run against it, then release."""
    out = {}
    a = threading.Thread(target=lambda: out.update(slow=slow()))
    b = threading.Thread(target=lambda: out.update(fast=fast()))
    a.start()
    assert reached.wait(10)
    b.start()
    b.join(1.0)  # either done, or waiting for the lock of ``slow``
    release.set()
    a.join(20)
    b.join(20)
    return out["slow"].status_code, out["fast"].status_code


def test_moving_a_booking_while_its_trip_is_created(env, monkeypatch):
    who = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    assert _post(env, _booking(env, 10, 14), v, d).status_code == 201
    b = _booking(env, 0, 4)
    body, url, moved = _trip(b, v, d), f"{BOOKINGS}/{b.id}", {"departure_time": _iso(env, 11), "return_time": _iso(env, 13)}
    codes = _race(
        *_hold(monkeypatch, trip_repo, "create"),
        lambda: TestClient(app).post(TRIPS, json=body, headers=who),
        lambda: TestClient(app).put(url, json=moved, headers=who),
    )
    assert codes == (201, 409)


def test_creating_a_trip_while_its_booking_moves(env, monkeypatch):
    who = _headers(env["user"]())
    v, d = env["vehicle"](), env["driver"]()
    assert _post(env, _booking(env, 10, 14), v, d).status_code == 201
    b = _booking(env, 0, 4)
    body, url, moved = _trip(b, v, d), f"{BOOKINGS}/{b.id}", {"departure_time": _iso(env, 11), "return_time": _iso(env, 13)}
    codes = _race(
        *_hold(monkeypatch, booking_repo, "update"),
        lambda: TestClient(app).put(url, json=moved, headers=who),
        lambda: TestClient(app).post(TRIPS, json=body, headers=who),
    )
    assert codes == (200, 409)


def test_two_operators_change_start_and_end(env, monkeypatch):
    who = _headers(env["user"]())
    b = _booking(env, 0, 10)
    url = f"{BOOKINGS}/{b.id}"
    codes = _race(
        *_hold(monkeypatch, booking_repo, "update"),
        lambda: TestClient(app).put(url, json={"departure_time": _iso(env, 8)}, headers=who),
        lambda: TestClient(app).put(url, json={"return_time": _iso(env, 5)}, headers=who),
    )
    env["db"].expire_all()
    row = env["db"].get(Booking, b.id)
    assert codes == (200, 422) and row.return_time > row.departure_time


def test_reassigning_a_trip_twice_at_once(env, monkeypatch):
    """The second change works on the committed row, not on the one it read before waiting."""
    who = _headers(env["user"]())
    v1, v2, v3, d, d2 = env["vehicle"](), env["vehicle"](), env["vehicle"](), env["driver"](), env["driver"]()
    url = f"{TRIPS}/{_post(env, _booking(env, 0, 4), v1, d).json()['id']}"
    assert _post(env, _booking(env, 1, 3), v2, env["driver"]()).status_code == 201
    first, second = {"vehicle_id": str(v3.id)}, {"driver_id": str(d2.id)}
    codes = _race(
        *_hold(monkeypatch, trip_repo, "update"),
        lambda: TestClient(app).put(url, json=first, headers=who),
        lambda: TestClient(app).put(url, json=second, headers=who),
    )
    env["db"].expire_all()
    row = env["db"].get(Trip, uuid.UUID(url.rsplit("/", 1)[1]))
    assert codes == (200, 200) and (row.vehicle_id, row.driver_id) == (v3.id, d2.id)


@pytest.mark.parametrize("shared", ["vehicle", "driver"])
def test_many_creates_at_once_only_one_wins(env, shared):
    who = _headers(env["user"]())
    for _ in range(3):
        v, d = env["vehicle"](), env["driver"]()
        bodies = [_trip(_booking(env, i * MINUTE, 4), v if shared == "vehicle" else env["vehicle"](),
                        d if shared == "driver" else env["driver"]()) for i in range(5)]
        barrier, codes = threading.Barrier(len(bodies)), []

        def send(body):
            local = TestClient(app)
            barrier.wait()
            codes.append(local.post(TRIPS, json=body, headers=who).status_code)

        threads = [threading.Thread(target=send, args=(b,)) for b in bodies]
        [t.start() for t in threads]
        [t.join(30) for t in threads]
        assert sorted(codes) == [201, 409, 409, 409, 409]
