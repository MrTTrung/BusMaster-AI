"""Guest booking (D-03, D-04, D-05): a Shared Ride seat without an account.

Through the real API as the RLS runtime role; facts are read back as the owner.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.services.mobility import guest
from tests.mobility.conftest import client
from tests.mobility.test_concurrency import _race
from tests.mobility.test_shared_ride import API, Net

URL, LOOKUP = f"{API}/public/bookings", f"{API}/public/bookings/lookup"


@pytest.fixture(autouse=True)
def _limits():
    for limiter in (guest.ip_limiter, guest.phone_limiter, guest.lookup_limiter):
        limiter.clear()
    yield
    for limiter in (guest.ip_limiter, guest.phone_limiter, guest.lookup_limiter):
        limiter.clear()


def _phone() -> str:
    return f"09{uuid.uuid4().int % 10**8:08d}"


def _body(net, p=0, d=2, seats=1, **over) -> dict:
    return {"ride_trip_id": net.trip, "pickup_stop_id": net.stops[p], "dropoff_stop_id": net.stops[d],
            "seats": seats, "full_name": "Khách Vãng Lai", "phone": _phone(),
            "idempotency_key": str(uuid.uuid4()), **over}


def _rows(world, net) -> list:
    with world.owner.connect() as o:
        return o.execute(text(
            "SELECT b.id, b.customer_id, b.booked_by, b.seats, c.user_id, c.full_name, c.phone, c.email, c.notes, "
            "g.booking_code FROM ride_bookings b JOIN customers c ON c.id = b.customer_id "
            "LEFT JOIN ride_guest_bookings g ON g.booking_id = b.id WHERE b.ride_trip_id = :t"), {"t": net.trip}).all()


def _count(world, table) -> int:
    with world.owner.connect() as o:
        return o.execute(text(f"SELECT count(*) FROM {table}")).scalar()


def test_a_visitor_books_without_an_account(world):
    net = Net(world, seats=3)
    users = _count(world, "users")
    payments = _count(world, "payments")
    body = _body(net, seats=2, email="khach@example.com", note="Có hành lý")
    r = client.post(URL, json=body)
    assert r.status_code == 201, r.text
    assert r.headers["cache-control"] == "no-store"
    out = r.json()
    assert len(out["booking_code"]) == 10 and set(out["booking_code"]) <= set(guest.CODE_ALPHABET)
    assert (out["status"], out["seats"], out["pickup_name"], out["dropoff_name"]) == ("BOOKED", 2, "Điểm 0", "Điểm 2")
    assert float(out["total_amount"]) == 200000 and len(out["seat_numbers"]) == 2
    assert out["route_name"] == "Tuyến thử" and out["departure_time"]
    # no personal data and no internal id in the public answer
    assert body["phone"] not in r.text and "Khách Vãng Lai" not in r.text and "example.com" not in r.text
    assert not [k for k in out if k == "id" or k.endswith("_id")]

    row, = _rows(world, net)
    assert row.booked_by is None and row.user_id is None and row.booking_code == out["booking_code"]
    assert (row.full_name, row.phone, row.email, row.notes) == ("Khách Vãng Lai", body["phone"], "khach@example.com", "Có hành lý")
    assert _count(world, "users") == users and _count(world, "payments") == payments
    with world.owner.connect() as o:
        audit = o.execute(text("SELECT actor_user_id, changes FROM audit_logs WHERE target_id = :i"), {"i": str(row.id)}).one()
    assert audit.actor_user_id is None and audit.changes["source"] == "GUEST"
    assert body["phone"] not in str(audit.changes)


def test_a_guest_is_never_attached_to_an_account_with_the_same_phone(world):
    net = Net(world, seats=3)
    account, customer_id = world.customer()
    with world.owner.connect() as o:
        phone = o.execute(text("SELECT phone FROM customers WHERE id = :i"), {"i": customer_id}).scalar()
    assert client.post(URL, json=_body(net, phone=phone)).status_code == 201
    row, = _rows(world, net)
    assert row.customer_id != customer_id and row.user_id is None
    mine = client.get(f"{API}/bookings", headers=account.headers).json()
    assert mine["total"] == 0


def test_lookup_needs_code_and_phone(world):
    net = Net(world, seats=3)
    a, b = _body(net), _body(net)
    code_a = client.post(URL, json=a).json()["booking_code"]
    client.post(URL, json=b)
    look = lambda code, phone: client.post(LOOKUP, json={"booking_code": code, "phone": phone})  # noqa: E731
    ok = look(code_a, a["phone"])
    assert ok.status_code == 200 and ok.json()["booking_code"] == code_a
    assert a["phone"] not in ok.text and "Khách" not in ok.text
    pretty = f"{code_a[:5].lower()}-{code_a[5:].lower()}"
    assert look(pretty, "+84" + a["phone"][1:]).status_code == 200
    wrong_phone, unknown = look(code_a, b["phone"]), look("2" * 10, a["phone"])
    assert wrong_phone.status_code == unknown.status_code == 404
    assert wrong_phone.json() == unknown.json()  # does not reveal that the code exists
    assert client.post(LOOKUP, json={"booking_code": code_a}).status_code == 422
    row = _rows(world, net)[0]
    assert client.get(f"{API}/bookings/{row.id}").status_code == 401


def test_lookup_attempts_are_limited(world):
    net = Net(world, seats=3)
    body = _body(net)
    code = client.post(URL, json=body).json()["booking_code"]
    codes = [client.post(LOOKUP, json={"booking_code": code, "phone": _phone()}).status_code
             for _ in range(settings.GUEST_LOOKUP_MAX_FAILURES + 1)]
    assert codes == [404] * settings.GUEST_LOOKUP_MAX_FAILURES + [429]
    refused = client.post(LOOKUP, json={"booking_code": code, "phone": body["phone"]})
    assert refused.status_code == 429 and int(refused.headers["retry-after"]) > 0
    assert refused.json()["code"] == "GUEST_LOOKUP_RATE_LIMITED"


def test_bookings_are_limited_per_phone_and_per_ip(world, monkeypatch):
    net = Net(world, seats=4)
    monkeypatch.setattr(guest.phone_limiter, "max_requests", 1)
    phone = _phone()
    assert client.post(URL, json=_body(net, phone=phone)).status_code == 201
    again = client.post(URL, json=_body(net, phone="+84" + phone[1:]))
    assert again.status_code == 429 and again.json()["code"] == "GUEST_BOOKING_RATE_LIMITED"
    monkeypatch.setattr(guest.ip_limiter, "max_requests", 2)
    assert client.post(URL, json=_body(net)).status_code == 429
    assert len(_rows(world, net)) == 1


def test_double_click_makes_one_booking(world):
    net = Net(world, seats=4)
    body = _body(net, seats=2)
    answers = []

    def send(c):
        r = c.post(URL, json=body)
        answers.append(r.json())
        return r.status_code

    assert _race([send] * 4) == [201] * 4
    assert len({a["booking_code"] for a in answers}) == 1
    assert len(_rows(world, net)) == 1
    other = client.post(URL, json={**body, "seats": 1})  # same key, another request
    assert other.status_code == 409 and other.json()["code"] == "GUEST_REQUEST_REUSED"
    stranger = client.post(URL, json={**body, "phone": _phone()})  # the key alone reveals nothing
    assert stranger.status_code == 409 and answers[0]["booking_code"] not in stranger.text


def test_parallel_guests_and_customers_never_oversell(world):
    net = Net(world, seats=3)
    accounts = [world.customer()[0] for _ in range(3)]
    seat = {"ride_trip_id": net.trip, "pickup_stop_id": net.stops[0], "dropoff_stop_id": net.stops[2], "seats": 1}
    calls = [lambda c, b=_body(net): c.post(URL, json=b).status_code for _ in range(4)]
    calls += [lambda c, a=a: c.post(f"{API}/bookings", headers=a.headers, json=seat).status_code for a in accounts]
    codes = _race(calls)
    assert sorted(codes) == [201] * 3 + [409] * 4
    assert sum(r.seats for r in _rows(world, net)) == 3
    with world.owner.connect() as o:  # a refused guest leaves no passenger row behind
        orphans = o.execute(text("SELECT count(*) FROM customers c WHERE c.user_id IS NULL AND c.full_name = "
                                 "'Khách Vãng Lai' AND NOT EXISTS (SELECT 1 FROM ride_bookings b WHERE b.customer_id = c.id)")).scalar()
    assert orphans == 0


def test_trips_that_cannot_be_booked_are_refused(world):
    full = Net(world, seats=1)
    assert client.post(URL, json=_body(full)).status_code == 201
    r = client.post(URL, json=_body(full))
    assert (r.status_code, r.json()["code"]) == (409, "NOT_ENOUGH_SEATS")

    closed = Net(world, open_trip=False)
    assert client.post(URL, json=_body(closed)).json()["code"] == "TRIP_NOT_OPEN"

    cancelled = Net(world)
    c = client.post(f"{API}/trips/{cancelled.trip}/cancel", headers=cancelled.staff.headers, json={"reason": "Xe hỏng giữa đường"})
    assert c.status_code == 200, c.text
    assert client.post(URL, json=_body(cancelled)).json()["code"] == "TRIP_NOT_OPEN"

    unpriced = client.post(URL, json=_body(Net(world, fares=False)))
    assert unpriced.status_code == 409 and unpriced.json()["detail"].startswith("FARE_NOT_CONFIGURED")
    assert client.post(URL, json=_body(full, ride_trip_id=str(uuid.uuid4()))).status_code == 404


def test_only_approved_stops_of_the_trip(world):
    net = Net(world)
    other = Net(world)
    assert client.post(URL, json=_body(net, pickup_stop_id=other.stops[0])).status_code == 422
    assert client.post(URL, json=_body(net, p=2, d=0)).status_code == 422
    with world.owner.begin() as o:
        o.execute(text("UPDATE stops SET status = 'INACTIVE' WHERE id = :i"), {"i": net.stops[0]})
    assert client.post(URL, json=_body(net)).json()["code"] == "STOP_NO_LONGER_APPROVED"


@pytest.mark.parametrize("over", [
    {"full_name": " "}, {"full_name": "A\x00B"}, {"phone": "123"}, {"phone": ""}, {"email": "x"}, {"seats": 0},
    {"seats": settings.GUEST_BOOKING_MAX_SEATS + 1}, {"idempotency_key": "x"}, {"customer_id": str(uuid.uuid4())},
    {"organization_id": str(uuid.uuid4())}, {"status": "COMPLETED"}, {"total_amount": "0"},
])
def test_input_is_validated(world, over):
    assert client.post(URL, json=_body(Net(world, seats=10), **over)).status_code == 422


def test_staff_sees_the_guest_the_driver_only_the_name(world):
    net = Net(world, seats=3)
    body = _body(net)
    code = client.post(URL, json=body).json()["booking_code"]
    listed = client.get(f"{API}/bookings", headers=net.staff.headers, params={"trip_id": net.trip}).json()["items"]
    assert listed[0]["guest"] == {"booking_code": code, "full_name": "Khách Vãng Lai", "phone": body["phone"],
                                  "email": None, "note": None}
    assert client.get(f"{API}/trips/{net.trip}/bookings", headers=net.admin.headers).json()[0]["guest"]["phone"] == body["phone"]
    elsewhere = world.user("STAFF", branch=world.branch("elsewhere"))
    assert client.get(f"{API}/bookings", headers=elsewhere.headers, params={"trip_id": net.trip}).json()["total"] == 0

    account, _ = world.customer()
    assert client.get(f"{API}/bookings/{listed[0]['id']}", headers=account.headers).status_code == 404
    own = client.post(f"{API}/bookings", headers=account.headers, json={
        "ride_trip_id": net.trip, "pickup_stop_id": net.stops[0], "dropoff_stop_id": net.stops[2], "seats": 1})
    assert own.status_code == 201 and own.json()["guest"] is None

    driver = client.get(f"{API}/driver/trips/{net.trip}", headers=net.driver_account.headers)
    assert "Khách Vãng Lai" in driver.text and body["phone"] not in driver.text and code not in driver.text
    assert client.post(f"{API}/driver/trips/{net.trip}/start", headers=net.driver_account.headers).status_code == 200
    board = client.post(f"{API}/driver/bookings/{listed[0]['id']}/board", headers=net.driver_account.headers)
    assert board.status_code == 200 and board.json()["guest"] is None and body["phone"] not in board.text


def test_staff_cancels_and_the_guest_sees_it(world):
    net = Net(world, seats=1)
    body = _body(net)
    code = client.post(URL, json=body).json()["booking_code"]
    r = client.post(f"{API}/bookings/{_rows(world, net)[0].id}/cancel", headers=net.staff.headers, json={"reason": "Khách gọi huỷ vé"})
    assert r.status_code == 200, r.text
    seen = client.post(LOOKUP, json={"booking_code": code, "phone": body["phone"]})
    assert seen.json()["status"] == "CANCELLED" and "Khách gọi" not in seen.text
    assert client.post(URL, json=_body(net)).status_code == 201  # the seat is free again


def test_another_company_is_out_of_reach(world):
    net_b = Net(world, org="b")
    assert client.post(URL, json=_body(net_b)).status_code == 404
    net = Net(world)
    client.post(URL, json=_body(net))
    admin_b = world.user("ADMIN", org="b")
    assert client.get(f"{API}/bookings", headers=admin_b.headers).json()["total"] == 0


def test_switch_off(world, monkeypatch):
    net = Net(world)
    body = _body(net)
    code = client.post(URL, json=body).json()["booking_code"]
    monkeypatch.setattr(settings, "GUEST_BOOKING_ENABLED", False)
    r = client.post(URL, json=_body(net))
    assert r.status_code == 403 and r.json()["code"] == "GUEST_BOOKING_OFF"
    assert client.post(LOOKUP, json={"booking_code": code, "phone": body["phone"]}).status_code == 200
