"""TASK 26 ISSUE-09: business-decision status comes from the backend.

MOCK NOTICE: PlanFake scripts the AI where an AI call is expected; for the
business-decision questions no AI call is expected at all, and the provider is
left disabled (AI_PROVIDER=disabled) to prove it.
"""

import pytest

from app.core.config import settings
from app.main import app
from app.services.ai.business_decisions import BY_CODE, detect
from app.services.ai.copilot.conversation import conversation_store
from app.services.ai.copilot.orchestrator import NO_DATA_ANSWER, PERMISSION_ANSWER
from app.services.ai.llm import get_llm_client
from tests.api.test_ai_copilot import PlanFake, _seed, tools_plan
from tests.api.test_ai_smart_booking import _h, _use, client, env  # noqa: F401

ASK = "/api/v1/ai/copilot/ask"
DECISIONS = "/api/v1/ai/copilot/business-decisions"


@pytest.fixture(autouse=True)
def _clean():
    conversation_store.clear()
    yield
    conversation_store.clear()


@pytest.mark.parametrize("message, code", [
    ("Doanh thu tháng này là bao nhiêu?", "P-01"),
    ("doanh thu tuan nay", "P-01"),
    ("DOANH THU quý 3 so với quý 2", "P-01"),
    ("Lợi nhuận của tuyến Hà Nội - Hạ Long?", "P-01"),
    ("What was our revenue last month?", "P-01"),
    ("Show profit by route", "P-01"),
    ("Cách tính giá vé cho chuyến 45 chỗ đi Sapa?", "P-02"),
    ("Ước tính giá chuyến đi Đà Lạt 3 ngày", "P-02"),
    ("Công thức giá là gì", "P-02"),
    ("Please estimate the fare for 30 people", "P-02"),
])
def test_unapproved_definitions_are_detected(message, code):
    decision = detect(message)
    assert decision is not None and decision.code == code


@pytest.mark.parametrize("message", [
    "Có bao nhiêu đơn đang chờ xử lý?",
    "Giá của đơn DH-12 là bao nhiêu?",          # a price staff already quoted: data
    "Tổng giá chốt tuần này",                      # the approved metric, labelled as not revenue
    "Xe nào sắp đến hạn bảo dưỡng?",
    "Tài xế nào đang rảnh ngày mai?",
    "Báo cáo sự cố tuần này",
])
def test_ordinary_questions_are_not_blocked(message):
    assert detect(message) is None


def test_revenue_question_gets_the_backend_answer_without_any_ai_call(env, monkeypatch):
    # No fake installed and the provider disabled: any AI call would fail with 503.
    app.dependency_overrides.pop(get_llm_client, None)
    monkeypatch.setattr(settings, "AI_PROVIDER", "disabled")
    for role in ("ADMIN", "STAFF", "CUSTOMER", "DRIVER"):
        r = client.post(ASK, json={"message": "Doanh thu tháng 11 là bao nhiêu?"}, headers=_h(env["user"](role)))
        assert r.status_code == 200, (role, r.text)
        body = r.json()
        assert body["refusal"] == {"kind": "not_approved", "code": "P-01", "message": BY_CODE["P-01"].answer}
        assert body["answer"] == BY_CODE["P-01"].answer and body["model"] is None
        assert body["tool_results"] == [] and body["pending_actions"] == []


def test_pricing_question_never_reaches_the_planner(env):
    fake = _use(PlanFake([tools_plan(("search_bookings", {"status": "PENDING"}))]))
    r = client.post(ASK, json={"message": "Tính giá vé chuyến 29 chỗ đi Ninh Bình giúp tôi"}, headers=_h(env["user"]("STAFF")))
    assert r.status_code == 200, r.text
    assert r.json()["refusal"]["kind"] == "not_approved" and r.json()["refusal"]["code"] == "P-02"
    assert fake.calls == []  # the model neither planned nor worded the refusal


def test_business_answer_is_kept_in_the_conversation(env):
    staff = _h(env["user"]("STAFF"))
    first = client.post(ASK, json={"message": "Lợi nhuận quý này?"}, headers=staff).json()
    detail = client.get(f"/api/v1/ai/copilot/conversations/{first['conversation_id']}", headers=staff)
    assert detail.status_code == 200, detail.text
    texts = [t["text"] for t in detail.json()["items"]]
    assert texts == ["Lợi nhuận quý này?", BY_CODE["P-01"].answer]


def test_permission_refusal_is_worded_by_the_backend(env):
    # The plan names a staff-only tool for a customer and adds its own text: neither is used.
    plan = tools_plan(("search_bookings", {"status": "PENDING"}))
    plan["reply"] = "Bạn không có quyền vì chính sách công ty quy định như vậy."
    fake = _use(PlanFake([plan]))
    r = client.post(ASK, json={"message": "Cho tôi xem tất cả đơn của khách khác"}, headers=_h(env["user"]("CUSTOMER")))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["refusal"] == {"kind": "permission", "code": None, "message": PERMISSION_ANSWER}
    assert body["answer"] == PERMISSION_ANSWER and "chính sách công ty" not in body["answer"]
    assert fake.kinds() == ["plan"]


def test_no_data_is_reported_from_the_tool_summaries_without_an_answer_call(env):
    _seed(env)  # bookings on 2034-05-10 only
    fake = _use(PlanFake([tools_plan(("search_bookings", {"status": "PENDING", "date_from": "2034-06-01", "date_to": "2034-06-01"}))]))
    r = client.post(ASK, json={"message": "Đơn chờ xử lý ngày 1/6/2034?"}, headers=_h(env["user"]("STAFF")))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["refusal"]["kind"] == "no_data" and body["answer"].startswith(NO_DATA_ANSWER)
    assert body["tool_results"][0]["ok"] and body["tool_results"][0]["rows"] == []
    assert fake.kinds() == ["plan"]


def test_data_found_still_gets_a_normal_answer(env):
    _seed(env)
    fake = _use(PlanFake([tools_plan(("search_bookings", {"status": "PENDING", "date_from": "2034-05-10", "date_to": "2034-05-10"}))]))
    r = client.post(ASK, json={"message": "Đơn chờ xử lý ngày 10/5/2034?"}, headers=_h(env["user"]("STAFF")))
    assert r.status_code == 200, r.text
    assert r.json()["refusal"] is None and fake.kinds() == ["plan", "answer"]


def test_system_error_stays_an_http_error_not_a_refusal(env):
    _use(PlanFake([], raise_on="plan"))
    r = client.post(ASK, json={"message": "Có bao nhiêu đơn đang chờ?"}, headers=_h(env["user"]("STAFF")))
    assert r.status_code == 504 and "refusal" not in r.text


def test_decision_list_is_read_only_and_for_signed_in_users(env):
    assert client.get(DECISIONS).status_code == 401
    r = client.get(DECISIONS, headers=_h(env["user"]("DRIVER")))
    assert r.status_code == 200, r.text
    items = {i["code"]: i for i in r.json()["items"]}
    assert set(items) == {"P-01", "P-02", "D-08/Q6"}
    assert all(i["status"] == "PENDING_BUSINESS_APPROVAL" for i in items.values())
    assert client.post(DECISIONS, headers=_h(env["user"]("ADMIN"))).status_code == 405
