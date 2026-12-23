"""TASK 24 phase 7: WRITE actions need an explicit, checked confirmation.

MOCK NOTICE: PlanFake (from test_ai_copilot) scripts the AI; no real
provider is called. Writes go to the test database through the real services.
"""

import json
from datetime import date, timedelta

import pytest

from app.models.audit_log import AuditLog
from app.models.incident import Incident
from app.models.maintenance import Maintenance
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.ai.copilot.actions import action_store
from app.services.ai.copilot.conversation import conversation_store
from tests.api.test_ai_copilot import DAY, PlanFake, tools_plan
from tests.api.test_ai_smart_booking import _h, _use, client, env  # noqa: F401

ASK = "/api/v1/ai/copilot/ask"
ACT = "/api/v1/ai/copilot/actions"
INCIDENT = {"trip_ref": "CH-01", "incident_type": "vehicle", "category": "breakdown", "description": "Xe bị xì lốp tại km 20"}


@pytest.fixture
def world(env):
    conversation_store.clear()
    action_store.clear()
    cust = env["customer"]()
    vehicle = env["vehicle"]()
    mine, other = env["driver"](), env["driver"]()
    trip = env["trip"](env["booking"](cust, DAY), vehicle, mine)
    other_trip = env["trip"](env["booking"](cust, DAY.replace(day=13)), env["vehicle"](), other)
    db = env["db"]
    yield {"driver": db.get(User, mine.user_id), "trip": trip, "other_trip": other_trip, "vehicle": vehicle, "db": db, "env": env}
    trip_ids = [trip.id, other_trip.id]
    db.query(Incident).filter(Incident.trip_id.in_(trip_ids)).delete(synchronize_session=False)
    db.query(Maintenance).filter(Maintenance.vehicle_id == vehicle.id).delete(synchronize_session=False)
    db.commit()
    conversation_store.clear()
    action_store.clear()


def _incidents(db, trip_id) -> int:
    db.expire_all()
    return db.query(Incident).filter(Incident.trip_id == trip_id).count()


def _prepare_incident(world, fake=None):
    fake = fake or _use(PlanFake([tools_plan(("my_trips", {})), tools_plan(("report_incident", INCIDENT))]))
    headers = _h(world["driver"])
    first = client.post(ASK, json={"message": "Chuyến của tôi?"}, headers=headers).json()
    second = client.post(ASK, json={"message": "Báo sự cố xe xì lốp ở km 20", "conversation_id": first["conversation_id"]},
                         headers=headers)
    assert second.status_code == 200, second.text
    return fake, second.json()


def test_write_tool_only_prepares_and_confirmation_writes_once_with_audit(world):
    fake, reply = _prepare_incident(world)
    db, trip = world["db"], world["trip"]
    action = reply["pending_actions"][0]
    assert action["status"] == "PENDING" and action["tool"] == "report_incident"
    assert any("Không thay đổi trạng thái" in i for i in action["impact"])
    assert dict(action["fields"])["Mô tả"] == INCIDENT["description"]
    assert "Chưa có dữ liệu nào được ghi" in reply["answer"]
    assert fake.kinds() == ["plan", "answer", "plan"]  # no answer call for a preview
    assert _incidents(db, trip.id) == 0

    headers = _h(world["driver"])
    assert client.post(f"{ACT}/{action['id']}/confirm", json={}, headers=headers).status_code == 422
    assert client.post(f"{ACT}/{action['id']}/confirm", json={"confirm": False}, headers=headers).status_code == 422
    # TASK 25: only the JSON boolean true confirms (1, 1.0 and "true" did or could coerce).
    for loose in (1, 1.0, "true", "yes", None):
        assert client.post(f"{ACT}/{action['id']}/confirm", json={"confirm": loose}, headers=headers).status_code == 422, loose
    assert _incidents(db, trip.id) == 0

    done = client.post(f"{ACT}/{action['id']}/confirm", json={"confirm": True}, headers=headers)
    assert done.status_code == 200, done.text
    body = done.json()
    assert body["status"] == "DONE" and body["already_executed"] is False and dict(body["record"])["Nhóm"] == "Hỏng xe"
    # TASK 26 ISSUE-05: no slice of an internal id in what the user sees or hears.
    incident_id = str(db.query(Incident).filter(Incident.trip_id == trip.id).one().id)
    assert incident_id[:8] not in json.dumps(body)
    assert _incidents(db, trip.id) == 1

    again = client.post(f"{ACT}/{action['id']}/confirm", json={"confirm": True}, headers=headers).json()
    assert again["already_executed"] is True and _incidents(db, trip.id) == 1

    log = db.query(AuditLog).filter(AuditLog.action == "ai_action.incident_report", AuditLog.actor_user_id == world["driver"].id).one()
    assert log.changes["action_id"] == action["id"] and log.changes["source"] == "ai_copilot"
    assert log.changes["after"]["category"] == "BREAKDOWN"


