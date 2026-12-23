"""Copilot orchestrator (TASK 24 phase 6): plan → validate → run → answer.

One user message costs at most two AI calls:
1. plan: the model sees only the tools of the user's role and picks up to
   MAX_TOOL_CALLS of them (or replies / asks a clarifying question);
2. answer: after the backend ran the READ tools, the model writes the reply
   from the coded, minimal results in <data>.

The backend, not the model, decides what runs: unknown tools, tools of
another role, invalid arguments and calls over the limit are rejected and
reported. WRITE tools never run here; they only create a pending action that
the user must confirm (phase 7). The model's text is checked for numbers
that are not in the tool data.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.ai_copilot import (
    CopilotMessage, CopilotRefusal, CopilotReply, CopilotToolResult, PendingActionOut, RejectedToolCall,
)
from app.services.ai.analytics_assistant import unverified_numbers
from app.services.ai.availability import VN_TZ
from app.services.ai.business_decisions import (
    REFUSAL_NO_DATA, REFUSAL_NOT_APPROVED, REFUSAL_PERMISSION, BusinessDecision, detect,
)
from app.services.ai.copilot.conversation import Conversation
from app.services.ai.copilot.tools import REGISTRY, Tool, ToolContext, ToolError, ToolOutput, catalogue
from app.services.ai.guard import UNTRUSTED_INPUT_RULE, wrap_user_input
from app.services.ai.llm import AIProviderError

logger = logging.getLogger(__name__)

MAX_TOOL_CALLS = 3
MAX_ARGUMENT_CHARS = 4000
MAX_DATA_CHARS = 9000
HISTORY_CHARS = 600

ROLE_LABEL = {"ADMIN": "quản trị viên", "STAFF": "nhân viên điều hành", "DRIVER": "tài xế", "CUSTOMER": "khách hàng"}
PAGE_LABEL = {
    "admin/dashboard": "Tổng quan", "admin/bookings": "Quản lý đơn đặt xe", "admin/booking-analytics": "Phân tích đơn",
    "admin/schedule": "Lịch xe", "admin/trips": "Chuyến đi", "admin/vehicles": "Xe và bảo dưỡng", "admin/drivers": "Tài xế",
    "admin/operations": "Vận hành và sự cố", "admin/customers": "Khách hàng", "admin/ai-assistant": "Trợ lý đặt chuyến",
    "admin/ai-operations": "Copilot vận hành", "admin/copilot": "Trợ lý AI", "copilot": "Trợ lý AI", "driver/copilot": "Trợ lý AI",
    "my-bookings": "Đơn của tôi", "book": "Đặt xe", "driver/trips": "Chuyến của tôi", "profile": "Tài khoản",
}

PLAN_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "mode": {"type": "STRING", "enum": ["reply", "clarify", "tools"]},
        "reply": {"type": "STRING"},
        "tool_calls": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"tool": {"type": "STRING"}, "arguments_json": {"type": "STRING"}},
                "required": ["tool", "arguments_json"],
            },
        },
    },
    "required": ["mode", "reply", "tool_calls"],
}

ANSWER_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "follow_up": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["answer", "follow_up"],
}

FORBIDDEN = (
    "huỷ hoặc hủy đơn, xác nhận đơn hay thanh toán, hoàn tiền, phân công hoặc đổi tài xế/xe, sửa lịch đã xác nhận, "
    "đổi vai trò hay quyền, tính giá vé, định nghĩa doanh thu/lợi nhuận"
)


def plan_system(role: str, today: str) -> str:
    return (
        "Bạn là AI Smart Bus Copilot, trợ lý trong hệ thống quản lý nhà xe. Trả lời bằng tiếng Việt, ngắn gọn.\n"
        f"Người dùng là {ROLE_LABEL.get(role, role)}. Hôm nay là {today} (giờ Việt Nam). Tuần bắt đầu từ thứ Hai.\n"
        "Công cụ bạn được phép đề xuất (chỉ dùng đúng tên này, không có công cụ nào khác):\n"
        f"{catalogue(role)}\n"
        "Cách trả lời:\n"
        "- Cần dữ liệu hệ thống: mode=tools, tối đa 3 lời gọi; arguments_json là một JSON object đúng tham số, ví dụ {\"horizon_days\": 7}.\n"
        "- Thiếu thông tin quan trọng (ngày nào, đơn/chuyến nào, xe nào…): mode=clarify, reply là MỘT câu hỏi lại ngắn. Không tự đoán.\n"
        "- Câu hỏi chung không cần dữ liệu: mode=reply.\n"
        f"- Yêu cầu bị cấm hoặc ngoài quyền ({FORBIDDEN}): mode=reply, nói rõ bạn không thực hiện được, gợi ý người có quyền "
        "hoặc trang phù hợp. Không bao giờ nói đã làm.\n"
        "- Công cụ loại WRITE chỉ tạo bản xem trước; người dùng tự bấm Xác nhận. Đừng nói thao tác đã hoàn tất.\n"
        "- Mã DH-xx, CH-xx, TX-xx, XE-xx, TL-xx chỉ dùng khi có trong danh sách tham chiếu; nếu chưa có, dùng công cụ tìm trước "
        "hoặc hỏi lại.\n"
        "- Đổi ngày tương đối ('hôm nay', 'tuần này', 'ngày mai') sang YYYY-MM-DD.\n"
        + UNTRUSTED_INPUT_RULE
    )


ANSWER_SYSTEM = (
    "Bạn là AI Smart Bus Copilot. Viết câu trả lời bằng tiếng Việt, ngắn gọn, dễ đọc (có thể dùng gạch đầu dòng).\n"
    "- Chỉ dùng dữ liệu trong <data>; số liệu phải đúng như dữ liệu. Không suy đoán thêm.\n"
    "- Giữ nguyên các mã DH-xx, CH-xx, TX-xx, XE-xx, TL-xx để người dùng đối chiếu.\n"
    "- Nếu một công cụ báo lỗi, nói rõ phần đó chưa lấy được.\n"
    "- Nếu có thao tác chờ xác nhận, nhắc người dùng xem bản xem trước và tự bấm Xác nhận; không nói đã thực hiện.\n"
    "- Không tự định nghĩa doanh thu, lợi nhuận hay giá vé; không đưa kết luận về các quy tắc chưa được duyệt.\n"
    "- follow_up: tối đa 3 câu hỏi tiếp theo hữu ích, ngắn.\n"
    + UNTRUSTED_INPUT_RULE
)


def _history_block(conv: Conversation) -> str:
    lines = []
    for turn in conv.recent():
        who = "Người dùng" if turn.role == "user" else "Trợ lý"
        text = turn.text if len(turn.text) <= HISTORY_CHARS else turn.text[:HISTORY_CHARS] + "…"
        lines.append(f"{who}: {text}")
    return wrap_user_input("\n".join(lines), tag="history") if lines else "(chưa có)"


def _parse_arguments(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str) or len(raw) > MAX_ARGUMENT_CHARS:
        raise ValueError("tham số quá dài hoặc không phải chuỗi JSON")
    text = raw.strip() or "{}"
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("tham số phải là một JSON object")
    return value


def _validation_text(exc: ValidationError) -> str:
    parts = []
    for err in exc.errors()[:3]:
        loc = ".".join(str(x) for x in err.get("loc", ()) if x != "__root__")
        parts.append(f"{loc}: {err.get('msg')}" if loc else str(err.get("msg")))
    return "; ".join(parts)


def _result(tool: Tool, out: ToolOutput) -> CopilotToolResult:
    from app.schemas.ai_copilot import WritingResponse

    return CopilotToolResult(
        tool=tool.name, kind=tool.kind, ok=True, title=out.title, summary=out.summary,
        columns=out.table.columns if out.table else [], rows=out.table.rows if out.table else [],
        notes=out.notes, link=out.link, draft=WritingResponse(**out.draft) if out.draft else None,
    )


ROLE_REJECTED = "Vai trò của bạn không được dùng công cụ này"
PERMISSION_ANSWER = (
    "Tôi không thực hiện được yêu cầu này: vai trò của bạn không có quyền dùng chức năng cần thiết. "
    "Vui lòng liên hệ quản trị viên hoặc người phụ trách."
)
NO_DATA_ANSWER = "Không có dữ liệu phù hợp với yêu cầu."


def business_reply(conv: Conversation, body: CopilotMessage, decision: BusinessDecision) -> CopilotReply:
    """Fixed answer for a question that depends on an unapproved decision. No AI call."""
    conv.add("user", body.message, now=time.time())
    conv.add("assistant", decision.answer, now=time.time())
    return CopilotReply(
        conversation_id=conv.id, mode="reply", answer=decision.answer, model=None,
        refusal=CopilotRefusal(kind=REFUSAL_NOT_APPROVED, code=decision.code, message=decision.answer),
    )


def _error(tool: Tool, detail: str) -> CopilotToolResult:
    return CopilotToolResult(tool=tool.name, kind=tool.kind, ok=False, title=tool.name, summary="Không thực hiện được", error=detail)


def handle_message(
    db: Session,
    user: User,
    conv: Conversation,
    body: CopilotMessage,
    plan_llm,
    answer_llm,
    writer: Optional[Callable] = None,
    doc_owner: str = "",
    prepare_action: Optional[Callable[[Tool, Any, ToolContext], PendingActionOut]] = None,
    now: Optional[datetime] = None,
) -> CopilotReply:
    role = (user.role or "").upper()
    now = now or datetime.now(timezone.utc)
    if body.page:
        conv.page = body.page.strip("/")
    # TASK 26 (ISSUE-09): checked before any AI call; the endpoint checks too.
    decision = detect(body.message)
    if decision is not None:
        return business_reply(conv, body, decision)
    page_label = PAGE_LABEL.get(conv.page or "", "không rõ")
    known = conv.refs.known_for_prompt()

    plan_prompt = (
        f"Trang người dùng đang mở: {page_label}\n"
        f"Tham chiếu đã có trong cuộc trò chuyện: {'; '.join(known) if known else '(chưa có)'}\n"
        f"Lịch sử gần đây:\n{_history_block(conv)}\n"
        "Tin nhắn mới:\n" + wrap_user_input(body.message)
    )
    plan = plan_llm.generate_json(plan_system(role, now.astimezone(VN_TZ).date().isoformat()), plan_prompt, PLAN_SCHEMA)
    data = plan.data if isinstance(plan.data, dict) else {}
    mode = data.get("mode") if data.get("mode") in ("reply", "clarify", "tools") else None
    reply_text = data.get("reply") if isinstance(data.get("reply"), str) else ""
    calls = data.get("tool_calls") if isinstance(data.get("tool_calls"), list) else []
    if mode is None:
        raise AIProviderError("AI trả về kế hoạch không đúng định dạng")

    ctx = ToolContext(db=db, user=user, refs=conv.refs, now=now, doc_owner=doc_owner, writer=writer)
    results: list[CopilotToolResult] = []
    rejected: list[RejectedToolCall] = []
    pending: list[PendingActionOut] = []
    model_data: list[dict] = []
    seen: set[str] = set()

    for index, call in enumerate(calls if mode == "tools" else []):
        name = str((call or {}).get("tool") or "").strip()[:60] if isinstance(call, dict) else ""
        if index >= MAX_TOOL_CALLS:
            rejected.append(RejectedToolCall(tool=name or "?", reason=f"Vượt quá {MAX_TOOL_CALLS} công cụ mỗi lượt"))
            continue
        tool = REGISTRY.get(name)
        if tool is None:
            rejected.append(RejectedToolCall(tool=name or "?", reason="Công cụ không tồn tại trong danh mục được phép"))
            continue
        if role not in tool.roles:
            logger.warning("Copilot plan named tool %s outside role %s", name, role)
            rejected.append(RejectedToolCall(tool=name, reason=ROLE_REJECTED))
            continue
        try:
            raw_args = _parse_arguments(call.get("arguments_json"))
            args = tool.input_model.model_validate(raw_args)
        except (ValueError, json.JSONDecodeError) as exc:
            text = _validation_text(exc) if isinstance(exc, ValidationError) else str(exc)
            rejected.append(RejectedToolCall(tool=name, reason=f"Tham số không hợp lệ: {text}"))
            continue
        key = name + json.dumps(args.model_dump(mode="json"), sort_keys=True)
        if key in seen:
            continue
        seen.add(key)

        if tool.kind == "WRITE":
            if prepare_action is None:
                rejected.append(RejectedToolCall(tool=name, reason="Thao tác ghi không khả dụng"))
                continue
            try:
                action = prepare_action(tool, args, ctx)
            except ToolError as exc:
                results.append(_error(tool, exc.detail))
                model_data.append({"cong_cu": name, "loi": exc.detail})
                continue
            pending.append(action)
            model_data.append({"cong_cu": name, "cho_xac_nhan": {"tieu_de": action.title, "tac_dong": action.impact}})
            continue

        try:
            out = tool.run(ctx, args)
        except ToolError as exc:
            results.append(_error(tool, exc.detail))
            model_data.append({"cong_cu": name, "loi": exc.detail})
            continue
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else "Không thực hiện được"
            results.append(_error(tool, detail))
            model_data.append({"cong_cu": name, "loi": detail})
            continue
        results.append(_result(tool, out))
        if tool.kind == "READ":
            model_data.append({"cong_cu": name, "tom_tat": out.summary, "du_lieu": out.data, "ghi_chu": out.notes[:3]})

    answer = reply_text.strip()
    follow_up: list[str] = []
    model_name = plan.model
    refusal: Optional[CopilotRefusal] = None
    reads_ok = [d for d in model_data if "du_lieu" in d]
    empty_reads = (
        mode == "tools" and results and not pending and not rejected
        and all(r.ok and r.kind == "READ" and r.columns and not r.rows for r in results)
    )
    if mode == "tools" and not results and not pending and rejected and all(r.reason == ROLE_REJECTED for r in rejected):
        # Backend wording only: the plan's own reply text is not used.
        answer = PERMISSION_ANSWER
        refusal = CopilotRefusal(kind=REFUSAL_PERMISSION, message=answer)
    elif empty_reads:
        # Every lookup ran and found nothing: say so from the tools' own summaries, no answer call.
        answer = NO_DATA_ANSWER + " " + " ".join(r.summary.rstrip(".") + "." for r in results)
        refusal = CopilotRefusal(kind=REFUSAL_NO_DATA, message=answer)
    elif reads_ok:
        payload = json.dumps(model_data, ensure_ascii=False, default=str)
        if len(payload) > MAX_DATA_CHARS:
            payload = payload[:MAX_DATA_CHARS] + "…(đã cắt bớt)"
        answer_prompt = "Câu hỏi:\n" + wrap_user_input(body.message) + "\nKết quả công cụ:\n" + wrap_user_input(payload, tag="data")
        result = answer_llm.generate_json(ANSWER_SYSTEM, answer_prompt, ANSWER_SCHEMA)
        text = result.data.get("answer") if isinstance(result.data, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise AIProviderError("AI trả về câu trả lời không đúng định dạng")
        answer = text.strip()
        if pending:
            answer += ("\n\nThao tác chờ xác nhận: " + "; ".join(p.title for p in pending)
                       + ". Chưa có dữ liệu nào được ghi cho tới khi bạn bấm Xác nhận.")
        follow_up = [f.strip() for f in result.data.get("follow_up") or [] if isinstance(f, str) and f.strip()][:3]
        model_name = result.model
    elif mode == "tools":
        done = [r for r in results if r.ok]
        failed = [r for r in results if not r.ok]
        parts = [answer] if answer else []
        if done:
            parts.append("Đã chuẩn bị: " + "; ".join(r.title for r in done) + ".")
        if failed:
            parts.append("Không thực hiện được: " + "; ".join(r.error or r.title for r in failed))
        if pending:
            parts.append("Đã chuẩn bị thao tác chờ xác nhận: " + "; ".join(p.title for p in pending)
                         + ". Chưa có dữ liệu nào được ghi: vui lòng kiểm tra bản xem trước và tự bấm Xác nhận.")
        if rejected and not done and not failed and not pending:
            parts.append("Yêu cầu không thể thực hiện bằng các công cụ được phép.")
        answer = " ".join(parts).strip()
    if not answer:
        raise AIProviderError("AI trả về câu trả lời rỗng")

    sources = [json.dumps(d, ensure_ascii=False, default=str) for d in model_data] + [body.message] + known
    numbers = unverified_numbers(answer, {}, sources) if model_data else []
    conv.add("user", body.message, now=time.time())
    conv.add("assistant", answer, tools=[r.title for r in results if r.ok], now=time.time())
    return CopilotReply(
        conversation_id=conv.id, mode=mode, answer=answer, tool_results=results, rejected_calls=rejected,
        pending_actions=pending, follow_up=follow_up, unverified_numbers=numbers,
        refs=conv.refs.used_in(answer + " " + " ".join(" ".join(r) for res in results for r in res.rows)),
        model=model_name, refusal=refusal,
    )
