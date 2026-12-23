"""TASK 23 Phase 4: scheduling report with rule-based alternatives (test database).

No LLM is involved. The data problems come from the ``ops`` fixture of
test_ai_operations (rows inserted with the ORM, bypassing trip_guard).
"""

import re

from app.services.ai import scheduling
from app.services.ai.availability import AvailabilityResult, Window, check_availability
from tests.api.test_ai_operations import _counts, ops  # noqa: F401
from tests.api.test_ai_smart_booking import _h, client, env  # noqa: F401

REPORT = "/api/v1/ai/scheduling/report"


def test_report_lists_conflicts_and_inactive_resources_with_valid_alternatives(env, ops):
    env["vehicle"](seats=45)  # a free vehicle and a free driver for t2's window
    env["driver"]()
    staff = env["user"]("STAFF")
    before = _counts(env["db"])
    r = client.get(REPORT, params={"horizon_days": 7}, headers=_h(staff))
    assert r.status_code == 200, r.text
    body = r.json()
    assert _counts(env["db"]) == before  # applies nothing
    assert body["requires_human_action"] is True and any("không tự đổi" in n for n in body["notes"])

    # The conflict: alternatives are computed for the trip that departs later (t2).
    item = next(i for i in body["items"] if i["kind"] == "conflict"
                and {i["conflict"]["trip_id"], i["conflict"]["other_trip_id"]} == {str(ops["t1"].id), str(ops["t2"].id)})
    res = item["resolution"]
    assert res["trip_id"] == str(ops["t2"].id) and res["replace"] == "vehicle+driver"
    assert any("Trùng xe" in x for x in item["reasons"]) and any("Trùng tài xế" in x for x in item["reasons"])
    # TASK 26 ISSUE-05: the other trip is named by its departure time, never by a slice of its id.
    # Driver names and plates are shown by design, and the fixture builds them from random
    # 8-hex tokens: "Pytest SB Driver 59798347" looked like an id slice about 2% of the time
    # (TASK 27 Phase 7). Those known names are removed before the generic id-slice search,
    # and every real id of the scenario is also searched for directly, 8 characters at a time.
    t1_id = str(ops["t1"].id)
    scenario_ids = [str(o.id).replace("-", "") for o in (ops["t1"], ops["t2"], ops["t3"], ops["v_ok"], ops["v_maint"],
                                                            ops["v_expired"], ops["d1"], ops["d2"])]
    shown_names = {d.user.full_name for d in (ops["d1"], ops["d2"])} | {
        v.license_plate for v in (ops["v_ok"], ops["v_maint"], ops["v_expired"])}
    for reason in item["reasons"]:
        assert t1_id[:8] not in reason, reason
        scrubbed = reason
        for name in shown_names:
            scrubbed = scrubbed.replace(name, "")
        assert not re.search(r"\b[0-9a-f]{8}\b", scrubbed), reason
        compact = scrubbed.lower().replace("-", "")  # also catches a slice that spans a hyphen
        assert not any(real[i:i + 8] in compact for real in scenario_ids for i in range(len(real) - 7)), reason
        assert "chuyến xe liên quan khởi hành" in reason

    # Every alternative is one the availability rule accepts for that trip's own window.
    b2 = ops["t2"].booking
    allowed = check_availability(env["db"], b2.departure_time, b2.return_time, res["required_seats"])
    allowed_v, allowed_d = {str(v.id) for v in allowed.vehicles}, {str(d.id) for d in allowed.drivers}
    assert res["vehicle_alternatives"] and res["driver_alternatives"]
    for alt in res["vehicle_alternatives"]:
        assert alt["vehicle_id"] in allowed_v and alt["seat_capacity"] >= res["required_seats"] and alt["reason"]
        assert alt["vehicle_id"] not in {str(ops["v_ok"].id), str(ops["v_maint"].id)}
    for alt in res["driver_alternatives"]:
        assert alt["driver_id"] in allowed_d and "ACTIVE" in alt["reason"]
        assert alt["driver_id"] not in {str(ops["d1"].id), str(ops["d2"].id)}
    assert len(res["vehicle_alternatives"]) <= scheduling.MAX_ALTERNATIVES

    # The trip with a MAINTENANCE vehicle and an INACTIVE driver.
    status_item = next(i for i in body["items"] if i["kind"] == "resource_status" and i["resolution"]["trip_id"] == str(ops["t3"].id))
    assert status_item["conflict"] is None and status_item["resolution"]["replace"] == "vehicle+driver"
    assert any("MAINTENANCE" in x for x in status_item["reasons"]) and any("INACTIVE" in x for x in status_item["reasons"])


def test_report_rbac_and_validation(env):
    assert client.get(REPORT).status_code == 401
    for role in ("DRIVER", "CUSTOMER"):
        assert client.get(REPORT, headers=_h(env["user"](role))).status_code == 403
    assert client.get(REPORT, headers=_h(env["user"]("ADMIN"))).status_code == 200
    staff = env["user"]("STAFF")
    for bad in (0, 32, "x"):
        assert client.get(REPORT, params={"horizon_days": bad}, headers=_h(staff)).status_code == 422


def test_no_alternative_is_explained_not_invented(env, ops, monkeypatch):
    def nothing_free(db, departure, ret, required, **kw):
        return AvailabilityResult(Window.build(departure, ret), required, [], [], [], [], [])

    monkeypatch.setattr(scheduling, "check_availability", nothing_free)
    res = scheduling._resolution(env["db"], ops["t2"], "vehicle+driver")
    assert res.vehicle_alternatives == [] and res.driver_alternatives == []
    assert any("Không có xe phù hợp" in n for n in res.notes) and any("Không có tài xế phù hợp" in n for n in res.notes)
