"""TASK 24 phase 8: bounded, isolated conversation memory.

MOCK NOTICE: PlanFake scripts the AI; no real provider is called.
"""

import pytest

from app.core.config import settings
from app.services.ai.copilot.conversation import conversation_store
from tests.api.test_ai_copilot import PlanFake
from tests.api.test_ai_smart_booking import _h, _use, client, env  # noqa: F401

ASK = "/api/v1/ai/copilot/ask"
CONV = "/api/v1/ai/copilot/conversations"


def reply(text="Đã rõ."):
    return {"mode": "reply", "reply": text, "tool_calls": []}


@pytest.fixture(autouse=True)
def _clean():
    conversation_store.clear()
    yield
    conversation_store.clear()


def _talk(user, messages, conv_id=None, page=None):
    for message in messages:
        body = {"message": message, "conversation_id": conv_id}
        if page:
            body["page"] = page
        r = client.post(ASK, json=body, headers=_h(user))
        assert r.status_code == 200, r.text
        conv_id = r.json()["conversation_id"]
    return conv_id


def test_multi_turn_history_can_be_restored(env):
    fake = _use(PlanFake([{"mode": "clarify", "reply": "Bạn muốn xem ngày nào?", "tool_calls": []}, reply("Ngày 10/5 có 2 đơn.")]))
    staff = env["user"]("STAFF")
    conv_id = _talk(staff, ["Có bao nhiêu đơn?", "Ngày 10/5"])
    # The follow-up plan saw the clarifying question and the first message.
    second_prompt = fake.calls[1][2]
    assert "Trợ lý: Bạn muốn xem ngày nào?" in second_prompt and "Người dùng: Có bao nhiêu đơn?" in second_prompt
    detail = client.get(f"{CONV}/{conv_id}", headers=_h(staff)).json()
    assert [t["role"] for t in detail["items"]] == ["user", "assistant", "user", "assistant"]
    assert detail["title"] == "Có bao nhiêu đơn?"
    listed = client.get(CONV, headers=_h(staff)).json()
    assert listed["items"][0]["id"] == conv_id and listed["ttl_seconds"] == settings.AI_CONVERSATION_TTL_SECONDS


def test_conversations_are_isolated_between_accounts_and_roles(env):
    _use(PlanFake([reply()] * 3))
    a, b = env["user"]("STAFF"), env["user"]("STAFF")
    conv_id = _talk(a, ["Bí mật nội bộ của A"])
    assert client.get(f"{CONV}/{conv_id}", headers=_h(b)).status_code == 404
    assert client.get(CONV, headers=_h(b)).json()["items"] == []
    assert client.post(ASK, json={"message": "Tiếp tục", "conversation_id": conv_id}, headers=_h(b)).status_code == 404
    assert client.delete(f"{CONV}/{conv_id}", headers=_h(b)).status_code == 404
    db = env["db"]
    user = db.merge(a)
    user.role = "ADMIN"
    db.commit()
    assert client.get(f"{CONV}/{conv_id}", headers=_h(a)).status_code == 404
    assert client.get(CONV, headers=_h(a)).json()["items"] == []


def test_delete_and_expiry(env, monkeypatch):
    _use(PlanFake([reply()] * 3))
    staff = env["user"]("STAFF")
    conv_id = _talk(staff, ["Xin chào"])
    assert client.delete(f"{CONV}/{conv_id}", headers=_h(staff)).status_code == 204
    assert client.get(f"{CONV}/{conv_id}", headers=_h(staff)).status_code == 404
    assert client.post(ASK, json={"message": "Còn đó không?", "conversation_id": conv_id}, headers=_h(staff)).status_code == 404
    other = _talk(staff, ["Lần nữa"])
    now = conversation_store._clock()
    monkeypatch.setattr(conversation_store, "_clock", lambda: now + settings.AI_CONVERSATION_TTL_SECONDS + 1)
    assert client.get(f"{CONV}/{other}", headers=_h(staff)).status_code == 404


def test_turn_limit_and_context_window(env, monkeypatch):
    monkeypatch.setattr(settings, "AI_CONVERSATION_MAX_TURNS", 2)
    monkeypatch.setattr(settings, "AI_CONVERSATION_CONTEXT_TURNS", 2)
    fake = _use(PlanFake([reply(f"Trả lời {i}") for i in range(4)]))
    staff = env["user"]("STAFF")
    conv_id = _talk(staff, ["Câu một", "Câu hai", "Câu ba", "Câu bốn"])
    detail = client.get(f"{CONV}/{conv_id}", headers=_h(staff)).json()
    assert len(detail["items"]) == 4 and detail["items"][0]["text"] == "Câu ba"
    last_prompt = fake.calls[-1][2]
    assert "Câu ba" in last_prompt and "Câu hai" not in last_prompt and "Câu một" not in last_prompt


def test_per_user_conversation_cap_drops_the_oldest(env, monkeypatch):
    monkeypatch.setattr(settings, "AI_CONVERSATION_MAX_PER_USER", 2)
    _use(PlanFake([reply()] * 3))
    staff = env["user"]("STAFF")
    first = _talk(staff, ["Một"])
    _talk(staff, ["Hai"])
    _talk(staff, ["Ba"])
    ids = [c["id"] for c in client.get(CONV, headers=_h(staff)).json()["items"]]
    assert len(ids) == 2 and first not in ids


def test_page_context_reaches_the_planner_only_as_a_hint(env):
    fake = _use(PlanFake([reply(), reply()]))
    staff = env["user"]("STAFF")
    conv_id = _talk(staff, ["Có gì cần chú ý?"], page="admin/trips")
    assert "Trang người dùng đang mở: Chuyến đi" in fake.calls[0][2]
    _talk(staff, ["Còn gì nữa?"], conv_id=conv_id, page="something-else")
    assert "Trang người dùng đang mở: không rõ" in fake.calls[1][2]


def test_history_stores_text_only(env):
    _use(PlanFake([reply("Chào bạn")]))
    staff = env["user"]("STAFF")
    conv_id = _talk(staff, ["Xin chào"])
    conv = conversation_store.get(f"{staff.id}:STAFF", conv_id)
    assert all(isinstance(t.text, str) for t in conv.turns)
    assert not any(hasattr(t, "audio") for t in conv.turns)