def test_only_the_owner_can_confirm_or_cancel(world):
    _, reply = _prepare_incident(world)
    action_id = reply["pending_actions"][0]["id"]
    staff = _h(world["env"]["user"]("STAFF"))
    assert client.post(f"{ACT}/{action_id}/confirm", json={"confirm": True}, headers=staff).status_code == 404
    assert client.post(f"{ACT}/{action_id}/cancel", headers=staff).status_code == 404
    assert client.get(ACT, headers=staff).json()["items"] == []
    assert [a["id"] for a in client.get(ACT, headers=_h(world["driver"])).json()["items"]] == [action_id]
    assert client.post(f"{ACT}/{action_id}/confirm", json={"confirm": True}).status_code == 401


def test_cancelled_and_expired_actions_write_nothing(world, monkeypatch):
    _, reply = _prepare_incident(world)
    headers = _h(world["driver"])
    action_id = reply["pending_actions"][0]["id"]
    assert client.post(f"{ACT}/{action_id}/cancel", headers=headers).json()["status"] == "CANCELLED"
    assert client.post(f"{ACT}/{action_id}/confirm", json={"confirm": True}, headers=headers).status_code == 409

    fake = _use(PlanFake([tools_plan(("report_incident", {**INCIDENT, "description": "Xe chết máy giữa đường"}))]))
    conv_id = reply["conversation_id"]
    again = client.post(ASK, json={"message": "Báo sự cố chết máy", "conversation_id": conv_id}, headers=headers).json()
    second_id = again["pending_actions"][0]["id"]
    now = action_store.now()
    monkeypatch.setattr(action_store, "_clock", lambda: now + 601)
    assert client.post(f"{ACT}/{second_id}/confirm", json={"confirm": True}, headers=headers).status_code == 410
    assert _incidents(world["db"], world["trip"].id) == 0 and fake.kinds() == ["plan"]


def test_driver_cannot_prepare_for_another_drivers_trip(world):
    _use(PlanFake([{"mode": "reply", "reply": "Chào", "tool_calls": []}, tools_plan(("report_incident", {**INCIDENT, "trip_ref": "CH-02"}))]))
    headers = _h(world["driver"])
    first = client.post(ASK, json={"message": "Xin chào"}, headers=headers).json()
    # Even if a code for someone else's trip were in the conversation, the service refuses it.
    conv = conversation_store.get(f"{world['driver'].id}:DRIVER", first["conversation_id"])
    conv.refs.code("trip", world["trip"].id)
    conv.refs.code("trip", world["other_trip"].id)
    body = client.post(ASK, json={"message": "Báo sự cố chuyến CH-02", "conversation_id": first["conversation_id"]}, headers=headers).json()
    assert body["pending_actions"] == [] and body["tool_results"][0]["ok"] is False
    assert "quyền" in body["tool_results"][0]["error"]


