"""Live Trip (Smart Mobility Phase C): driver positions, stop progress, live
view with freshness and schedule-based ETA. Runs as the RLS runtime role."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from tests.mobility.conftest import client
from tests.mobility.test_shared_ride import API, Net


def _iso(delta_seconds: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=delta_seconds)).isoformat()


def _running(world, **kw):
    net = Net(world, **kw)
    customer, _ = world.customer()
    booking = net.book(customer, 1, 3).json()["id"]
    r = client.post(f"{API}/driver/trips/{net.trip}/start", headers=net.driver_account.headers)
    assert r.status_code == 200, r.text
    return net, customer, booking


def _send(net, account=None, **body):
    payload = {"lat": "10.762622", "lng": "106.660172", "recorded_at": _iso(), **body}
    return client.post(f"{API}/driver/trips/{net.trip}/locations", headers=(account or net.driver_account).headers,
                       json=payload)


def test_only_the_assigned_driver_reports_while_running(world):
    net = Net(world)
    assert _send(net).status_code == 409  # not started
    client.post(f"{API}/driver/trips/{net.trip}/start", headers=net.driver_account.headers)
    r = _send(net, accuracy_m="12.5")
    assert r.status_code == 201 and r.json()["received_at"]
    other, _ = world.driver()
    assert _send(net, account=other).status_code == 404
    assert _send(net, account=net.staff).status_code == 403
    assert _send(net, lat="91").status_code == 422
    assert _send(net, lng="-181").status_code == 422
    assert _send(net, accuracy_m="-1").status_code == 422
    assert _send(net, recorded_at=_iso(600)).status_code == 422  # future
    assert _send(net, recorded_at=_iso(-3600)).status_code == 422  # before start
    assert _send(net, recorded_at=_iso().replace("+00:00", "")).status_code == 422  # no zone
    assert _send(net, speed=50).status_code == 422  # unknown field
    with world.owner.connect() as o:
        assert o.execute(text("SELECT count(*) FROM ride_trip_locations WHERE ride_trip_id = :t"),
                         {"t": net.trip}).scalar() == 1


def test_locations_are_append_only_for_the_runtime_role(world):
    net, _, _ = _running(world)
    _send(net)
    from app.db.session import SessionLocal
    from app.core.tenancy import set_organization

    with SessionLocal() as db:
        set_organization(db, world.org_a)
        for sql in ("UPDATE ride_trip_locations SET lat = 0", "DELETE FROM ride_trip_locations"):
            try:
                db.execute(text(sql))
                raise AssertionError(f"runtime role could run: {sql}")
            except Exception as exc:  # noqa: BLE001 - permission denied expected
                assert "permission denied" in str(exc).lower()
                db.rollback()


def test_stop_progress_is_recorded_in_order(world):
    net, _, _ = _running(world)
    url = f"{API}/driver/trips/{net.trip}/stops"
    h = net.driver_account.headers
    assert client.post(f"{url}/0/depart", headers=h).status_code == 409  # not arrived
    assert client.post(f"{url}/1/arrive", headers=h).status_code == 409  # stop 0 not left
    assert client.post(f"{url}/9/arrive", headers=h).status_code == 422
    assert client.post(f"{url}/0/arrive", headers=h).status_code == 200
    assert client.post(f"{url}/0/arrive", headers=h).status_code == 409
    r = client.post(f"{url}/0/depart", headers=h)
    assert r.status_code == 200 and r.json()["stops"][0]["departed_at"]
    assert client.post(f"{url}/0/leave", headers=h).status_code == 422
    other, _ = world.driver()
    assert client.post(f"{url}/1/arrive", headers=other.headers).status_code == 404
    # a stop already left can no longer be booked from
    customer, _ = world.customer()
    assert net.book(customer, 0, 2).status_code == 409
    with world.owner.connect() as o:
        assert o.execute(text("SELECT count(*) FROM audit_logs WHERE action LIKE 'ride_trip.stop_%' "
                              "AND target_id = :t"), {"t": net.trip}).scalar() == 2


def test_customer_live_view_freshness_and_eta(world):
    net, customer, booking = _running(world)
    url = f"{API}/bookings/{booking}/live"
    r = client.get(url, headers=customer.headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["freshness"] == "NO_SIGNAL" and body["location"] is None
    assert body["estimate_basis"] == "schedule" and body["pickup_order"] == 1 and body["dropoff_order"] == 3
    assert [s["eta"] == s["planned_time"] for s in body["stops"]] == [True] * 4

    _send(net, recorded_at=_iso(-1))
    body = client.get(url, headers=customer.headers).json()
    assert body["freshness"] == "LIVE" and body["location"]["recorded_at"] and body["location_age_seconds"] <= 60
    # an old position is shown as STALE, with its time
    with world.owner.begin() as o:
        o.execute(text("UPDATE ride_trip_locations SET recorded_at = now() - interval '10 minutes' "
                       "WHERE ride_trip_id = :t"), {"t": net.trip})
    body = client.get(url, headers=customer.headers).json()
    assert body["freshness"] == "STALE" and body["location_age_seconds"] >= 590

    # the trip left stop 0 thirty minutes later than planned: later ETAs shift
    with world.owner.begin() as o:
        o.execute(text("UPDATE ride_trip_stops SET arrived_at = planned_time + interval '25 minutes', "
                       "departed_at = planned_time + interval '30 minutes' WHERE ride_trip_id = :t AND stop_order = 0"),
                  {"t": net.trip})
    body = client.get(url, headers=customer.headers).json()
    assert body["estimate_basis"] == "schedule_with_observed_delay" and body["delay_minutes"] == 30
    first, second = body["stops"][0], body["stops"][1]
    assert first["eta"] is None
    assert datetime.fromisoformat(second["eta"]) - datetime.fromisoformat(second["planned_time"]) == timedelta(minutes=30)


def test_live_view_is_private(world):
    net, customer, booking = _running(world)
    _send(net)
    other, _ = world.customer()
    assert client.get(f"{API}/bookings/{booking}/live", headers=other.headers).status_code == 404
    assert client.get(f"{API}/bookings/{booking}/live", headers=world.user("ADMIN", org="b").headers).status_code == 404
    assert client.get(f"{API}/bookings/{booking}/live").status_code == 401
    staff_other = world.user("STAFF", branch=world.branch("L2"))
    assert client.get(f"{API}/trips/{net.trip}/live", headers=staff_other.headers).status_code == 404
    r = client.get(f"{API}/trips/{net.trip}/live", headers=net.staff.headers)
    assert r.status_code == 200 and r.json()["freshness"] == "LIVE"
    assert "reported_by" not in r.text
    # a cancelled booking no longer sees the bus
    client.post(f"{API}/bookings/{booking}/cancel", headers=net.staff.headers, json={"reason": "Khách đổi ý"})
    assert client.get(f"{API}/bookings/{booking}/live", headers=customer.headers).status_code == 409


def test_no_live_view_outside_the_running_trip(world):
    net = Net(world)
    customer, _ = world.customer()
    booking = net.book(customer, 0, 1).json()["id"]
    assert client.get(f"{API}/bookings/{booking}/live", headers=customer.headers).status_code == 409
    assert client.get(f"{API}/trips/{net.trip}/live", headers=net.staff.headers).status_code == 409
