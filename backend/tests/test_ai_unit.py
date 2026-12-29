"""Unit tests for the TASK 17 AI module that need no database.

MOCK NOTICE: every Gemini HTTP call in this file goes to httpx.MockTransport,
and the LLM used by the recommendation tests is an in-test fake. These tests
verify our adapter, parser and guards; they do NOT prove that the real Gemini
API works. Real-Gemini evidence is collected separately with a real key.
"""

import json
import uuid
from datetime import date, datetime, timedelta

import httpx
import pytest
from fastapi import HTTPException

from app.services.ai import assistant
from app.services.ai.availability import (
    VN_TZ,
    AvailabilityResult,
    DriverOption,
    Excluded,
    VehicleOption,
    Window,
    ensure_aware,
)
from app.services.ai.llm import AINotConfiguredError, GeminiClient, LLMResult
from app.services.trip_guard import overlaps

KEY = "test-key-not-real-0123456789"
SCHEMA = {"type": "OBJECT", "properties": {"a": {"type": "STRING"}}}


def _client(handler, sleeps=None) -> GeminiClient:
    return GeminiClient(
        KEY, "gemini-test", "https://example.invalid/v1beta", 5,
        transport=httpx.MockTransport(handler),
        sleep=(sleeps.append if sleeps is not None else (lambda _s: None)),
    )


def _gemini_ok(data: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "candidates": [{"content": {"parts": [{"text": json.dumps(data)}]}, "finishReason": "STOP"}],
            "modelVersion": "gemini-test-001",
            "usageMetadata": {"totalTokenCount": 42},
        },
    )


def _gemini_error(code: int, status: str, message: str = "x") -> httpx.Response:
    return httpx.Response(code, json={"error": {"code": code, "status": status, "message": message}})


# ---- LLM adapter (mock HTTP) ------------------------------------------------

def test_mock_gemini_sends_key_in_header_not_url_and_parses_json():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key"] = request.headers.get("x-goog-api-key")
        seen["body"] = json.loads(request.content)
        return _gemini_ok({"a": "ok"})

    result = _client(handler).generate_json("sys", "prompt", SCHEMA)
    assert result.data == {"a": "ok"}
    assert result.model == "gemini-test-001"
    assert seen["key"] == KEY
    assert KEY not in seen["url"]
    assert seen["url"].endswith("/models/gemini-test:generateContent")
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"
    assert seen["body"]["generationConfig"]["responseSchema"] == SCHEMA


@pytest.mark.parametrize(
    "code,status,message,expected_code,expected_text",
    [
        (400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key.", 502, "AI_API_KEY không hợp lệ"),
        (401, "UNAUTHENTICATED", "Request had invalid authentication credentials", 502, "AI_API_KEY không hợp lệ"),
        (403, "PERMISSION_DENIED", "Method doesn't allow unregistered callers", 502, "AI_API_KEY không hợp lệ"),
        (429, "RESOURCE_EXHAUSTED", "Quota exceeded", 429, "vượt giới hạn"),
        (404, "NOT_FOUND", "models/gemini-test is not found", 502, "không tồn tại"),
        (400, "INVALID_ARGUMENT", "Invalid JSON payload", 502, "HTTP 400"),
    ],
)
def test_mock_gemini_errors_are_classified_without_leaking_key(code, status, message, expected_code, expected_text):
    with pytest.raises(HTTPException) as exc:
        _client(lambda r: _gemini_error(code, status, message)).generate_json("s", "p", SCHEMA)
    assert exc.value.status_code == expected_code
    assert expected_text in exc.value.detail
    assert KEY not in exc.value.detail


def test_mock_gemini_retries_once_on_503_then_succeeds():
    calls, sleeps = [], []

    def handler(request):
        calls.append(1)
        return _gemini_error(503, "UNAVAILABLE", "overloaded") if len(calls) == 1 else _gemini_ok({"a": "ok"})

    assert _client(handler, sleeps).generate_json("s", "p", SCHEMA).data == {"a": "ok"}
    assert len(calls) == 2 and len(sleeps) == 1


def test_mock_gemini_503_twice_is_503_and_429_is_not_retried():
    calls = []

    def unavailable(request):
        calls.append(1)
        return _gemini_error(503, "UNAVAILABLE", "overloaded")

    with pytest.raises(HTTPException) as exc:
        _client(unavailable).generate_json("s", "p", SCHEMA)
    assert exc.value.status_code == 503 and len(calls) == 2

    calls.clear()

    def limited(request):
        calls.append(1)
        return _gemini_error(429, "RESOURCE_EXHAUSTED", "quota")

    with pytest.raises(HTTPException):
        _client(limited).generate_json("s", "p", SCHEMA)
    assert len(calls) == 1


def test_mock_gemini_timeout_maps_to_504():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(HTTPException) as exc:
        _client(handler).generate_json("s", "p", SCHEMA)
    assert exc.value.status_code == 504


def test_mock_gemini_non_json_and_blocked_are_errors():
    with pytest.raises(HTTPException):
        _client(lambda r: httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "not json"}]}}]})).generate_json("s", "p", SCHEMA)
    with pytest.raises(HTTPException):
        _client(lambda r: httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}})).generate_json("s", "p", SCHEMA)