def test_confirmation_rechecks_fresh_data(world):
    _, reply = _prepare_incident(world)
    db = world["db"]
    trip = db.get(Trip, world["trip"].id)
    trip.driver_id = db.get(Trip, world["other_trip"].id).driver_id  # reassigned after the preview
    db.commit()
    r = client.post(f"{ACT}/{reply['pending_actions'][0]['id']}/confirm", json={"confirm": True}, headers=_h(world["driver"]))
    assert r.status_code == 403
    assert _incidents(db, world["trip"].id) == 0
    assert not db.query(AuditLog).filter(AuditLog.action == "ai_action.incident_report", AuditLog.actor_user_id == world["driver"].id).count()


def test_maintenance_by_plate_warns_about_trips_and_role_is_rechecked(world):
    db, vehicle = world["db"], world["vehicle"]
    plate = vehicle.license_plate.lower().replace("-", " ")
    args = {"license_plate": plate, "maintenance_type": "Thay dầu", "start_date": DAY.date().isoformat(),
            "end_date": (DAY.date() + timedelta(days=1)).isoformat()}
    fake = _use(PlanFake([tools_plan(("create_maintenance", args)), tools_plan(("create_maintenance", args))]))
    staff_user = world["env"]["user"]("STAFF")
    reply = client.post(ASK, json={"message": f"Lên lịch thay dầu xe {plate}"}, headers=_h(staff_user)).json()
    action = reply["pending_actions"][0]
    assert "1 chuyến" in action["warnings"][0] and "D-08" in action["warnings"][0]
    # Same request again: the same pending action, not a second one.
    again = client.post(ASK, json={"message": f"Lên lịch thay dầu xe {plate}", "conversation_id": reply["conversation_id"]},
                        headers=_h(staff_user)).json()
    assert again["pending_actions"][0]["id"] == action["id"]

    done = client.post(f"{ACT}/{action['id']}/confirm", json={"confirm": True}, headers=_h(staff_user)).json()
    assert done["status"] == "DONE"
    db.expire_all()
    assert db.query(Maintenance).filter(Maintenance.vehicle_id == vehicle.id).count() == 1
    assert db.get(Vehicle, vehicle.id).status == "AVAILABLE"  # status untouched
    assert db.query(AuditLog).filter(AuditLog.action == "ai_action.maintenance_create", AuditLog.actor_user_id == staff_user.id).count() == 1

    # A pending action is refused once the user lost the role.
    _use(PlanFake([tools_plan(("create_maintenance", {**args, "maintenance_type": "Kiểm tra phanh"}))]))
    pending = client.post(ASK, json={"message": "Kiểm tra phanh"}, headers=_h(staff_user)).json()["pending_actions"][0]
    user = db.merge(staff_user)
    user.role = "CUSTOMER"
    db.commit()
    assert client.post(f"{ACT}/{pending['id']}/confirm", json={"confirm": True}, headers=_h(staff_user)).status_code in (403, 404)
    db.expire_all()
    assert db.query(Maintenance).filter(Maintenance.vehicle_id == vehicle.id).count() == 1
    assert fake.kinds() == ["plan", "plan"]


def test_write_tools_are_not_offered_to_customers_and_bad_arguments_fail(world):
    cust = world["env"]["user"]("CUSTOMER")
    fake = _use(PlanFake([tools_plan(("report_incident", INCIDENT))]))
    body = client.post(ASK, json={"message": "Báo sự cố"}, headers=_h(cust)).json()
    assert body["pending_actions"] == [] and "Vai trò" in body["rejected_calls"][0]["reason"]
    assert "report_incident" not in fake.calls[0][1]
    future = (date.today() + timedelta(days=3)).isoformat() + "T08:00:00+07:00"
    _use(PlanFake([tools_plan(("my_trips", {})), tools_plan(("report_incident", {**INCIDENT, "occurred_at": future}))]))
    headers = _h(world["driver"])
    first = client.post(ASK, json={"message": "Chuyến của tôi?"}, headers=headers).json()
    body = client.post(ASK, json={"message": "Báo sự cố ngày mai", "conversation_id": first["conversation_id"]}, headers=headers).json()
    assert body["pending_actions"] == [] and "tương lai" in body["rejected_calls"][0]["reason"]
    assert json.dumps(body, ensure_ascii=False).count("PENDING") == 0
