"""TASK 23 Phase 3: analytics comparison with the previous period (test database).

MOCK NOTICE: the LLM is the ScriptedLLM fake; no provider is called. The
periods are in 2033 with basis "departure" so no other test data falls in them.
"""

from datetime import datetime

from app.services.ai import analytics_assistant
from app.services.ai.availability import VN_TZ
from tests.api.test_ai_smart_booking import ScriptedLLM, _h, _use, client, env  # noqa: F401

ASK = "/api/v1/ai/booking-analytics/ask"
CURRENT = {"date_from": "2033-03-11", "date_to": "2033-03-20", "basis": "departure"}


def _dep(day: int, month: int = 3) -> datetime:
    return datetime(2033, month, day, 8, 0, tzinfo=VN_TZ)


def test_previous_period_comparison_comes_from_real_counts(env):
    cust = env["customer"]()
    for day in (11, 15, 20):
        env["booking"](cust, _dep(day))
    env["booking"](cust, _dep(5), status="CANCELLED")  # previous period: 01–10/03
    env["booking"](cust, _dep(10, 3))
    env["booking"](cust, _dep(21))  # after the current period: not counted
    fake = _use(ScriptedLLM(analytics={
        "answer": "Kỳ này có 3 đơn, kỳ trước 2 đơn, tăng 1 đơn (50%).",
        "answerable": True,
        "cited_metric_keys": ["total_bookings", "prev:total_bookings", "change:total_bookings", "change:total_bookings_percent"],
        "follow_up_questions": [],
    }))
    r = client.post(ASK, headers=_h(env["user"]("STAFF")), json={"question": "So với kỳ trước thế nào?", **CURRENT})
    assert r.status_code == 200, r.text
    body = r.json()
    prev = body["previous_period"]
    assert prev["date_from"] == "2033-03-01" and prev["date_to"] == "2033-03-10" and prev["basis"] == "departure"
    assert prev["total_bookings"] == 2 and prev["total_change"] == 1 and prev["total_percent_change"] == "50.0"
    assert {s["key"]: s["count"] for s in prev["by_status"]} == {"CANCELLED": 1, "PENDING": 1}
    cited = {c["key"]: c["value"] for c in body["cited_metrics"]}
    assert cited == {"total_bookings": "3", "prev:total_bookings": "2", "change:total_bookings": "1",
                     "change:total_bookings_percent": "50"}  # same number formatting as every metric
    assert body["unverified_numbers"] == []
    prompt = fake.prompts[0][1]
    assert "prev:total_bookings" in prompt and "01/03/2033–10/03/2033" in prompt


def test_no_percentage_is_invented_when_the_previous_period_is_empty(env):
    cust = env["customer"]()
    env["booking"](cust, _dep(12))
    _use(ScriptedLLM(analytics={"answer": "Kỳ trước không có đơn.", "answerable": True,
                                "cited_metric_keys": ["change:total_bookings_percent", "prev:total_bookings"], "follow_up_questions": []}))
    r = client.post(ASK, headers=_h(env["user"]("ADMIN")), json={"question": "Tăng bao nhiêu phần trăm?", **CURRENT})
    assert r.status_code == 200
    body = r.json()
    assert body["previous_period"]["total_percent_change"] is None
    assert [c["key"] for c in body["cited_metrics"]] == ["prev:total_bookings"]  # the % key does not exist


def test_revenue_profit_and_pricing_stay_pending():
    system = analytics_assistant.SYSTEM
    assert "P-01" in system and "P-02" in system and "answerable = false" in system
    assert "lợi nhuận" in system
