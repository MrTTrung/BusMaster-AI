"""Charter booking state machine (D-10, approved 2026-12-28).

Rows are created with fresh UUIDs and removed by the shared ``env`` fixture.
"""

import threading
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.audit_log import AuditLog
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.refund import Refund
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.services import charter_states as cs
from tests.api.test_schedule_conflicts import _headers, env as base_env  # noqa: F401
from tests.api.test_tenant_isolation import world  # noqa: F401
from tests.api.test_tenant_isolation import _headers as org_headers

client = TestClient(app)
BOOKINGS, TRIPS, SCHEDULES = "/api/v1/bookings", "/api/v1/trips", "/api/v1/schedules"
REASON = "Khách báo đổi kế hoạch"

ALLOWED = {
    ("PENDING", "QUOTED"), ("PENDING", "CONFIRMED"), ("PENDING", "REJECTED"), ("PENDING", "CANCELLED"),
    ("QUOTED", "CONFIRMED"), ("QUOTED", "REJECTED"), ("QUOTED", "CANCELLED"),
    ("CONFIRMED", "COMPLETED"), ("CONFIRMED", "CANCELLED"),
}
ALL = ("PENDING", "QUOTED", "CONFIRMED", "COMPLETED", "REJECTED", "CANCELLED")


@pytest.fixture
def env(base_env):  # noqa: F811
    db = base_env["db"]
    paid_bookings = []

    def booking(status="PENDING", start_h=0, end_h=4, **values):
        b = base_env["booking"](start_h, end_h)
        b.status = status
        for key, value in values.items():
            setattr(b, key, value)
        db.commit()
        return b

    def pay(b, amount="1000000", refunded=None):
        paid_bookings.append(b.id)
        p = Payment(id=uuid.uuid4(), booking_id=b.id, amount=Decimal(amount), payment_method="CASH",
                    payment_type="PAYMENT", payment_date=datetime.now(timezone.utc), status="SETTLED")
        db.add(p)
        db.flush()
        if refunded:
            db.add(Refund(id=uuid.uuid4(), payment_id=p.id, amount=Decimal(refunded), status="SUCCEEDED"))
        db.commit()
        return p

    def trip(b, status="PLANNED", vehicle=None, driver=None, **values):
        t = Trip(id=uuid.uuid4(), booking_id=b.id, vehicle_id=(vehicle or base_env["vehicle"]()).id,
                 driver_id=(driver or base_env["driver"]()).id, status=status, **values)
        db.add(t)
        db.commit()
        return t

    def status_of(b):
        db.expire_all()
        return db.get(Booking, b.id).status

    def logs(target_id, action):
        db.expire_all()
        return (db.query(AuditLog).filter(AuditLog.target_id == str(target_id), AuditLog.action == action)
                .order_by(AuditLog.occurred_at).all())

    users = {r: base_env["user"](r) for r in ("ADMIN", "STAFF")}
    yield {**base_env, "booking": booking, "pay": pay, "trip": trip, "status_of": status_of, "logs": logs,
           "users": users, "admin": _headers(users["ADMIN"]), "staff": _headers(users["STAFF"])}

    db.rollback()
    if paid_bookings:
        ids = [i for (i,) in db.query(Payment.id).filter(Payment.booking_id.in_(paid_bookings))]
        db.query(Refund).filter(Refund.payment_id.in_(ids)).delete(synchronize_session=False)
        db.query(Payment).filter(Payment.id.in_(ids)).delete(synchronize_session=False)
        db.commit()


def move(b, status, headers, **body):
    return client.patch(f"{BOOKINGS}/{b if isinstance(b, str) else b.id}/status", json={"status": status, **body}, headers=headers)


def full_body(target):
    return {
        "QUOTED": {"quoted_price": "5000000"},
        "CONFIRMED": {"confirmed_price": "4800000", "customer_agreed": True},
        "REJECTED": {"reason": REASON}, "CANCELLED": {"reason": REASON},
    }.get(target, {})


DONE = {"actual_start": datetime(2026, 1, 1, 1, tzinfo=timezone.utc), "actual_end": datetime(2026, 1, 1, 5, tzinfo=timezone.utc)}


