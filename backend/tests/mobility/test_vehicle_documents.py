"""Vehicle documents and expiry alerts (Smart Mobility SM-D1). Runs as the RLS runtime role."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.services import vehicle_documents as service
from tests.mobility.conftest import client

API = "/api/v1/vehicle-documents"
TODAY = date(2027, 3, 1)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(service, "today", lambda: TODAY)


def _days(n: int) -> str:
    return (TODAY + timedelta(days=n)).isoformat()


def _create(account, vehicle, doc_type="INSURANCE", **extra):
    return client.post(API, headers=account.headers, json={"vehicle_id": str(vehicle), "doc_type": doc_type, **extra})


@pytest.mark.parametrize("left,level,status", [
    (-1, "OVERDUE", "EXPIRED"), (0, "D1", "EXPIRING"), (1, "D1", "EXPIRING"), (2, "D7", "EXPIRING"),
    (7, "D7", "EXPIRING"), (8, "D15", "EXPIRING"), (15, "D15", "EXPIRING"), (16, "D30", "EXPIRING"),
    (30, "D30", "EXPIRING"), (31, None, "VALID"),
])
def test_alert_steps_and_status(world, left, level, status):
    admin = world.user("ADMIN")
    doc = _create(admin, world.vehicle(), expires_on=_days(left)).json()
    assert doc["status"] == "PENDING_VERIFICATION" and doc["alert"] == level and doc["days_left"] == left
    verified = client.post(f"{API}/{doc['id']}/verify", headers=admin.headers).json()
    assert verified["status"] == status and verified["verified_by"] == str(admin.id)


def test_document_lifecycle_and_history(world):
    admin, staff = world.user("ADMIN"), world.user("STAFF")
    vehicle = world.vehicle()
    r = _create(staff, vehicle, document_number="BH-001", issuer="Bảo hiểm A", issued_on=_days(-300), expires_on=_days(65))
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["vehicle_plate"].startswith("PYM") and doc["alert"] is None
    assert _create(staff, vehicle).status_code == 409  # one current INSURANCE per vehicle
    assert client.post(f"{API}/{doc['id']}/verify", headers=staff.headers).status_code == 403
    assert client.post(f"{API}/{doc['id']}/verify", headers=admin.headers).json()["status"] == "VALID"
    assert client.post(f"{API}/{doc['id']}/verify", headers=admin.headers).status_code == 409
    # a note does not need verification again; a renewal does
    assert client.patch(f"{API}/{doc['id']}", headers=staff.headers, json={"note": "Bản gốc ở văn phòng"}).json()["status"] == "VALID"
    renewed = client.patch(f"{API}/{doc['id']}", headers=staff.headers, json={"expires_on": _days(400)}).json()
    assert renewed["status"] == "PENDING_VERIFICATION" and renewed["verified_by"] is None
    history = client.get(f"{API}/{doc['id']}/history", headers=staff.headers).json()
    assert [h["action"] for h in history] == ["vehicle_document.update", "vehicle_document.update",
                                              "vehicle_document.verify", "vehicle_document.create"]
    assert history[0]["changes"]["verification_cleared"] is True
    assert history[0]["changes"]["before"]["expires_on"] == _days(65)
    assert history[2]["actor_role"] == "ADMIN"


def test_validation(world):
    staff = world.user("STAFF")
    vehicle = world.vehicle()
    assert _create(staff, vehicle, issued_on=_days(10), expires_on=_days(5)).status_code == 422
    assert _create(staff, vehicle, doc_type="PASSPORT").status_code == 422
    assert _create(staff, vehicle, doc_type="OTHER").status_code == 422  # title required
    assert _create(staff, vehicle, file_url="http://x").status_code == 422  # no file storage (Q-04)
    import uuid
    assert client.post(API, headers=staff.headers, json={"vehicle_id": str(uuid.uuid4()), "doc_type": "BADGE"}).status_code == 404
    # several OTHER documents are allowed
    assert _create(staff, vehicle, doc_type="OTHER", title="Hợp đồng thuê bãi").status_code == 201
    assert _create(staff, vehicle, doc_type="OTHER", title="Giấy phép phụ").status_code == 201
    doc = _create(staff, vehicle, issued_on=_days(-10), expires_on=_days(20)).json()
    assert client.patch(f"{API}/{doc['id']}", headers=staff.headers, json={"expires_on": _days(-20)}).status_code == 422


def test_alerts_list_and_access(world):
    staff = world.user("STAFF")
    v1, v2 = world.vehicle(), world.vehicle()
    soon = _create(staff, v1, expires_on=_days(5)).json()["id"]
    late = _create(staff, v2, doc_type="INSPECTION", expires_on=_days(-3)).json()["id"]
    _create(staff, v2, doc_type="BADGE", expires_on=_days(200))
    alerts = client.get(API, headers=staff.headers, params={"alerts_only": True}).json()
    ids = [a["id"] for a in alerts]
    assert soon in ids and late in ids and ids.index(late) < ids.index(soon)  # most urgent first
    assert all(a["alert"] for a in alerts)
    assert {d["doc_type"] for d in client.get(API, headers=staff.headers, params={"vehicle_id": str(v2)}).json()} == {"INSPECTION", "BADGE"}
    for role in ("DRIVER", "CUSTOMER"):
        assert client.get(API, headers=world.user(role).headers).status_code == 403
    assert client.get(API).status_code == 401
    admin_b = world.user("ADMIN", org="b")
    assert client.get(f"{API}/{soon}", headers=admin_b.headers).status_code == 404
    assert client.get(f"{API}/{soon}/history", headers=admin_b.headers).status_code == 404
    assert soon not in [d["id"] for d in client.get(API, headers=admin_b.headers).json()]
    assert _create(admin_b, v1).status_code == 404  # company A's vehicle
