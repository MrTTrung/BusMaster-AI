"""SM-K demo organizations: nothing in them can be booked. Runtime role."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.db.session import SessionLocal
from tests.mobility.conftest import client
from tests.mobility.test_shared_ride import Net


def _set_demo(world, value):
    with world.owner.begin() as o:  # owner only: the runtime role cannot change is_demo
        o.execute(text("UPDATE organizations SET is_demo = :v WHERE id = :o"), {"v": value, "o": world.org_b})


def test_demo_organization_refuses_ride_and_charter_bookings(world):
    net = Net(world, org="b")
    customer, customer_id = world.customer(org="b")
    charter = {"pickup_address": "Điểm đón demo", "destination": "Điểm đến demo",
               "departure_time": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
               "passenger_count": 10, "requested_seat_capacity": 16}
    _set_demo(world, True)
    refused = net.book(customer, 0, 2)
    assert refused.status_code == 409 and refused.json()["detail"] == "Demo data cannot be booked"
    assert client.post("/api/v1/bookings", headers=customer.headers, json=charter).status_code == 409
    assert net.book(net.staff, 0, 2, customer_id=str(customer_id)).status_code == 409  # staff cannot book for a customer either
    _set_demo(world, False)  # the same requests go through once the flag is off
    assert net.book(customer, 0, 2).status_code == 201
    assert client.post("/api/v1/bookings", headers=customer.headers, json=charter).status_code == 201


def test_runtime_role_cannot_flag_or_unflag_demo(world):
    with SessionLocal() as db:
        with pytest.raises(ProgrammingError):  # column-level UPDATE grants do not include is_demo
            db.execute(text("UPDATE organizations SET is_demo = true WHERE id = :o"), {"o": world.org_a})
