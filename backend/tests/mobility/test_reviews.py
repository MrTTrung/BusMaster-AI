"""Reviews from completed trips (Smart Mobility SM-E2, decision SM-05). Runtime role."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from tests.mobility.conftest import client
from tests.mobility.test_shared_ride import API as RIDE, Net

API = "/api/v1/reviews"


def _completed_ride(world):
    net = Net(world)
    customer, _ = world.customer()
    booking = net.book(customer, 0, 1).json()["id"]
    h = net.driver_account.headers
    client.post(f"{RIDE}/driver/trips/{net.trip}/start", headers=h)
    client.post(f"{RIDE}/driver/bookings/{booking}/board", headers=h)
    assert client.post(f"{RIDE}/driver/bookings/{booking}/alight", headers=h).json()["status"] == "COMPLETED"
    return net, customer, booking


def _review(account, source_id, subject="VEHICLE", source="ride", **extra):
    return client.post(API, headers=account.headers, json={"source": source, "source_id": str(source_id),
                                                           "subject": subject, "rating": 5, **extra})


def test_one_review_per_subject_after_a_completed_ride(world):
    net, customer, booking = _completed_ride(world)
    eligible = client.get(f"{API}/eligible", headers=customer.headers).json()
    assert [(e["source_id"], e["vehicle_reviewed"], e["driver_reviewed"]) for e in eligible] == [(booking, False, False)]
    r = _review(customer, booking, comment="Xe sạch, đúng giờ")
    assert r.status_code == 201, r.text
    assert r.json()["subject_label"].startswith("PYM")
    assert _review(customer, booking).status_code == 409  # no duplicate
    assert _review(customer, booking, subject="DRIVER", rating=4).status_code == 201
    assert _review(customer, booking, subject="DRIVER").status_code == 409
    eligible = client.get(f"{API}/eligible", headers=customer.headers).json()
    assert eligible[0]["vehicle_reviewed"] and eligible[0]["driver_reviewed"]
    with world.owner.connect() as o:
        row = o.execute(text("SELECT vehicle_id, driver_id FROM reviews WHERE ride_booking_id = :b ORDER BY subject_type"),
                        {"b": booking}).all()
    assert {str(v or d) for v, d in row} == {str(net.vehicle), str(net.driver)}  # taken from the trip


def test_no_review_without_a_completed_own_trip(world):
    net = Net(world)
    customer, _ = world.customer()
    booking = net.book(customer, 0, 1).json()["id"]
    assert _review(customer, booking).status_code == 409  # not completed
    stranger, _ = world.customer()
    _, _, done = _completed_ride(world)
    assert _review(stranger, done).status_code == 404  # someone else's trip
    assert _review(stranger, uuid.uuid4(), source="charter").status_code == 404
    assert _review(customer, done, vehicle_id=str(net.vehicle)).status_code == 422  # subject is never chosen by id
    assert _review(customer, done, rating=6).status_code == 422
    assert _review(world.user("STAFF"), done).status_code == 403
    assert client.post(API, json={}).status_code == 401
    owner_b = client.get(f"{API}/eligible", headers=world.user("CUSTOMER", org="b").headers)
    assert owner_b.status_code == 409  # no customer profile in company B


def test_comment_refuses_contact_data(world):
    _, customer, booking = _completed_ride(world)
    assert _review(customer, booking, comment="Gọi tôi 0901234567").status_code == 422


def test_completed_charter_trip_can_be_reviewed(world):
    account, customer_id = world.customer()
    _, driver_id = world.driver()
    vehicle = world.vehicle()
    trip_id, booking_id = uuid.uuid4(), uuid.uuid4()
    dep = datetime.now(timezone.utc) - timedelta(days=2)
    with world.owner.begin() as o:
        o.execute(text("INSERT INTO bookings (id, organization_id, customer_id, pickup_address, destination, departure_time, "
                       "return_time, passenger_count, requested_seat_capacity, status) VALUES (:i, :o, :c, 'A', 'Đà Lạt', :d, :r, 2, 4, 'COMPLETED')"),
                  {"i": booking_id, "o": world.org_a, "c": customer_id, "d": dep, "r": dep + timedelta(hours=5)})
        o.execute(text("INSERT INTO trips (id, organization_id, booking_id, vehicle_id, driver_id, status, actual_end) "
                       "VALUES (:i, :o, :b, :v, :d, 'COMPLETED', :e)"),
                  {"i": trip_id, "o": world.org_a, "b": booking_id, "v": vehicle, "d": driver_id, "e": dep + timedelta(hours=5)})
    titles = [e["title"] for e in client.get(f"{API}/eligible", headers=account.headers).json()]
    assert "Thuê xe đi Đà Lạt" in titles
    assert _review(account, trip_id, source="charter", subject="DRIVER").status_code == 201
    assert _review(account, trip_id, source="charter", subject="DRIVER").status_code == 409


def test_moderation_hides_without_deleting(world):
    _, customer, booking = _completed_ride(world)
    review = _review(customer, booking, comment="Bình thường").json()
    admin, staff = world.user("ADMIN"), world.user("STAFF")
    assert client.post(f"{API}/{review['id']}/hide", headers=staff.headers, json={"reason": "Ngôn từ"}).status_code == 403
    hidden = client.post(f"{API}/{review['id']}/hide", headers=admin.headers, json={"reason": "Ngôn từ không phù hợp"}).json()
    assert hidden["status"] == "HIDDEN"
    assert client.post(f"{API}/{review['id']}/hide", headers=admin.headers, json={"reason": "Lần nữa đi"}).status_code == 409
    assert [r["status"] for r in client.get(f"{API}/mine", headers=customer.headers).json()] == ["HIDDEN"]
    assert review["id"] in [r["id"] for r in client.get(API, headers=staff.headers, params={"status": "HIDDEN"}).json()]
    assert client.post(f"{API}/{review['id']}/unhide", headers=admin.headers).json()["status"] == "VISIBLE"
    other_company = client.get(API, headers=world.user("ADMIN", org="b").headers).json()
    assert review["id"] not in [r["id"] for r in other_company]