def test_missing_key_is_503_not_fake_output():
    with pytest.raises(AINotConfiguredError) as exc:
        GeminiClient("", "m", "https://example.invalid", 5)
    assert exc.value.status_code == 503


# ---- Availability helpers ---------------------------------------------------

def test_overlap_rules():
    t = datetime(2026, 12, 16, 7, tzinfo=VN_TZ)
    h = timedelta(hours=1)
    assert overlaps(t, t + 10 * h, t + 5 * h, t + 12 * h)
    assert overlaps(t, t, t - h, t + h)  # point window inside a trip
    assert not overlaps(t, t + h, t + h, t + 2 * h)  # touching is allowed (no buffer, approved 2026-12-29)
    assert overlaps(t, t + h, t + h - timedelta(seconds=1), t + 2 * h)
    assert not overlaps(t, t + h, t + 2 * h, t + 3 * h)


def test_naive_times_are_vietnam_time():
    naive = datetime(2026, 12, 16, 7, 0)
    assert ensure_aware(naive).utcoffset() == timedelta(hours=7)
    window = Window.build(naive, None)
    assert window.open_ended and window.start == window.end


# ---- Parser / validation ----------------------------------------------------

def _tomorrow() -> date:
    return (datetime.now(VN_TZ) + timedelta(days=1)).date()


def test_parser_composes_vietnam_datetime_and_aliases():
    warnings: list[str] = []
    day = _tomorrow()
    out = assistant._normalize_extraction(
        {
            "origin": "  Thái Nguyên ",
            "destination": "Hà Nội",
            "departure_date": day.isoformat(),
            "departure_time": "07:00",
            "passenger_count": 25,
            "vehicle_capacity": 29,
            "vehicle_class": "Xe khách",
            "customer_phone": "0912 345 678",
        },
        warnings,
    )
    assert out.origin == out.pickup_address == "Thái Nguyên"
    assert out.departure_date == day and out.departure_clock == "07:00"
    assert out.departure_time == datetime(day.year, day.month, day.day, 7, 0, tzinfo=VN_TZ)
    assert out.departure_time.utcoffset() == timedelta(hours=7)
    assert out.vehicle_capacity == out.requested_seat_capacity == 29
    assert out.customer_phone == "0912345678"
    assert warnings == []


@pytest.mark.parametrize(
    "date_value,time_value,expected_warning",
    [
        ("2026-02-30", "07:00", "Ngày khởi hành không hợp lệ"),
        ("16/12/2026", "07:00", "Ngày khởi hành không hợp lệ"),
        (None, "25:00", "Giờ khởi hành không hợp lệ"),
        (None, "7 giờ sáng", "Giờ khởi hành không hợp lệ"),
    ],
)
def test_parser_rejects_invalid_date_or_time(date_value, time_value, expected_warning):
    warnings: list[str] = []
    raw = {"departure_date": date_value or _tomorrow().isoformat(), "departure_time": time_value}
    out = assistant._normalize_extraction(raw, warnings)
    assert out.departure_time is None
    assert any(expected_warning in w for w in warnings)


def test_parser_return_time_only_means_same_day_with_warning():
    warnings: list[str] = []
    day = _tomorrow()
    out = assistant._normalize_extraction(
        {"departure_date": day.isoformat(), "departure_time": "06:00", "return_time": "20:00"}, warnings
    )
    assert out.return_time == datetime(day.year, day.month, day.day, 20, 0, tzinfo=VN_TZ)
    assert any("về trong ngày khởi hành" in w for w in warnings)


def test_parser_drops_return_before_departure_and_flags_past_and_capacity():
    warnings: list[str] = []
    out = assistant._normalize_extraction(
        {
            "departure_date": "2020-01-01", "departure_time": "10:00",
            "return_date": "2020-01-01", "return_time": "08:00",
            "passenger_count": 40, "vehicle_capacity": 29,
        },
        warnings,
    )
    assert out.return_time is None
    assert any("Giờ về sớm hơn" in w for w in warnings)
    assert any("quá khứ" in w for w in warnings)
    assert any("Xe 29 chỗ không đủ cho 40 khách" in w for w in warnings)


