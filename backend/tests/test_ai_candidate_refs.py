"""NEW-01 (TASK 27): the vehicle/driver recommendation never sends database ids
to the LLM provider.

The backend numbers the candidates of each call (XE-01.., TX-01..), sends only
those codes, and maps the model's answer back through that call's own table.
Every LLM here is a fake (no network, no Gemini); the retry case drives the real
GeminiClient through httpx.MockTransport.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import date, datetime, timedelta

import httpx
from fastapi import HTTPException

from app.services.ai import assistant
from app.services.ai.availability import VN_TZ, AvailabilityResult, DriverOption, Excluded, VehicleOption, Window
from app.services.ai.llm import GeminiClient, LLMResult

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
EXTRACTED = assistant.AIExtractedBooking(passenger_count=20, pickup_address="Thái Nguyên", destination="Hà Nội")


class RecordingLLM:
    """Fake provider: records every (system, prompt, schema) and answers from a script."""

    model = "fake-refs"

    def __init__(self, *answers, error: HTTPException | None = None):
        self.answers = list(answers)
        self.error = error
        self.calls: list[tuple[str, str, dict]] = []

    def generate_json(self, system, prompt, schema):
        self.calls.append((system, prompt, schema))
        if self.error:
            raise self.error
        answer = self.answers.pop(0)
        return LLMResult(answer(prompt) if callable(answer) else answer, self.model)


def _result(n_vehicles: int = 3, n_drivers: int = 2, *, excluded: bool = True) -> AvailabilityResult:
    start = (datetime.now(VN_TZ) + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)  # same window for two calls
    vehicles = []
    for i in range(n_vehicles):
        v = VehicleOption(uuid.uuid4(), f"29B-{i:03d}.{i:02d}", "Xe khách", 29 + i, "AVAILABLE", None, None)
        v.score = 90 - i
        vehicles.append(v)
    drivers = [DriverOption(uuid.uuid4(), f"Tài xế Thật {i}", "E", date(2030, 1, 1 + i), "ACTIVE") for i in range(n_drivers)]
    busy = [Excluded(uuid.uuid4(), "29B-999.99", ["Đã có chuyến hoặc lịch trùng giờ"])] if excluded else []
    return AvailabilityResult(Window.build(start, None), 20, vehicles, drivers, busy, [], [])


def _all_ids(result: AvailabilityResult) -> list[str]:
    return [str(x.id) for x in (*result.vehicles, *result.drivers, *result.excluded_vehicles, *result.excluded_drivers)]


def _offered(prompt: str) -> dict:
    return json.loads(prompt)


def _rule(result: AvailabilityResult) -> assistant.AIRecommendation:
    return assistant._rule_recommendation(result, "x")


# 1. ------------------------------------------------------------------ payload

def test_provider_payload_contains_no_vehicle_or_driver_uuid():
    result = _result(25, 25)  # more than the 20 offered: none of the rest leaks either
    llm = RecordingLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "Phù hợp."})
    assistant._ai_recommendation(llm, EXTRACTED, result)

    system, prompt, schema = llm.calls[0]
    sent = system + prompt + json.dumps(schema, ensure_ascii=False)
    assert not UUID_RE.search(sent)
    for real_id in _all_ids(result):
        assert real_id not in sent and real_id.replace("-", "") not in sent
    offered = _offered(prompt)
    assert [v["ma"] for v in offered["xe_hop_le"]] == [f"XE-{i:02d}" for i in range(1, 21)]
    assert [d["ma"] for d in offered["tai_xe_hop_le"]] == [f"TX-{i:02d}" for i in range(1, 21)]
    assert all("id" not in item for item in offered["xe_hop_le"] + offered["tai_xe_hop_le"])
    # Data minimisation from TASK 23 still holds: no driver name.
    assert "Tài xế Thật" not in prompt


def test_codes_depend_only_on_position_not_on_the_ids():
    a, b = _result(), _result()  # same plates and order, different UUIDs
    ra, rb = assistant._candidate_refs(a), assistant._candidate_refs(b)
    assert list(ra.vehicles) == list(rb.vehicles) and list(ra.drivers) == list(rb.drivers)
    pa = RecordingLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "ok"})
    pb = RecordingLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "ok"})
    assistant._ai_recommendation(pa, EXTRACTED, a)
    assistant._ai_recommendation(pb, EXTRACTED, b)
    assert pa.calls[0][1] == pb.calls[0][1]  # identical prompt: nothing id-derived in it


# 2. ------------------------------------------------------------ valid mapping

def test_valid_codes_map_back_to_the_original_ids():
    result = _result(4, 3)
    llm = RecordingLLM({"vehicle_id": "XE-03", "driver_id": "TX-02", "reasoning": "Chọn XE-03 cùng TX-02."})
    rec = assistant._ai_recommendation(llm, EXTRACTED, result)
    assert rec.source == "ai"
    assert rec.vehicle_id == result.vehicles[2].id and rec.driver_id == result.drivers[1].id
    # The operator sees the plate and the name, not the call-local codes.
    assert "XE-03" not in rec.reasoning and "TX-02" not in rec.reasoning
    assert result.vehicles[2].license_plate in rec.reasoning and result.drivers[1].full_name in rec.reasoning


def test_codes_are_matched_case_and_space_insensitively():
    result = _result()
    llm = RecordingLLM({"vehicle_id": " xe-02 ", "driver_id": "tx-01", "reasoning": "ok"})
    rec = assistant._ai_recommendation(llm, EXTRACTED, result)
    assert rec.source == "ai" and rec.vehicle_id == result.vehicles[1].id and rec.driver_id == result.drivers[0].id


# 3-5. -------------------------------------------------------- rejected answers

def _assert_rejected(result, answer):
    rec = assistant._ai_recommendation(RecordingLLM(answer), EXTRACTED, result)
    rule = _rule(result)
    assert rec.source == "rule"
    assert (rec.vehicle_id, rec.driver_id) == (rule.vehicle_id, rule.driver_id)
    return rec


def test_unknown_codes_are_rejected():
    result = _result(3, 2)
    for vehicle_ref, driver_ref in (("XE-04", "TX-01"), ("XE-01", "TX-03"), ("XE-99", "TX-01"), ("XE-1", "TX-01"),
                                    ("XE-00", "TX-01"), ("", "TX-01"), (None, "TX-01"), (1, "TX-01"),
                                    (["XE-01"], "TX-01"), ("XE-01 TX-01", "TX-01")):
        _assert_rejected(result, {"vehicle_id": vehicle_ref, "driver_id": driver_ref, "reasoning": "x"})


def test_codes_of_the_other_kind_are_rejected():
    result = _result()
    _assert_rejected(result, {"vehicle_id": "TX-01", "driver_id": "TX-01", "reasoning": "x"})
    _assert_rejected(result, {"vehicle_id": "XE-01", "driver_id": "XE-01", "reasoning": "x"})
    _assert_rejected(result, {"vehicle_id": "TX-01", "driver_id": "XE-01", "reasoning": "x"})


def test_a_raw_uuid_is_rejected_without_falling_back_to_it():
    result = _result(3, 2)
    rule = _rule(result)
    # Real ids of candidates that are NOT the rule's pick, so a fallback to the
    # model's id would be visible.
    other_vehicle = next(v for v in result.vehicles if v.id != rule.vehicle_id)
    other_driver = next(d for d in result.drivers if d.id != rule.driver_id)
    for answer in (
        {"vehicle_id": str(other_vehicle.id), "driver_id": "TX-01", "reasoning": "x"},
        {"vehicle_id": "XE-01", "driver_id": str(other_driver.id), "reasoning": "x"},
        {"vehicle_id": str(other_vehicle.id), "driver_id": str(other_driver.id), "reasoning": "x"},
        {"vehicle_id": str(other_vehicle.id).upper(), "driver_id": "TX-01", "reasoning": "x"},
    ):
        _assert_rejected(result, answer)  # the rule's pick, never the id the model sent


def test_a_missing_reasoning_is_still_rejected():
    _assert_rejected(_result(), {"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "   "})


# 6. ------------------------------------------------- existing business checks

def test_resources_outside_the_candidates_cannot_be_chosen():
    """A busy vehicle is excluded by availability; neither its id nor any code reaches it."""
    result = _result(2, 1)
    busy = result.excluded_vehicles[0]
    refs = assistant._candidate_refs(result)
    assert busy.id not in {v.id for v in refs.vehicles.values()}
    _assert_rejected(result, {"vehicle_id": str(busy.id), "driver_id": "TX-01", "reasoning": "x"})
    _assert_rejected(result, {"vehicle_id": "XE-03", "driver_id": "TX-01", "reasoning": "x"})
    # Only the first 20 candidates are offered, so the 21st cannot be named.
    many = _result(21, 1)
    _assert_rejected(many, {"vehicle_id": "XE-21", "driver_id": "TX-01", "reasoning": "x"})


def test_no_candidates_means_no_provider_call():
    result = _result(0, 2)
    llm = RecordingLLM()
    assert assistant._ai_recommendation(llm, EXTRACTED, result) is None and llm.calls == []


# 7. ------------------------------------------------------------------- retry

def test_provider_retry_resends_the_same_codes_and_maps_correctly():
    result = _result(3, 2)
    bodies: list[dict] = []
    answer = {"vehicle_id": "XE-02", "driver_id": "TX-02", "reasoning": "Phù hợp."}

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        if len(bodies) == 1:
            return httpx.Response(503, json={"error": {"status": "UNAVAILABLE"}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(answer)}]},
                                                         "finishReason": "STOP"}]})

    client = GeminiClient("k-not-real", "gemini-test", "https://example.invalid/v1beta", 5,
                          transport=httpx.MockTransport(handler), sleep=lambda _s: None)
    rec = assistant._ai_recommendation(client, EXTRACTED, result)
    assert len(bodies) == 2 and bodies[0] == bodies[1]
    assert not UUID_RE.search(json.dumps(bodies, ensure_ascii=False))
    assert rec.source == "ai" and rec.vehicle_id == result.vehicles[1].id and rec.driver_id == result.drivers[1].id


# 8. --------------------------------------------------------- call isolation

def test_each_call_uses_only_its_own_mapping():
    first, second = _result(3, 2), _result(1, 1)
    rec1 = assistant._ai_recommendation(
        RecordingLLM({"vehicle_id": "XE-03", "driver_id": "TX-02", "reasoning": "ok"}), EXTRACTED, first)
    assert rec1.source == "ai" and rec1.vehicle_id == first.vehicles[2].id
    # The same codes mean nothing in a call that offered fewer candidates...
    _assert_rejected(second, {"vehicle_id": "XE-03", "driver_id": "TX-02", "reasoning": "ok"})
    # ...and XE-01 in the second call is the second call's own vehicle, never the first call's.
    rec2 = assistant._ai_recommendation(
        RecordingLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "ok"}), EXTRACTED, second)
    assert rec2.vehicle_id == second.vehicles[0].id and rec2.vehicle_id not in {v.id for v in first.vehicles}
    # The ids of the first call are not accepted by the second one either.
    _assert_rejected(second, {"vehicle_id": str(first.vehicles[0].id), "driver_id": "TX-01", "reasoning": "ok"})


def test_the_mapping_is_not_kept_in_module_state():
    before = {k: v for k, v in vars(assistant).items() if not k.startswith("__")}
    assistant._ai_recommendation(RecordingLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "ok"}),
                                 EXTRACTED, _result())
    after = {k: v for k, v in vars(assistant).items() if not k.startswith("__")}
    assert before.keys() == after.keys()
    assert all(after[k] is before[k] for k in before)


# 9. ---------------------------------------------------------- logs and errors

def test_provider_failure_and_rejections_leak_no_uuid(caplog):
    result = _result()
    caplog.set_level(logging.DEBUG)
    # Worst case: an upstream error that echoes the whole request back.
    echo = RecordingLLM(error=None)

    def generate_json(system, prompt, schema):
        echo.calls.append((system, prompt, schema))
        raise HTTPException(502, detail="upstream echoed the request: " + prompt)

    echo.generate_json = generate_json
    rec = assistant._ai_recommendation(echo, EXTRACTED, result)
    assert rec.source == "rule"
    # A model that answers with a real id: the rejection log must not echo it.
    leaked = str(result.vehicles[1].id)
    assistant._ai_recommendation(RecordingLLM({"vehicle_id": leaked, "driver_id": "TX-01", "reasoning": leaked}),
                                 EXTRACTED, result)
    logs = caplog.text
    assert "AI recommendation unavailable" in logs and "outside the validated candidates" in logs
    assert not UUID_RE.search(logs)


def test_the_response_carries_real_ids_for_the_frontend_and_no_codes():
    """API contract unchanged: the frontend still gets the database ids."""
    result = _result()
    rec = assistant._ai_recommendation(
        RecordingLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "XE-01 và TX-01 phù hợp."}),
        EXTRACTED, result)
    body = rec.model_dump(mode="json")
    assert body["vehicle_id"] == str(result.vehicles[0].id) and body["driver_id"] == str(result.drivers[0].id)
    assert not re.search(r"\b(XE|TX)-\d{2}\b", json.dumps(body, ensure_ascii=False))