@pytest.mark.parametrize("source", ALL)
def test_every_pair_of_statuses(env, source):
    """All 36 pairs with every other condition satisfied: only the approved ones pass."""
    for target in ALL:
        b = env["booking"](source, quoted_price=Decimal("1"), confirmed_price=Decimal("1"))
        if target == "COMPLETED":
            env["trip"](b, "COMPLETED", **DONE)
        r = move(b, target, env["admin"], **full_body(target))
        if (source, target) in ALLOWED:
            assert r.status_code == 200, (source, target, r.text)
            assert r.json()["status"] == target == env["status_of"](b)
        else:
            assert r.status_code == 409, (source, target, r.text)
            assert env["status_of"](b) == source


def test_table_matches_the_approved_decision():
    assert {(s, t) for s, targets in cs.TRANSITIONS.items() for t in targets} == ALLOWED
    assert set(cs.BOOKING_STATUSES) == set(ALL) == set(cs.TRANSITIONS)


def test_unknown_and_derived_statuses_are_refused(env):
    b = env["booking"]()
    for bad in ("ASSIGNED", "IN_TRIP", "PENDING_REQUEST", "ANYTHING", "   ", "X" * 21):
        assert move(b, bad, env["admin"]).status_code == 422, bad
    legacy = env["booking"]("ASSIGNED")  # stored by the former free-form API
    assert move(legacy, "CONFIRMED", env["admin"], **full_body("CONFIRMED")).status_code == 409
    assert client.get(f"{BOOKINGS}/{legacy.id}/transitions", headers=env["admin"]).json()["options"] == []


@pytest.mark.parametrize("source", ["PENDING", "QUOTED"])
def test_confirm_needs_price_and_recorded_agreement(env, source):
    b = env["booking"](source, quoted_price=Decimal("5000000"))
    r = move(b, "CONFIRMED", env["staff"], customer_agreed=True)
    assert r.status_code == 422 and r.json()["code"] == "BOOKING_PRICE_REQUIRED"
    r = move(b, "CONFIRMED", env["staff"], confirmed_price="4800000")
    assert r.status_code == 422 and r.json()["code"] == "BOOKING_AGREEMENT_REQUIRED"
    assert env["status_of"](b) == source
    stored = env["db"].get(Booking, b.id)
    assert stored.confirmed_price is None  # a refused step saves nothing

    r = move(b, "CONFIRMED", env["staff"], confirmed_price="4800000", customer_agreed=True)
    assert r.status_code == 200 and r.json()["confirmed_price"] == "4800000.00"
    (log,) = env["logs"](b.id, "booking.status_change")
    assert log.actor_user_id == env["users"]["STAFF"].id and log.actor_role == "STAFF" and log.occurred_at
    assert log.changes["before"] == {"status": source, "confirmed_price": None}
    assert log.changes["after"] == {"status": "CONFIRMED", "confirmed_price": "4800000"}
    assert log.changes["customer_agreed"] is True and log.changes["agreed_price"] == "4800000"
    assert "recorded_after_departure" not in log.changes


def test_quote_needs_a_price_and_prices_belong_to_their_step(env):
    b = env["booking"]()
    r = move(b, "QUOTED", env["staff"])
    assert r.status_code == 422 and r.json()["code"] == "BOOKING_QUOTE_REQUIRED"
    assert move(b, "QUOTED", env["staff"], confirmed_price="1").status_code == 422
    assert move(b, "CANCELLED", env["staff"], reason=REASON, quoted_price="1").status_code == 422
    assert move(b, "QUOTED", env["staff"], quoted_price="-1").status_code == 422
    r = move(b, "QUOTED", env["staff"], quoted_price="5000000.50")
    assert r.status_code == 200 and r.json()["quoted_price"] == "5000000.50"