def test_parser_rejects_bad_numbers():
    warnings: list[str] = []
    out = assistant._normalize_extraction({"passenger_count": -3, "vehicle_capacity": True}, warnings)
    assert out.passenger_count is None and out.vehicle_capacity is None
    assert any("Số khách" in w for w in warnings)


def test_missing_fields_and_clarification_questions():
    extracted = assistant._normalize_extraction({"destination": "Hà Nội", "passenger_count": 25}, [])
    missing, questions = assistant._clarification_questions(
        {"clarification_questions": ["Đi một chiều hay khứ hồi?", "  ", "Khởi hành ngày nào?"]}, extracted
    )
    assert missing[:3] == ["Điểm đón", "Ngày khởi hành", "Giờ khởi hành"]
    assert missing[-1].startswith("Khách hàng")
    assert questions == ["Đón khách ở đâu?", "Khởi hành ngày nào?", "Khởi hành lúc mấy giờ?", "Đi một chiều hay khứ hồi?"]


def test_no_option_reason_summarises_backend_reasons():
    excluded = [
        Excluded(uuid.uuid4(), "A", ["Chỉ có 16 chỗ, cần 25"]),
        Excluded(uuid.uuid4(), "B", ["Chỉ có 16 chỗ, cần 25", "Đã có chuyến hoặc lịch trùng giờ"]),
        Excluded(uuid.uuid4(), "C", ["Trạng thái xe là MAINTENANCE"]),
    ]
    text = assistant._no_option_reason("xe", excluded)
    assert "3 xe" in text and "Chỉ có 16 chỗ (2)" in text and "trùng giờ (1)" in text and "MAINTENANCE (1)" in text
    assert "chưa có tài xế" in assistant._no_option_reason("tài xế", [])


# ---- Recommendation guard (fake LLM) ----------------------------------------

class FakeLLM:
    """MOCK LLM used only in tests."""

    model = "fake"

    def __init__(self, data=None, error: HTTPException | None = None):
        self.data, self.error = data, error

    def generate_json(self, system, prompt, schema):
        if self.error:
            raise self.error
        return LLMResult(data=self.data, model=self.model)


def _availability() -> AvailabilityResult:
    start = datetime.now(VN_TZ) + timedelta(days=1)
    vehicles = [
        VehicleOption(uuid.uuid4(), "29B-000.45", "Xe khách", 45, "AVAILABLE", None, None),
        VehicleOption(uuid.uuid4(), "29B-000.29", "Xe khách", 29, "AVAILABLE", None, None),
    ]
    drivers = [DriverOption(uuid.uuid4(), "Tài xế A", "E", date(2030, 1, 1), "ACTIVE")]
    return AvailabilityResult(Window.build(start, None), 25, vehicles, drivers, [], [], [])


def test_mock_ai_recommendation_accepts_valid_candidate():
    result = _availability()
    # NEW-01: the model answers with the call-local codes it was shown, not ids.
    llm = FakeLLM({"vehicle_id": "XE-01", "driver_id": "TX-01", "reasoning": "Phù hợp."})
    rec = assistant._ai_recommendation(llm, assistant.AIExtractedBooking(passenger_count=25), result)
    assert rec.source == "ai" and rec.vehicle_id == result.vehicles[0].id and rec.driver_id == result.drivers[0].id


def test_mock_ai_recommendation_rejects_invented_id():
    result = _availability()
    llm = FakeLLM({"vehicle_id": "XE-99", "driver_id": "TX-01", "reasoning": "x"})
    rec = assistant._ai_recommendation(llm, assistant.AIExtractedBooking(passenger_count=25), result)
    assert rec.source == "rule"
    assert rec.vehicle_id == result.vehicles[1].id  # smallest adequate vehicle (29 seats)


def test_mock_ai_recommendation_falls_back_when_provider_fails():
    result = _availability()
    rec = assistant._ai_recommendation(FakeLLM(error=HTTPException(502, "down")), assistant.AIExtractedBooking(), result)
    assert rec.source == "rule"


def test_no_recommendation_without_candidates():
    result = _availability()
    result.drivers = []
    assert assistant._ai_recommendation(FakeLLM({}), assistant.AIExtractedBooking(), result) is None



def test_request_has_no_sampling_parameters():
    """TASK 26: temperature/topP/topK are not sent (ignored by current Gemini models,
    may be rejected later); the model in the URL is the configured one only."""
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return _gemini_ok({"a": "ok"})

    _client(handler).generate_json("sys", "prompt", SCHEMA)
    assert not {"temperature", "topP", "topK"} & set(seen["body"]["generationConfig"])
    assert seen["url"].endswith("/models/gemini-test:generateContent")
