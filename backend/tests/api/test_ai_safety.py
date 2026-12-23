"""TASK 23 Phase 5 through the real endpoints (test database, fake LLM).

MOCK NOTICE: the LLM is the ScriptedLLM fake from test_ai_smart_booking; no
real provider is called.
"""

from app.core.config import settings
from app.services.ai.guard import ai_ip_limiter
from tests.api.test_ai_smart_booking import ScriptedLLM, _extraction, _h, _use, client, env  # noqa: F401


def test_per_ip_limit_applies_across_accounts(env, monkeypatch):
    fake = _use(ScriptedLLM(_extraction()))
    monkeypatch.setattr(ai_ip_limiter, "max_requests", 2)
    body = {"text": "Thuê xe đi Hà Nội"}
    for _ in range(2):
        assert client.post("/api/v1/ai/parse-booking", json=body, headers=_h(env["user"]("STAFF"))).status_code == 200
    # A third account from the same address is refused before the model is called.
    r = client.post("/api/v1/ai/parse-booking", json=body, headers=_h(env["user"]("STAFF")))
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert len(fake.prompts) == 2


def test_anonymous_requests_do_not_consume_the_ip_limit(env, monkeypatch):
    _use(ScriptedLLM(_extraction()))
    monkeypatch.setattr(ai_ip_limiter, "max_requests", 1)
    for _ in range(3):
        assert client.post("/api/v1/ai/parse-booking", json={"text": "Thuê xe đi Hà Nội"}).status_code == 401
    assert client.post("/api/v1/ai/parse-booking", json={"text": "Thuê xe đi Hà Nội"},
                       headers=_h(env["user"]("STAFF"))).status_code == 200


def test_repeated_identical_request_is_not_billed_twice(env, monkeypatch):
    monkeypatch.setattr(settings, "AI_DEDUP_TTL_SECONDS", 120)
    admin, staff, customer = env["user"]("ADMIN"), env["user"]("STAFF"), env["user"]("CUSTOMER")
    fake = _use(ScriptedLLM(_extraction(), usage={"totalTokenCount": 50}))
    body = {"text": "Thuê xe đi Hà Nội"}

    first = client.post("/api/v1/ai/customer/booking-draft", json=body, headers=_h(customer))
    again = client.post("/api/v1/ai/customer/booking-draft", json=body, headers=_h(customer))
    assert first.status_code == again.status_code == 200 and first.json() == again.json()
    assert len(fake.prompts) == 1

    # Another user with the same text is a separate call.
    assert client.post("/api/v1/ai/parse-booking", json=body, headers=_h(staff)).status_code == 200
    assert len(fake.prompts) == 2

    usage = client.get("/api/v1/ai/usage", headers=_h(admin)).json()
    row = next(x for x in usage["rows"] if x["feature"] == "customer_booking_draft")
    assert row["calls"] == 1 and row["reused_calls"] == 1 and row["total_tokens"] == 50
    assert usage["dedup_ttl_seconds"] == 120 and usage["max_output_tokens"] == settings.AI_MAX_OUTPUT_TOKENS
    assert usage["rate_limit_per_ip"] == settings.AI_MAX_REQUESTS_PER_IP


def test_too_long_draft_is_refused_with_413_and_no_call(env, monkeypatch):
    monkeypatch.setattr(settings, "AI_MAX_PROMPT_CHARS", 3000)
    fake = _use(ScriptedLLM(_extraction()))
    body = {"text": "Bổ sung ghi chú", "previous": {"origin": "Hà Nội", "notes": "x" * 4000}}
    r = client.post("/api/v1/ai/customer/booking-draft", json=body, headers=_h(env["user"]("CUSTOMER")))
    assert r.status_code == 413 and "quá dài" in r.json()["detail"]
    assert fake.prompts == []


def test_driver_role_has_no_ai_access(env):
    _use(ScriptedLLM(_extraction()))
    driver = env["user"]("DRIVER")
    for path in ("/api/v1/ai/parse-booking", "/api/v1/ai/customer/booking-draft"):
        assert client.post(path, json={"text": "Thuê xe đi Hà Nội"}, headers=_h(driver)).status_code == 403
    assert client.get("/api/v1/ai/usage", headers=_h(driver)).status_code == 403