@pytest.mark.parametrize("target", ["REJECTED", "CANCELLED"])
def test_reject_and_cancel_need_a_reason(env, target):
    b = env["booking"]()
    for body in ({}, {"reason": "   "}):
        r = move(b, target, env["staff"], **body)
        assert r.status_code == 422 and r.json()["code"] == "BOOKING_REASON_REQUIRED"
    assert move(b, target, env["staff"], reason="ab").status_code == 422
    assert move(b, target, env["staff"], reason=f"  {REASON} ").status_code == 200
    (log,) = env["logs"](b.id, "booking.status_change")
    assert log.changes["reason"] == REASON
    assert log.changes["before"]["status"] == "PENDING" and log.changes["after"]["status"] == target


def test_roles(env):
    confirmed = env["booking"]("CONFIRMED", confirmed_price=Decimal("1"))
    r = move(confirmed, "CANCELLED", env["staff"], reason=REASON)
    assert r.status_code == 403 and r.json()["code"] == "BOOKING_ADMIN_CANCEL_ONLY"
    assert env["status_of"](confirmed) == "CONFIRMED"
    staff_view = client.get(f"{BOOKINGS}/{confirmed.id}/transitions", headers=env["staff"]).json()
    assert [o["status"] for o in staff_view["options"]] == ["COMPLETED"]

    b = env["booking"]()
    for role in ("CUSTOMER", "DRIVER"):
        headers = _headers(env["user"](role))
        assert move(b, "CANCELLED", headers, reason=REASON).status_code == 403
        assert client.get(f"{BOOKINGS}/{b.id}/transitions", headers=headers).status_code == 403
    assert move(b, "CANCELLED", {}, reason=REASON).status_code == 401
    assert client.get(f"{BOOKINGS}/{b.id}/transitions").status_code == 401
    assert env["status_of"](b) == "PENDING"
    assert move(confirmed, "CANCELLED", env["admin"], reason=REASON).status_code == 200


def test_another_company_cannot_see_or_move_the_booking(env, world):  # noqa: F811
    b = env["booking"]()
    other = org_headers(world.user(world.org_b))
    assert move(b, "CANCELLED", other, reason=REASON).status_code == 404
    assert client.get(f"{BOOKINGS}/{b.id}/transitions", headers=other).status_code == 404
    assert env["status_of"](b) == "PENDING"


def test_transitions_endpoint_reports_blockers_and_warnings(env):
    b = env["booking"]()
    env["trip"](b)
    env["pay"](b, "1500000", refunded="500000")
    data = client.get(f"{BOOKINGS}/{b.id}/transitions", headers=env["staff"]).json()
    options = {o["status"]: o for o in data["options"]}
    assert set(options) == {"QUOTED", "CONFIRMED", "REJECTED", "CANCELLED"} and data["is_final"] is False
    assert "chuyến" in options["CANCELLED"]["blocker"] and options["CONFIRMED"]["blocker"] is None
    assert options["CONFIRMED"]["requires_price"] == "confirmed_price" and options["CONFIRMED"]["requires_customer_agreement"]
    assert options["REJECTED"]["requires_reason"] and "1.000.000" in options["CANCELLED"]["warnings"][0]
    done = env["booking"]("CANCELLED")
    data = client.get(f"{BOOKINGS}/{done.id}/transitions", headers=env["admin"]).json()
    assert data["is_final"] is True and data["options"] == []


