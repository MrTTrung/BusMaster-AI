"""SM-K-Q3: demo organizations operate on local/staging deployments only. Runtime role.

The deployment is switched by changing the live settings object (monkeypatch),
as a different DEPLOYMENT_ENVIRONMENT would at start-up.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.cli import seed_journal
from app.core.config import settings
from tests.mobility.conftest import PASSWORD, client
from tests.mobility.test_seed_journal import _session


def _deploy(monkeypatch, environment):
    monkeypatch.setattr(settings, "DEPLOYMENT_ENVIRONMENT", environment)


def _set_demo(world, value=True):
    with world.owner.begin() as o:
        o.execute(text("UPDATE organizations SET is_demo = :v WHERE id = :o"), {"v": value, "o": world.org_b})


def _login(account):
    return client.post("/api/v1/auth/login", json={"email": account.email, "password": PASSWORD})


def test_demo_organization_is_shut_out_of_a_production_deployment(world, monkeypatch):
    demo_admin, real_admin = world.user("ADMIN", org="b"), world.user("ADMIN")
    _set_demo(world)
    _deploy(monkeypatch, "production")
    assert client.get("/api/v1/mobility/stops", headers=demo_admin.headers).status_code == 403  # every request
    assert _login(demo_admin).status_code == 403  # and sign-in
    assert client.get("/api/v1/mobility/stops", headers=real_admin.headers).status_code == 200  # real company unaffected
    assert _login(real_admin).status_code == 200
    with _session() as db, pytest.raises(seed_journal.SeedError):  # nor through the CLIs
        seed_journal.resolve_actor(db, demo_admin.email, None, ("ADMIN",))


def test_demo_organization_works_on_staging_but_still_cannot_book(world, monkeypatch):
    demo_admin = world.user("ADMIN", org="b")
    customer, _ = world.customer(org="b")
    _set_demo(world)
    _deploy(monkeypatch, "staging")
    assert client.get("/api/v1/mobility/stops", headers=demo_admin.headers).status_code == 200
    assert _login(demo_admin).status_code == 200
    charter = {"pickup_address": "Điểm đón demo", "destination": "Điểm đến demo",
               "departure_time": "2030-01-01T08:00:00+07:00", "passenger_count": 5, "requested_seat_capacity": 16}
    assert client.post("/api/v1/bookings", headers=customer.headers, json=charter).status_code == 409


def test_a_demo_public_organization_is_not_served_on_production(world, monkeypatch):
    with world.owner.begin() as o:
        code = o.execute(text("SELECT code FROM organizations WHERE id = :o"), {"o": world.org_b}).scalar()
    monkeypatch.setattr(settings, "PUBLIC_ORGANIZATION_CODE", code)
    _set_demo(world)
    _deploy(monkeypatch, "staging")
    assert client.get("/api/v1/mobility/public/stops").status_code == 200
    _deploy(monkeypatch, "production")
    assert client.get("/api/v1/mobility/public/stops").status_code == 403
    _set_demo(world, False)  # a real public company is served on production
    assert client.get("/api/v1/mobility/public/stops").status_code == 200


def test_on_production_real_bookings_go_through_and_demo_ones_never_reach_the_service(world, monkeypatch):
    from tests.mobility.test_shared_ride import Net
    real = Net(world, org="a")
    real_customer, _ = world.customer(org="a")
    demo = Net(world, org="b")
    demo_customer, _ = world.customer(org="b")
    _set_demo(world)
    _deploy(monkeypatch, "production")
    assert real.book(real_customer, 0, 2).status_code == 201  # the real business is not affected
    refused = demo.book(demo_customer, 0, 2)
    assert refused.status_code == 403 and refused.json() == {
        "detail": "Demo organizations are not available on this deployment", "code": "DEMO_NOT_HERE",
        "message": "Tổ chức demo không được dùng trên môi trường này."}
    _deploy(monkeypatch, "staging")  # on staging the demo company works, but its data still cannot be booked
    assert demo.book(demo_customer, 0, 2).json()["code"] == "DEMO_NOT_BOOKABLE"
