"""Concurrency (Smart Mobility SM-I): parallel requests against the runtime
role. Each thread has its own TestClient, so its own DB connection with its
own transaction-local tenant context. No overselling (BR-22), no duplicate
reviews (BR-24), idempotent bookmarks."""

from __future__ import annotations

import threading
from typing import Callable

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from tests.mobility.conftest import client
from tests.mobility.test_reviews import _completed_ride
from tests.mobility.test_shared_ride import API, Net


def _race(calls: list[Callable[[TestClient], int]]) -> list[int]:
    barrier = threading.Barrier(len(calls))
    codes: list[int] = []
    lock = threading.Lock()

    def run(call):
        local = TestClient(app)
        barrier.wait()
        code = call(local)
        with lock:
            codes.append(code)

    threads = [threading.Thread(target=run, args=(c,)) for c in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert len(codes) == len(calls), "a request did not finish"
    return codes


def _book(net, account, p, d, seats=1):
    body = {"ride_trip_id": net.trip, "pickup_stop_id": net.stops[p], "dropoff_stop_id": net.stops[d], "seats": seats}
    return lambda c: c.post(f"{API}/bookings", headers=account.headers, json=body).status_code


def _segments(world, trip):
    with world.owner.connect() as o:
        rows = o.execute(text("SELECT seat_no, segment_order FROM ride_seat_segments WHERE ride_trip_id = :t"), {"t": trip}).all()
    return rows


def test_parallel_bookings_never_oversell(world):
    net = Net(world, seats=3)
    customers = [world.customer()[0] for _ in range(6)]
    codes = _race([_book(net, c, 0, 2) for c in customers])
    assert sorted(codes) == [201, 201, 201, 409, 409, 409], codes
    rows = _segments(world, net.trip)
    assert len(rows) == len(set(rows)) == 3 * 2  # 3 seats x 2 segments, never the same seat twice
    with world.owner.connect() as o:
        booked = o.execute(text("SELECT coalesce(sum(seats), 0) FROM ride_bookings WHERE ride_trip_id = :t "
                                "AND status = 'BOOKED'"), {"t": net.trip}).scalar()
    assert booked == 3


def test_parallel_bookings_all_fit_when_seats_suffice(world):
    """The trip row lock serialises seat choice: without it two requests pick the
    same lowest free seat and one is refused although seats are left."""
    net = Net(world, seats=4)
    customers = [world.customer()[0] for _ in range(4)]
    assert _race([_book(net, c, 0, 3) for c in customers]) == [201] * 4


def test_overlapping_segments_compete_disjoint_ones_share_a_seat(world):
    net = Net(world, seats=1)
    a, b, c = (world.customer()[0] for _ in range(3))
    assert sorted(_race([_book(net, a, 0, 2), _book(net, b, 1, 3)])) == [201, 409]  # overlap on segment 1
    net2 = Net(world, seats=1)
    assert sorted(_race([_book(net2, a, 0, 1), _book(net2, c, 2, 3)])) == [201, 201]  # disjoint: same seat, both fit
    assert {r[0] for r in _segments(world, net2.trip)} == {1}


def test_parallel_duplicate_reviews_keep_one(world):
    net, customer, booking = _completed_ride(world)
    body = {"source": "ride", "source_id": booking, "subject": "VEHICLE", "rating": 5}
    send = lambda c: c.post("/api/v1/reviews", headers=customer.headers, json=body).status_code  # noqa: E731
    assert sorted(_race([send, send, send])) == [201, 409, 409]
    with world.owner.connect() as o:
        assert o.execute(text("SELECT count(*) FROM reviews WHERE ride_booking_id = :b"), {"b": booking}).scalar() == 1


def test_parallel_bookmarks_are_idempotent(world):
    staff, reviewer = world.user("STAFF"), world.user("STAFF")
    post = client.post("/api/v1/blog/posts", headers=staff.headers, json={"title": "Bài đua", "body": "x"}).json()["id"]
    client.post(f"/api/v1/blog/posts/{post}/submit", headers=staff.headers)
    client.post(f"/api/v1/blog/posts/{post}/approve", headers=reviewer.headers)
    customer, _ = world.customer()
    send = lambda c: c.put(f"/api/v1/blog/bookmarks/{post}", headers=customer.headers).status_code  # noqa: E731
    assert _race([send, send, send]) == [204, 204, 204]
    with world.owner.connect() as o:
        assert o.execute(text("SELECT count(*) FROM blog_bookmarks WHERE post_id = :p"), {"p": post}).scalar() == 1