def test_cancel_trip_first_then_booking_and_the_vehicle_is_free(env):
    v, d = env["vehicle"](), env["driver"]()
    b = env["booking"]("CONFIRMED", confirmed_price=Decimal("1"))
    t = env["trip"](b, vehicle=v, driver=d)
    linked = env["raw_schedule"](v, d, env["t0"], env["t0"] + timedelta(hours=4), "CONFIRMED", trip_id=t.id)

    r = move(b, "CANCELLED", env["admin"], reason=REASON)
    assert r.status_code == 409 and r.json()["code"] == "BOOKING_HAS_TRIPS"
    assert env["status_of"](b) == "CONFIRMED"

    other = env["booking"](start_h=1, end_h=3)
    new_trip = {"booking_id": str(other.id), "vehicle_id": str(v.id), "driver_id": str(d.id), "status": "PLANNED"}
    assert client.post(TRIPS, json=new_trip, headers=env["staff"]).status_code == 409  # still occupied

    path = f"{TRIPS}/{t.id}/status"
    r = client.patch(path, json={"status": "CANCELLED"}, headers=env["staff"])
    assert r.status_code == 422 and r.json()["code"] == "TRIP_REASON_REQUIRED"
    r = client.patch(path, json={"status": "CANCELLED", "reason": REASON}, headers=env["staff"])
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"

    env["db"].expire_all()
    assert env["db"].get(Schedule, linked.id).status == "CANCELLED"
    (trip_log,) = env["logs"](t.id, "trip.status_change")
    assert trip_log.changes["reason"] == REASON and trip_log.changes["before"] == {"status": "PLANNED"}
    (schedule_log,) = env["logs"](linked.id, "schedule.status_change")
    assert schedule_log.changes["cancelled_with_trip"] == str(t.id)

    assert client.post(TRIPS, json=new_trip, headers=env["staff"]).status_code == 201  # vehicle and driver are free
    assert move(b, "CANCELLED", env["admin"], reason=REASON).status_code == 200

    # A cancelled trip stays cancelled, and its schedule cannot take the vehicle back.
    assert client.patch(path, json={"status": "PLANNED"}, headers=env["staff"]).status_code == 409
    assert client.put(f"{TRIPS}/{t.id}", json={"vehicle_id": str(v.id)}, headers=env["staff"]).status_code == 409
    r = client.patch(f"{SCHEDULES}/{linked.id}/status", json={"status": "CONFIRMED"}, headers=env["staff"])
    assert r.status_code == 409 and r.json()["code"] == "BOOKING_CLOSED"


def test_running_or_finished_trip_cannot_be_cancelled(env):
    for status, code in (("STARTED", 409), ("ARRIVED_PICKUP", 409), ("COMPLETED", 409), ("INCIDENT", 200)):
        t = env["trip"](env["booking"](), status)
        r = client.patch(f"{TRIPS}/{t.id}/status", json={"status": "CANCELLED", "reason": REASON}, headers=env["admin"])
        assert r.status_code == code, (status, r.text)


def test_active_schedule_without_trip_blocks_cancel(env):
    b = env["booking"]()
    s = env["raw_schedule"](env["vehicle"](), env["driver"](), env["t0"], env["t0"] + timedelta(hours=1))
    s.booking_id = b.id
    env["db"].commit()
    r = move(b, "REJECTED", env["staff"], reason=REASON)
    assert r.status_code == 409 and r.json()["code"] == "BOOKING_HAS_SCHEDULES"
    assert client.patch(f"{SCHEDULES}/{s.id}/status", json={"status": "CANCELLED"}, headers=env["staff"]).status_code == 200
    assert move(b, "REJECTED", env["staff"], reason=REASON).status_code == 200


@pytest.mark.parametrize("status", ["REJECTED", "CANCELLED", "COMPLETED"])
def test_closed_booking_takes_no_trip(env, status):
    b = env["booking"](status, confirmed_price=Decimal("1"))
    v, d = env["vehicle"](), env["driver"]()
    body = {"booking_id": str(b.id), "vehicle_id": str(v.id), "driver_id": str(d.id), "status": "PLANNED"}
    r = client.post(TRIPS, json=body, headers=env["admin"])
    assert r.status_code == 409 and r.json()["code"] == "BOOKING_CLOSED"
    moved = env["trip"](env["booking"]())
    assert client.put(f"{TRIPS}/{moved.id}", json={"booking_id": str(b.id)}, headers=env["admin"]).status_code == 409
    if status != "COMPLETED":
        window = {"start_time": env["t0"].isoformat(), "end_time": (env["t0"] + timedelta(hours=1)).isoformat()}
        r = client.post(SCHEDULES, headers=env["admin"], json={
            "vehicle_id": str(v.id), "driver_id": str(d.id), "booking_id": str(b.id), "status": "CONFIRMED",
            "include_deadhead": False, **window})
        assert r.status_code == 409, r.text


def test_new_trip_cannot_start_cancelled(env):
    b = env["booking"]()
    body = {"booking_id": str(b.id), "vehicle_id": str(env["vehicle"]().id), "driver_id": str(env["driver"]().id),
            "status": "CANCELLED"}
    assert client.post(TRIPS, json=body, headers=env["admin"]).status_code == 422


