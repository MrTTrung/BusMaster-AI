"""Shared Ride core (Smart Mobility Phase B): stops, routes, fares, trips,
segment bookings, seat inventory, cancellation, boarding, public search.

Runs as the RLS runtime role through the real API; setup/cleanup as owner.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.mobility.conftest import client

API = "/api/v1/mobility"
# SM-K-Q1: approving a stop needs its basis
BASIS = {"approval_authority": "Sở Xây dựng (thử)", "approval_reference": "PYM-QĐ-01"}
APPROVE = {"status": "APPROVED", **BASIS}


def _future(hours: int = 48) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).replace(microsecond=0).isoformat()


class Net:
    """A branch with 4 approved stops, a route 0-30-60-90 min, fares, a 3-seat trip."""

    def __init__(self, world, org="a", seats=3, open_trip=True, fares=True, hours=48):
        self.world = world
        self.branch = world.branch(f"net-{org}", org=org)
        self.admin = world.user("ADMIN", org=org)
        self.staff = world.user("STAFF", org=org, branch=self.branch)
        self.stops = []
        for n in range(4):
            r = client.post(f"{API}/stops", headers=self.staff.headers, json={
                "code": f"PYM-{uuid.uuid4().hex[:6]}", "name": f"Điểm {n}", "address": f"Địa chỉ {n}",
                "lat": "10.7", "lng": f"106.{n}"})
            assert r.status_code == 201, r.text
            assert r.json()["status"] == "PENDING_APPROVAL"
            ok = client.patch(f"{API}/stops/{r.json()['id']}/status", headers=self.admin.headers,
                              json=APPROVE)
            assert ok.status_code == 200, ok.text
            self.stops.append(r.json()["id"])
        r = client.post(f"{API}/routes", headers=self.staff.headers, json={
            "code": f"PYM-R{uuid.uuid4().hex[:6]}", "name": "Tuyến thử",
            "stops": [{"stop_id": s, "minutes_from_start": 30 * n} for n, s in enumerate(self.stops)]})
        assert r.status_code == 201, r.text
        self.route = r.json()["id"]
        if fares:
            pairs = [{"from_stop_id": self.stops[i], "to_stop_id": self.stops[j],
                      "amount_per_seat": str(50000 * (j - i))} for i in range(4) for j in range(i + 1, 4)]
            r = client.put(f"{API}/routes/{self.route}/fares", headers=self.admin.headers, json={"fares": pairs})
            assert r.status_code == 200, r.text
        self.vehicle = world.vehicle(seats=max(seats, 4), org=org)
        self.driver_account, self.driver = world.driver(org=org)
        r = client.post(f"{API}/trips", headers=self.staff.headers, json={
            "route_id": self.route, "vehicle_id": str(self.vehicle), "driver_id": str(self.driver),
            "departure_time": _future(hours), "seat_capacity": seats})
        assert r.status_code == 201, r.text
        self.trip = r.json()["id"]
        if open_trip:
            assert client.post(f"{API}/trips/{self.trip}/open", headers=self.staff.headers).status_code == 200

    def book(self, account, p, d, seats=1, **extra):
        return client.post(f"{API}/bookings", headers=account.headers, json={
            "ride_trip_id": self.trip, "pickup_stop_id": self.stops[p], "dropoff_stop_id": self.stops[d],
            "seats": seats, **extra})


# ---- stops ------------------------------------------------------------------------
def test_stop_approval_and_branch_scope(world):
    a1, a2 = world.branch("A1"), world.branch("A2")
    admin, staff1, staff2, lost = (world.user("ADMIN"), world.user("STAFF", branch=a1),
                                   world.user("STAFF", branch=a2), world.user("STAFF"))
    body = {"code": f"pym-{uuid.uuid4().hex[:6]}", "name": "Bến A", "address": "1 Lê Lợi"}
    r = client.post(f"{API}/stops", headers=staff1.headers, json=body)
    assert r.status_code == 201 and r.json()["branch_id"] == str(a1) and r.json()["code"] == body["code"].upper()
    stop = r.json()["id"]
    assert client.post(f"{API}/stops", headers=staff1.headers, json={**body, "branch_id": str(a2)}).status_code == 403
    assert client.post(f"{API}/stops", headers=lost.headers, json=body).status_code == 403
    assert client.post(f"{API}/stops", headers=admin.headers, json=body).status_code == 422  # ADMIN names a branch
    assert client.post(f"{API}/stops", headers=staff1.headers, json=body).status_code == 409  # same code
    assert client.get(f"{API}/stops/{stop}", headers=staff2.headers).status_code == 404
    assert all(s["id"] != stop for s in client.get(f"{API}/stops", headers=staff2.headers).json()["items"])
    assert any(s["id"] == stop for s in client.get(f"{API}/stops", headers=admin.headers).json()["items"])
    assert client.patch(f"{API}/stops/{stop}/status", headers=staff1.headers,
                        json={"status": "APPROVED"}).status_code == 403
    assert client.patch(f"{API}/stops/{stop}", headers=staff1.headers, json={"name": "Bến A mới"}).status_code == 200
    for bad in ({"status": "APPROVED"}, {"status": "APPROVED", "approval_authority": "  ", "approval_reference": "X"},
                {**APPROVE, "approval_document_date": (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()}):
        assert client.patch(f"{API}/stops/{stop}/status", headers=admin.headers, json=bad).status_code == 422  # SM-K-Q1
    assert client.get(f"{API}/stops/{stop}", headers=admin.headers).json()["status"] == "PENDING_APPROVAL"
    r = client.patch(f"{API}/stops/{stop}/status", headers=admin.headers,
                     json={**APPROVE, "approval_document_date": "2026-01-15", "approval_note": " Văn bản gốc lưu tại văn phòng "})
    assert r.status_code == 200 and r.json()["approved_by"] == str(admin.id)
    assert {k: r.json()[k] for k in ("approval_authority", "approval_reference", "approval_document_date", "approval_note")} == {
        **BASIS, "approval_document_date": "2026-01-15", "approval_note": "Văn bản gốc lưu tại văn phòng"}
    with world.owner.begin() as o:
        logged = o.execute(text("SELECT changes FROM audit_logs WHERE action = 'stop.approve' AND target_id = :t"),
                           {"t": stop}).scalar_one()
    assert logged["after"]["approval_reference"] == "PYM-QĐ-01" and logged["after"]["approval_document_date"] == "2026-01-15"
    assert client.patch(f"{API}/stops/{stop}", headers=staff1.headers, json={"name": "X"}).status_code == 409
    assert client.patch(f"{API}/stops/{stop}", headers=admin.headers, json={"name": "Y"}).status_code == 200
    for role in ("DRIVER", "CUSTOMER"):
        assert client.get(f"{API}/stops", headers=world.user(role).headers).status_code == 403
    admin_b = world.user("ADMIN", org="b")
    assert client.get(f"{API}/stops/{stop}", headers=admin_b.headers).status_code == 404
    assert client.post(f"{API}/stops", headers=admin_b.headers, json={**body, "branch_id": str(a1)}).status_code == 404


def test_stop_coordinates_are_validated(world):
    staff = world.user("STAFF", branch=world.branch("A1"))
    base = {"code": f"pym-{uuid.uuid4().hex[:6]}", "name": "N", "address": "A"}
    assert client.post(f"{API}/stops", headers=staff.headers, json={**base, "lat": "91", "lng": "1"}).status_code == 422
    assert client.post(f"{API}/stops", headers=staff.headers, json={**base, "lat": "10"}).status_code == 409
    assert client.post(f"{API}/stops", headers=staff.headers,
                       json={**base, "organization_id": str(uuid.uuid4())}).status_code == 422


# ---- routes and fares ------------------------------------------------------------
def test_route_rules(world):
    net = Net(world, open_trip=False)
    staff, admin = net.staff, net.admin
    pending = client.post(f"{API}/stops", headers=staff.headers, json={
        "code": f"pym-{uuid.uuid4().hex[:6]}", "name": "Chờ duyệt", "address": "x"}).json()["id"]
    other_branch = world.branch("other")
    other_stop = client.post(f"{API}/stops", headers=admin.headers, json={
        "branch_id": str(other_branch), "code": f"pym-{uuid.uuid4().hex[:6]}", "name": "Khác", "address": "x"}).json()["id"]
    client.patch(f"{API}/stops/{other_stop}/status", headers=admin.headers, json=APPROVE)

    def route(stops, minutes=None):
        minutes = minutes or [30 * n for n in range(len(stops))]
        return client.post(f"{API}/routes", headers=staff.headers, json={
            "code": f"PYM-R{uuid.uuid4().hex[:6]}", "name": "R",
            "stops": [{"stop_id": s, "minutes_from_start": m} for s, m in zip(stops, minutes)]})

    assert route([net.stops[0], pending]).status_code == 409
    assert route([net.stops[0], other_stop]).status_code == 422
    assert route([net.stops[0], net.stops[0]]).status_code == 422
    assert route([net.stops[0], net.stops[1]], minutes=[0, 0]).status_code == 422
    assert route([net.stops[0], net.stops[1]], minutes=[5, 30]).status_code == 422
    assert route([net.stops[0]]).status_code == 422
    # stop list is frozen once a trip exists
    assert client.put(f"{API}/routes/{net.route}/stops", headers=staff.headers, json={"stops": [
        {"stop_id": net.stops[0], "minutes_from_start": 0}, {"stop_id": net.stops[3], "minutes_from_start": 60}
    ]}).status_code == 409


def test_fares_are_admin_only_and_follow_the_route(world):
    net = Net(world, open_trip=False, fares=False)
    fare = {"from_stop_id": net.stops[0], "to_stop_id": net.stops[2], "amount_per_seat": "120000"}
    url = f"{API}/routes/{net.route}/fares"
    assert client.put(url, headers=net.staff.headers, json={"fares": [fare]}).status_code == 403
    assert client.put(url, headers=net.admin.headers, json={"fares": [
        {**fare, "from_stop_id": net.stops[2], "to_stop_id": net.stops[0]}]}).status_code == 422
    assert client.put(url, headers=net.admin.headers, json={"fares": [{**fare, "amount_per_seat": "0"}]}).status_code == 422
    r = client.put(url, headers=net.admin.headers, json={"fares": [fare]})
    assert r.status_code == 200 and Decimal(r.json()[0]["amount_per_seat"]) == Decimal("120000")
    assert client.get(url, headers=net.staff.headers).status_code == 200


# ---- trips --------------------------------------------------------------------------
def test_trip_creation_rules_and_conflicts(world):
    net = Net(world, open_trip=False)
    body = {"route_id": net.route, "vehicle_id": str(net.vehicle), "driver_id": str(net.driver),
            "departure_time": _future(48)}
    # same vehicle/driver overlapping the existing trip (48h .. 48h+90min)
    assert client.post(f"{API}/trips", headers=net.staff.headers, json=body).status_code == 409
    later = {**body, "departure_time": _future(60)}
    assert client.post(f"{API}/trips", headers=net.staff.headers,
                       json={**later, "seat_capacity": 99}).status_code == 422
    assert client.post(f"{API}/trips", headers=net.staff.headers,
                       json={**later, "departure_time": _future(-1)}).status_code == 422
    assert client.post(f"{API}/trips", headers=net.staff.headers,
                       json={**later, "vehicle_id": str(world.vehicle(active=False))}).status_code == 409
    _, inactive_driver = world.driver(status="INACTIVE")
    assert client.post(f"{API}/trips", headers=net.staff.headers,
                       json={**later, "driver_id": str(inactive_driver)}).status_code == 409
    naive = {**later, "departure_time": later["departure_time"].replace("+00:00", "")}
    assert client.post(f"{API}/trips", headers=net.staff.headers, json=naive).status_code == 422
    r = client.post(f"{API}/trips", headers=net.staff.headers, json=later)
    assert r.status_code == 201, r.text
    trip = r.json()
    assert trip["seat_capacity"] == 4 and len(trip["stops"]) == 4 and trip["status"] == "SCHEDULED"
    assert "vehicle_plate" in trip
    other = world.user("STAFF", branch=world.branch("A9"))
    assert client.get(f"{API}/trips/{trip['id']}", headers=other.headers).status_code == 404


def test_charter_and_shared_ride_block_each_other(world):
    net = Net(world, open_trip=False)
    from app.db.session import SessionLocal
    from app.services.trip_guard import find_conflicts

    with SessionLocal() as db:
        start = datetime.now(timezone.utc) + timedelta(hours=48, minutes=10)
        found = find_conflicts(db, vehicle_id=net.vehicle, driver_id=None, start=start, end=start + timedelta(hours=1))
        assert found and "đi chung" in found[0]
        assert not find_conflicts(db, vehicle_id=net.vehicle, driver_id=None, start=start + timedelta(days=5),
                                  end=start + timedelta(days=5, hours=1))
    # a Charter trip on the same vehicle blocks a new Shared Ride trip
    _, customer = world.customer()
    dep = datetime.now(timezone.utc) + timedelta(hours=100)
    with world.owner.begin() as o:
        bid = uuid.uuid4()
        o.execute(text("INSERT INTO bookings (id, organization_id, customer_id, pickup_address, destination, "
                       "departure_time, return_time, passenger_count, requested_seat_capacity, status) VALUES "
                       "(:i, :o, :c, 'A', 'B', :d, :r, 2, 4, 'CONFIRMED')"),
                  {"i": bid, "o": world.org_a, "c": customer, "d": dep, "r": dep + timedelta(hours=3)})
        o.execute(text("INSERT INTO trips (id, organization_id, booking_id, vehicle_id, driver_id, status) "
                       "VALUES (:i, :o, :b, :v, :d, 'PLANNED')"),
                  {"i": uuid.uuid4(), "o": world.org_a, "b": bid, "v": net.vehicle, "d": net.driver})
    r = client.post(f"{API}/trips", headers=net.staff.headers, json={
        "route_id": net.route, "vehicle_id": str(net.vehicle), "driver_id": str(world.driver()[1]),
        "departure_time": (dep + timedelta(minutes=30)).isoformat()})
    assert r.status_code == 409 and "Xe" in r.json()["detail"]


# ---- bookings and seat inventory ------------------------------------------------
def test_segment_inventory_never_oversells(world):
    net = Net(world, seats=3)
    c1, cust1 = world.customer()
    c2, _ = world.customer()
    c3, _ = world.customer()
    r = net.book(c1, 0, 2, seats=2)
    assert r.status_code == 201, r.text
    b1 = r.json()
    assert b1["seat_numbers"] == [1, 2] and Decimal(b1["total_amount"]) == Decimal("200000")
    assert b1["customer_id"] == str(cust1) and b1["status"] == "BOOKED"
    # segment 2->3 is free: the same seats are sold again
    r = net.book(c2, 2, 3, seats=3)
    assert r.status_code == 201 and r.json()["seat_numbers"] == [1, 2, 3]
    # 1->2 overlaps booking 1: only seat 3 is left
    assert net.book(c3, 1, 2, seats=2).status_code == 409
    r = net.book(c3, 1, 2, seats=1)
    assert r.status_code == 201 and r.json()["seat_numbers"] == [3]
    assert net.book(c3, 0, 1, seats=1).status_code == 201  # seat 3 on segment 0
    assert net.book(c3, 0, 3, seats=1).status_code == 409  # full somewhere on the ride
    trip = client.get(f"{API}/trips/{net.trip}", headers=net.staff.headers).json()
    assert trip["booked_seats_max"] == 3
    with world.owner.connect() as o:
        rows = o.execute(text("SELECT segment_order, count(*) FROM ride_seat_segments WHERE ride_trip_id = :t "
                              "GROUP BY 1"), {"t": net.trip}).all()
    assert all(n <= 3 for _, n in rows)


def test_database_refuses_a_double_sold_seat(world):
    net = Net(world, seats=3)
    customer, _ = world.customer()
    booking = net.book(customer, 0, 1).json()
    with world.owner.connect() as o:
        o.begin()
        with pytest.raises(IntegrityError):
            o.execute(text("INSERT INTO ride_seat_segments (organization_id, ride_trip_id, seat_no, segment_order, "
                           "booking_id) VALUES (:o, :t, 1, 0, :b)"),
                      {"o": world.org_a, "t": net.trip, "b": booking["id"]})
        o.rollback()


def test_concurrent_bookings_do_not_oversell(world):
    net = Net(world, seats=3)
    customers = [world.customer()[0] for _ in range(8)]
    codes, lock = [], threading.Lock()

    def book(account):
        r = net.book(account, 0, 3)
        with lock:
            codes.append(r.status_code)

    threads = [threading.Thread(target=book, args=(c,)) for c in customers]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [201] * 3 + [409] * 5, codes
    with world.owner.connect() as o:
        seats = o.execute(text("SELECT count(DISTINCT seat_no), max(seat_no) FROM ride_seat_segments "
                               "WHERE ride_trip_id = :t"), {"t": net.trip}).one()
    assert tuple(seats) == (3, 3)


def test_booking_validation(world):
    net = Net(world, open_trip=False)
    customer, _ = world.customer()
    assert net.book(customer, 0, 1).status_code == 409  # not open yet
    client.post(f"{API}/trips/{net.trip}/open", headers=net.staff.headers)
    assert net.book(customer, 2, 1).status_code == 422
    assert client.post(f"{API}/bookings", headers=customer.headers, json={
        "ride_trip_id": net.trip, "pickup_stop_id": str(uuid.uuid4()), "dropoff_stop_id": net.stops[1],
        "seats": 1}).status_code == 422
    assert net.book(customer, 0, 1, seats=0).status_code == 422
    assert net.book(customer, 0, 1, seat_numbers=[1]).status_code == 422  # unknown field
    assert net.book(customer, 0, 1, customer_id=str(uuid.uuid4())).status_code == 403
    assert net.book(world.user("CUSTOMER"), 0, 1).status_code == 409  # no customer profile
    assert net.book(world.driver()[0], 0, 1).status_code == 403
    # deactivating a stop used by the trip is refused
    assert client.patch(f"{API}/stops/{net.stops[1]}/status", headers=net.admin.headers,
                        json={"status": "INACTIVE"}).status_code == 409


def test_missing_fare_is_not_bookable(world):
    net = Net(world, fares=False)
    client.put(f"{API}/routes/{net.route}/fares", headers=net.admin.headers, json={"fares": [
        {"from_stop_id": net.stops[0], "to_stop_id": net.stops[1], "amount_per_seat": "30000"}]})
    customer, _ = world.customer()
    r = net.book(customer, 0, 2)
    assert r.status_code == 409 and r.json()["detail"].startswith("FARE_NOT_CONFIGURED")
    assert net.book(customer, 0, 1).status_code == 201
    client.put(f"{API}/routes/{net.route}/fares", headers=net.admin.headers, json={"fares": [
        {"from_stop_id": net.stops[0], "to_stop_id": net.stops[1], "amount_per_seat": "30000", "is_active": False}]})
    assert net.book(customer, 0, 1).status_code == 409


def test_staff_books_for_a_customer_in_its_branch_only(world):
    net = Net(world)
    _, customer_id = world.customer()
    r = net.book(net.staff, 0, 1, customer_id=str(customer_id))
    assert r.status_code == 201 and r.json()["customer_id"] == str(customer_id)
    assert net.book(net.staff, 0, 1).status_code == 422  # customer_id required
    other = world.user("STAFF", branch=world.branch("A7"))
    assert net.book(other, 0, 1, customer_id=str(customer_id)).status_code == 404
    _, customer_b = world.customer(org="b")
    assert net.book(net.staff, 0, 1, customer_id=str(customer_b)).status_code == 404


def test_staff_list_only_bookings_of_its_branch(world):
    net = Net(world)
    customer, _ = world.customer()
    booking = net.book(customer, 0, 1).json()["id"]
    ids = lambda account: [b["id"] for b in client.get(f"{API}/bookings", headers=account.headers).json()["items"]]  # noqa: E731
    assert booking in ids(net.staff) and booking in ids(net.admin)
    other = world.user("STAFF", branch=world.branch("A8"))
    assert booking not in ids(other)


def test_booking_rechecks_that_stops_are_still_approved(world):
    net = Net(world)
    customer, _ = world.customer()
    r = client.patch(f"{API}/stops/{net.stops[1]}/status", headers=net.admin.headers, json={"status": "INACTIVE"})
    assert r.status_code == 409  # the API refuses while an unfinished trip uses the stop
    with world.owner.begin() as o:  # second line of defence: the booking itself re-checks approval
        o.execute(text("UPDATE stops SET status = 'INACTIVE' WHERE id = :s"), {"s": net.stops[1]})
    assert net.book(customer, 0, 1).status_code == 409  # drop-off no longer approved
    assert net.book(customer, 2, 3).status_code == 201  # other stops still sell


def test_customers_see_only_their_bookings(world):
    net = Net(world)
    c1, _ = world.customer()
    c2, _ = world.customer()
    b1 = net.book(c1, 0, 1).json()["id"]
    assert client.get(f"{API}/bookings/{b1}", headers=c2.headers).status_code == 404
    assert [b["id"] for b in client.get(f"{API}/bookings", headers=c1.headers).json()["items"]] == [b1]
    assert client.get(f"{API}/bookings", headers=c2.headers).json()["items"] == []
    assert client.get(f"{API}/bookings/{b1}", headers=world.user("ADMIN", org="b").headers).status_code == 404


def test_cancellation(world):
    net = Net(world, seats=1)
    c1, _ = world.customer()
    c2, _ = world.customer()
    b1 = net.book(c1, 0, 3).json()["id"]
    assert net.book(c2, 0, 1).status_code == 409
    url = f"{API}/bookings/{b1}/cancel"
    assert client.post(url, headers=c1.headers, json={}).status_code == 403  # self-cancel off by default
    assert client.put(f"{API}/settings", headers=net.staff.headers,
                      json={"ride_customer_cancel_cutoff_minutes": 60}).status_code == 403
    try:
        assert client.put(f"{API}/settings", headers=net.admin.headers,
                          json={"ride_customer_cancel_cutoff_minutes": 60 * 72}).json() == {
            "ride_customer_cancel_cutoff_minutes": 60 * 72}
        assert client.post(url, headers=c1.headers, json={}).status_code == 409  # departs in 48h < 72h
        client.put(f"{API}/settings", headers=net.admin.headers, json={"ride_customer_cancel_cutoff_minutes": 60})
        assert client.post(url, headers=c2.headers, json={}).status_code == 404  # not c2's booking
        r = client.post(url, headers=c1.headers, json={})
        assert r.status_code == 200 and r.json()["status"] == "CANCELLED" and r.json()["seat_numbers"] == []
        assert client.post(url, headers=c1.headers, json={}).status_code == 409
    finally:
        client.put(f"{API}/settings", headers=net.admin.headers, json={"ride_customer_cancel_cutoff_minutes": None})
    b2 = net.book(c2, 0, 1)
    assert b2.status_code == 201  # seat released
    staff_url = f"{API}/bookings/{b2.json()['id']}/cancel"
    assert client.post(staff_url, headers=net.staff.headers, json={}).status_code == 422
    assert client.post(staff_url, headers=net.staff.headers, json={"reason": "Khách gọi huỷ"}).status_code == 200
    with world.owner.connect() as o:
        assert o.execute(text("SELECT count(*) FROM audit_logs WHERE action = 'ride_booking.cancel' "
                              "AND target_id = :t"), {"t": b2.json()["id"]}).scalar() == 1


# ---- driver -------------------------------------------------------------------
def test_driver_runs_the_trip(world):
    net = Net(world)
    c1, _ = world.customer()
    c2, _ = world.customer()
    b1 = net.book(c1, 0, 2).json()["id"]
    b2 = net.book(c2, 1, 3).json()["id"]
    driver = net.driver_account
    other_driver, _ = world.driver()
    assert client.get(f"{API}/driver/trips/{net.trip}", headers=other_driver.headers).status_code == 404
    assert client.post(f"{API}/driver/trips/{net.trip}/start", headers=other_driver.headers).status_code == 404
    detail = client.get(f"{API}/driver/trips/{net.trip}", headers=driver.headers).json()
    assert {m["booking_id"] for m in detail["manifest"]} == {b1, b2}
    assert all(set(m) == {"booking_id", "customer_name", "seats", "seat_numbers", "pickup_order", "dropoff_order",
                          "pickup_name", "dropoff_name", "status"} for m in detail["manifest"])
    assert client.post(f"{API}/driver/bookings/{b1}/board", headers=driver.headers).status_code == 409  # not started
    assert client.post(f"{API}/trips/{net.trip}/cancel", headers=net.staff.headers,
                       json={"reason": "Thử huỷ"}).status_code == 409  # has bookings
    assert client.post(f"{API}/driver/trips/{net.trip}/start", headers=driver.headers).json()["status"] == "IN_PROGRESS"
    assert client.post(f"{API}/driver/bookings/{b1}/board", headers=driver.headers).json()["status"] == "BOARDED"
    assert client.post(f"{API}/driver/bookings/{b1}/board", headers=driver.headers).status_code == 409
    assert client.post(f"{API}/driver/trips/{net.trip}/complete", headers=driver.headers).status_code == 409
    assert client.post(f"{API}/driver/bookings/{b2}/no-show", headers=driver.headers).json()["seat_numbers"] == []
    assert client.post(f"{API}/driver/bookings/{b1}/alight", headers=driver.headers).json()["status"] == "COMPLETED"
    done = client.post(f"{API}/driver/trips/{net.trip}/complete", headers=driver.headers)
    assert done.status_code == 200 and done.json()["status"] == "COMPLETED" and done.json()["actual_end"]
    assert net.book(c1, 0, 1).status_code == 409
    for role in ("STAFF", "CUSTOMER"):
        assert client.get(f"{API}/driver/trips", headers=world.user(role).headers).status_code == 403


def test_trip_cancel_and_update_rules(world):
    net = Net(world, open_trip=False)
    url = f"{API}/trips/{net.trip}"
    assert client.patch(url, headers=net.staff.headers, json={"departure_time": _future(200)}).status_code == 200
    assert client.patch(url, headers=net.staff.headers, json={"seat_capacity": 2}).json()["seat_capacity"] == 2
    client.post(f"{url}/open", headers=net.staff.headers)
    customer, _ = world.customer()
    booking = net.book(customer, 0, 1, seats=2).json()["id"]
    assert client.patch(url, headers=net.staff.headers, json={"departure_time": _future(300)}).status_code == 409
    assert client.patch(url, headers=net.staff.headers, json={"seat_capacity": 1}).status_code == 409
    client.post(f"{API}/bookings/{booking}/cancel", headers=net.staff.headers, json={"reason": "Dời lịch"})
    r = client.post(f"{url}/cancel", headers=net.staff.headers, json={"reason": "Không đủ khách"})
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
    assert client.post(f"{url}/open", headers=net.staff.headers).status_code == 409


# ---- public -----------------------------------------------------------------------
def test_public_search_is_an_allowlist(world):
    net = Net(world)
    customer, _ = world.customer()
    net.book(customer, 0, 2, seats=2)
    r = client.get(f"{API}/public/trips", params={"from_stop_id": net.stops[1], "to_stop_id": net.stops[3]})
    assert r.status_code == 200
    found = [t for t in r.json() if t["ride_trip_id"] == net.trip]
    assert len(found) == 1
    trip = found[0]
    assert trip["available_seats"] == 1 and Decimal(trip["fare_per_seat"]) == Decimal("100000")
    assert set(trip) == {"ride_trip_id", "route_code", "route_name", "status", "vehicle_type", "seat_capacity",
                         "pickup_stop_id", "dropoff_stop_id", "pickup_time", "dropoff_time", "available_seats",
                         "fare_per_seat"}
    assert client.get(f"{API}/public/trips", params={"from_stop_id": net.stops[3],
                                                     "to_stop_id": net.stops[1]}).json() == []
    stops = client.get(f"{API}/public/stops").json()
    assert {s["id"] for s in stops} >= set(net.stops)
    assert all(set(s) == {"id", "code", "name", "address", "lat", "lng"} for s in stops)
    # company B's network is not in the public (default) company
    net_b = Net(world, org="b")
    assert client.get(f"{API}/public/trips", params={"from_stop_id": net_b.stops[0],
                                                     "to_stop_id": net_b.stops[1]}).json() == []
    assert all(s["id"] not in net_b.stops for s in client.get(f"{API}/public/stops").json())


def test_unauthenticated_access_is_limited_to_public(world):
    for path in ("/stops", "/routes", "/trips", "/bookings", "/settings", "/driver/trips"):
        assert client.get(f"{API}{path}").status_code == 401, path


def _charter_booking(world, start, end):
    _, customer = world.customer()
    booking = uuid.uuid4()
    with world.owner.begin() as o:
        o.execute(text("INSERT INTO bookings (id, organization_id, customer_id, pickup_address, destination, departure_time, "
                       "return_time, passenger_count, requested_seat_capacity, status) VALUES "
                       "(:i, :o, :c, 'A', 'B', :d, :r, 2, 4, 'CONFIRMED')"),
                  {"i": booking, "o": world.org_a, "c": customer, "d": start, "r": end})
    return str(booking)


def test_charter_may_touch_but_not_overlap_a_shared_ride_trip(world):
    """P1: a Charter booking without a return time slipped in between; now it gets no trip."""
    net = Net(world, open_trip=False)
    trip = client.get(f"{API}/trips/{net.trip}", headers=net.staff.headers).json()
    dep, arr = (datetime.fromisoformat(trip[k].replace("Z", "+00:00")) for k in ("departure_time", "arrival_time"))
    hour, minute = timedelta(hours=1), timedelta(minutes=1)
    who = world.user("STAFF").headers

    def assign(start, end):
        return client.post("/api/v1/trips", headers=who, json={
            "booking_id": _charter_booking(world, start, end), "vehicle_id": str(net.vehicle),
            "driver_id": str(net.driver), "status": "PLANNED"}).status_code

    assert assign(dep - minute, None) == 422
    assert assign(dep - hour, dep + minute) == 409
    assert assign(arr - minute, arr + hour) == 409
    assert assign(dep - hour, dep) == 201
    assert assign(arr, arr + hour) == 201


def test_charter_and_shared_ride_written_at_once(world):
    """Same vehicle, same time, two different modules: exactly one is written."""
    from fastapi.testclient import TestClient
    from app.main import app

    net = Net(world, open_trip=False)
    who = world.user("STAFF").headers
    for n in range(4):
        dep = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=100 + 10 * n)
        charter = {"booking_id": _charter_booking(world, dep + timedelta(minutes=10), dep + timedelta(hours=3)),
                   "vehicle_id": str(net.vehicle), "driver_id": str(world.driver()[1]), "status": "PLANNED"}
        ride = {"route_id": net.route, "vehicle_id": str(net.vehicle), "driver_id": str(net.driver),
                "departure_time": dep.isoformat()}
        barrier, codes = threading.Barrier(2), []

        def send(url, body, headers):
            local = TestClient(app)
            barrier.wait()
            codes.append(local.post(url, json=body, headers=headers).status_code)

        threads = [threading.Thread(target=send, args=a) for a in (
            ("/api/v1/trips", charter, who), (f"{API}/trips", ride, net.staff.headers))]
        [t.start() for t in threads]
        [t.join(30) for t in threads]
        assert sorted(codes) == [201, 409], codes
