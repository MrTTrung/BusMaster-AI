"""Vehicle running costs (ERP-1, Q-03): record, void, summary. Runtime role."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import text

from app.services import vehicle_costs
from tests.mobility.conftest import client
from tests.mobility.test_shared_ride import Net

API = "/api/v1/vehicle-costs"
TODAY = vehicle_costs.today()


def _cost(account, vehicle, category="FUEL", amount="500000", **extra):
    body = {"vehicle_id": str(vehicle), "category": category, "amount": amount, "incurred_on": str(TODAY), **extra}
    return client.post(API, headers=account.headers, json=body)


def test_record_validate_and_void(world):
    staff, admin = world.user("STAFF"), world.user("ADMIN")
    vehicle = world.vehicle()
    r = _cost(staff, vehicle, liters="20.5", odometer="12000", note="Đổ dầu")
    assert r.status_code == 201, r.text
    cost = r.json()
    assert cost["status"] == "RECORDED" and cost["vehicle_plate"].startswith("PYM") and cost["liters"] == "20.50"
    assert _cost(staff, vehicle, category="TOLL", liters="5").status_code == 422  # liters only for fuel
    assert _cost(staff, vehicle, amount="0").status_code == 422
    assert _cost(staff, vehicle, incurred_on=str(TODAY + timedelta(days=1))).status_code == 422  # not in the future
    assert _cost(staff, uuid.uuid4()).status_code == 404
    assert _cost(staff, vehicle, receipt_url="http://x").status_code == 422  # no files (Q-04)
    driver, _ = world.driver()
    assert _cost(driver, vehicle).status_code == 403
    # only ADMIN voids, with a reason; a void is final
    assert client.post(f"{API}/{cost['id']}/void", headers=staff.headers, json={"reason": "Nhập nhầm số"}).status_code == 403
    voided = client.post(f"{API}/{cost['id']}/void", headers=admin.headers, json={"reason": "Nhập nhầm số"})
    assert voided.status_code == 200 and voided.json()["status"] == "VOIDED"
    assert client.post(f"{API}/{cost['id']}/void", headers=admin.headers, json={"reason": "Lần nữa"}).status_code == 409
    listed = client.get(API, headers=staff.headers, params={"vehicle_id": str(vehicle)}).json()
    assert listed["total"] == 0  # voided rows leave the default list
    with_voided = client.get(API, headers=staff.headers, params={"vehicle_id": str(vehicle), "include_voided": True}).json()
    assert [c["id"] for c in with_voided["items"]] == [cost["id"]]
    with world.owner.connect() as o:
        actions = o.execute(text("SELECT action FROM audit_logs WHERE target_id = :t ORDER BY occurred_at"), {"t": cost["id"]}).scalars().all()
    assert actions == ["vehicle_cost.create", "vehicle_cost.void"]


def test_trip_link_must_be_the_same_vehicle(world):
    net = Net(world)
    staff = net.staff
    assert _cost(staff, net.vehicle, ride_trip_id=net.trip).status_code == 201
    other = world.vehicle()
    assert _cost(staff, other, ride_trip_id=net.trip).status_code == 422
    assert _cost(staff, net.vehicle, ride_trip_id=str(uuid.uuid4())).status_code == 404
    assert _cost(staff, net.vehicle, ride_trip_id=net.trip, charter_trip_id=str(uuid.uuid4())).status_code == 422


def test_summary_adds_maintenance_and_skips_voided(world):
    staff, admin = world.user("STAFF"), world.user("ADMIN")
    vehicle = world.vehicle()
    _cost(staff, vehicle, amount="400000", liters="20")
    _cost(staff, vehicle, amount="100000", liters="5")
    _cost(staff, vehicle, category="TOLL", amount="35000")
    wrong = _cost(staff, vehicle, category="OTHER", amount="999999").json()["id"]
    client.post(f"{API}/{wrong}/void", headers=admin.headers, json={"reason": "Nhập trùng"})
    _cost(staff, vehicle, category="OTHER", amount="50000", incurred_on=str(TODAY - timedelta(days=40)))  # outside range
    with world.owner.begin() as o:
        o.execute(text("INSERT INTO maintenance (id, organization_id, vehicle_id, maintenance_type, start_date, end_date, cost) "
                       "VALUES (:i, :o, :v, 'Thay dầu', :d, :d, 250000)"),
                  {"i": uuid.uuid4(), "o": world.org_a, "v": vehicle, "d": TODAY})
        o.execute(text("INSERT INTO maintenance (id, organization_id, vehicle_id, maintenance_type, start_date, end_date, cost) "
                       "VALUES (:i, :o, :v, 'Lốp cũ', :d, :d, 777000)"),  # before the range: not counted
                  {"i": uuid.uuid4(), "o": world.org_a, "v": vehicle, "d": TODAY - timedelta(days=40)})
    rows = client.get(f"{API}/summary", headers=staff.headers, params={
        "vehicle_id": str(vehicle), "date_from": str(TODAY - timedelta(days=7)), "date_to": str(TODAY)}).json()
    assert len(rows) == 1
    r = rows[0]
    assert (r["fuel"], r["toll"], r["other"], r["maintenance"], r["total"], r["fuel_liters"]) == \
        ("500000.00", "35000.00", "0.00", "250000.00", "785000.00", "25.00")
    bad = client.get(f"{API}/summary", headers=staff.headers, params={"date_from": str(TODAY), "date_to": str(TODAY - timedelta(days=1))})
    assert bad.status_code == 422


def test_other_company_costs_are_invisible(world):
    admin_b = world.user("ADMIN", org="b")
    vehicle_b = world.vehicle(org="b")
    cost_b = _cost(admin_b, vehicle_b).json()["id"]
    staff_a, admin_a = world.user("STAFF"), world.user("ADMIN")
    assert _cost(staff_a, vehicle_b).status_code == 404
    assert cost_b not in [c["id"] for c in client.get(API, headers=staff_a.headers, params={"include_voided": True}).json()["items"]]
    assert client.post(f"{API}/{cost_b}/void", headers=admin_a.headers, json={"reason": "Không phải của tôi"}).status_code == 404
    rows = client.get(f"{API}/summary", headers=staff_a.headers, params={"date_from": str(date(2000, 1, 1)), "date_to": str(TODAY)}).json()
    assert str(vehicle_b) not in [r["vehicle_id"] for r in rows]