def test_complete_needs_a_really_finished_trip(env):
    past = datetime.now(timezone.utc) - timedelta(days=3)
    b = env["booking"]("CONFIRMED", confirmed_price=Decimal("1"), departure_time=past, return_time=past + timedelta(hours=4))
    # The departure time has passed, and that alone proves nothing.
    r = move(b, "COMPLETED", env["admin"])
    assert r.status_code == 409 and r.json()["code"] == "BOOKING_TRIP_EVIDENCE"

    t = env["trip"](b, "STARTED")
    assert move(b, "COMPLETED", env["staff"]).json()["code"] == "BOOKING_TRIPS_UNFINISHED"
    assert client.patch(f"{TRIPS}/{t.id}/status", json={"status": "COMPLETED"}, headers=env["staff"]).status_code == 200
    assert move(b, "COMPLETED", env["staff"]).json()["code"] == "BOOKING_TRIP_EVIDENCE"  # no actual times
    future = {"actual_start": past.isoformat(), "actual_end": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}
    assert client.put(f"{TRIPS}/{t.id}", json=future, headers=env["staff"]).status_code == 200
    assert move(b, "COMPLETED", env["staff"]).json()["code"] == "BOOKING_TRIP_EVIDENCE"
    assert client.put(f"{TRIPS}/{t.id}", json={"actual_end": (past + timedelta(hours=4)).isoformat()},
                      headers=env["staff"]).status_code == 200
    second = env["trip"](b, "PLANNED")
    assert move(b, "COMPLETED", env["staff"]).json()["code"] == "BOOKING_TRIPS_UNFINISHED"
    client.patch(f"{TRIPS}/{second.id}/status", json={"status": "CANCELLED", "reason": REASON}, headers=env["staff"])
    assert move(b, "COMPLETED", env["staff"]).status_code == 200
    (log,) = env["logs"](b.id, "booking.status_change")
    assert log.changes["completed_trip_ids"] == [str(t.id)]

    # The evidence is now fixed; the distance may still be filled in.
    assert client.patch(f"{TRIPS}/{t.id}/status", json={"status": "PLANNED"}, headers=env["admin"]).status_code == 409
    assert client.put(f"{TRIPS}/{t.id}", json={"actual_end": None}, headers=env["admin"]).status_code == 409
    assert client.put(f"{TRIPS}/{t.id}", json={"distance_km": 120}, headers=env["admin"]).status_code == 200


def test_late_recording_is_marked_as_late(env):
    """A past trip can be recorded with real data; the audit says it was entered afterwards."""
    past = datetime.now(timezone.utc) - timedelta(days=4)
    b = env["booking"](departure_time=past, return_time=past + timedelta(hours=15))
    assert move(b, "COMPLETED", env["admin"]).status_code == 409
    assert move(b, "CONFIRMED", env["staff"], **full_body("CONFIRMED")).status_code == 200
    (log,) = env["logs"](b.id, "booking.status_change")
    assert log.changes["recorded_after_departure"] is True
    assert log.occurred_at > past + timedelta(days=3)  # never back-dated


def test_cancel_with_money_warns_and_never_refunds(env):
    b = env["booking"]("CONFIRMED", confirmed_price=Decimal("1"))
    p = env["pay"](b, "2000000")
    r = move(b, "CANCELLED", env["admin"], reason=REASON)
    assert r.status_code == 200 and "2.000.000" in r.json()["warnings"][0]
    env["db"].expire_all()
    assert env["db"].query(Refund).filter(Refund.payment_id == p.id).count() == 0
    assert env["db"].get(Payment, p.id).status == "SETTLED"
    (log,) = env["logs"](b.id, "booking.status_change")
    assert Decimal(log.changes["collected_not_refunded"]) == Decimal("2000000")
    assert client.get(f"{BOOKINGS}/{b.id}", headers=env["admin"]).json()["warnings"] == []

    # The manual refund still works on the cancelled booking and is audited.
    r = client.post("/api/v1/refunds", json={"payment_id": str(p.id), "amount": "2000000"}, headers=env["staff"])
    assert r.status_code == 201, r.text
    assert env["logs"](r.json()["id"], "refund.create")


def test_price_behind_a_status_cannot_be_removed(env):
    b = env["booking"]("CONFIRMED", confirmed_price=Decimal("1"))
    r = client.put(f"{BOOKINGS}/{b.id}", json={"confirmed_price": None}, headers=env["staff"])
    assert r.status_code == 409 and r.json()["code"] == "BOOKING_PRICE_LOCKED"
    q = env["booking"]("QUOTED", quoted_price=Decimal("1"))
    assert client.put(f"{BOOKINGS}/{q.id}", json={"quoted_price": None}, headers=env["staff"]).status_code == 409
    assert client.put(f"{BOOKINGS}/{q.id}", json={"quoted_price": "2"}, headers=env["staff"]).status_code == 200
    # Status is not an ordinary field.
    assert client.put(f"{BOOKINGS}/{q.id}", json={"status": "CONFIRMED"}, headers=env["admin"]).status_code == 422


def test_assigned_and_in_trip_are_derived(env):
    b = env["booking"]("CONFIRMED", confirmed_price=Decimal("1"))

    def seen():
        one = client.get(f"{BOOKINGS}/{b.id}", headers=env["staff"]).json()
        assert one["status"] == "CONFIRMED"
        return one["operational_status"]

    assert seen() is None
    t = env["trip"](b)
    assert seen() == "ASSIGNED"
    for status, expected in (("STARTED", "IN_TRIP"), ("ARRIVED_PICKUP", "IN_TRIP"), ("INCIDENT", "ASSIGNED"), ("CANCELLED", None)):
        body = {"status": status, "reason": REASON}
        assert client.patch(f"{TRIPS}/{t.id}/status", json=body, headers=env["staff"]).status_code == 200
        assert seen() == expected


def test_statistics_leave_out_rejected_and_cancelled(env):
    def numbers():
        # The bookings are the only ones departing on these far-future days.
        day = env["t0"].date()
        params = {"date_from": str(day - timedelta(days=1)), "date_to": str(day + timedelta(days=1)), "basis": "departure"}
        a = client.get(f"{BOOKINGS}/analytics", params=params, headers=env["staff"]).json()
        return Decimal(a["confirmed_price_sum_excluding_cancelled"]), a["upcoming_without_trip_total"]

    price, waiting = numbers()
    env["booking"]("CONFIRMED", confirmed_price=Decimal("100"))
    env["booking"]("REJECTED", confirmed_price=Decimal("1000"))
    env["booking"]("CANCELLED", confirmed_price=Decimal("10000"))
    assert numbers() == (price + 100, waiting + 1)


def test_two_operators_at_once_only_one_wins(env):
    b = env["booking"]()
    booking_id = str(b.id)  # threads must not touch the shared session
    results = []

    def act(target):
        results.append(move(booking_id, target, env["admin"], reason=REASON).status_code)

    threads = [threading.Thread(target=act, args=(t,)) for t in ("REJECTED", "CANCELLED")]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [200, 409]
    assert len(env["logs"](b.id, "booking.status_change")) == 1


def test_trip_creation_races_with_cancel(env):
    """Either the trip exists and the cancel is refused, or the reverse. Never both."""
    for _ in range(4):
        b = env["booking"]()
        body = {"booking_id": str(b.id), "vehicle_id": str(env["vehicle"]().id), "driver_id": str(env["driver"]().id),
                "status": "PLANNED"}
        out = {}
        threads = [
            threading.Thread(target=lambda: out.update(trip=client.post(TRIPS, json=body, headers=env["staff"]).status_code)),
            threading.Thread(target=lambda: out.update(cancel=move(body["booking_id"], "CANCELLED", env["admin"], reason=REASON).status_code)),
        ]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert (out["trip"], out["cancel"]) in {(201, 409), (409, 200)}, out


def test_no_ai_code_can_change_a_booking_status():
    ai = Path(__file__).resolve().parents[2] / "app" / "services" / "ai"
    for path in ai.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for forbidden in ("booking_service.update", "trip_service.update", "ensure_transition", "BookingStatusUpdate"):
            assert forbidden not in source, (path.name, forbidden)
