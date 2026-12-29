"""AI operations copilot (TASK 23 Phase 2).

Admin UI -> FastAPI -> operations_snapshot (fixed read-only queries) ->
LLM explanation. The model never touches the database and has no tool that
writes. Its answer is split into:

- facts: metric keys it cited, returned with the BACKEND's values;
- insights: its reading of the data;
- suggestions: next steps for a person, each with a reason;
- insufficient_data: what the data cannot settle.

Data minimisation: driver names are replaced by aliases (TX-01...) and trips
by aliases (CH-01...) before anything is sent; the backend maps aliases back
for the staff member reading the answer. Incident descriptions, phone
numbers, licence numbers and customer data are never sent.
Every number in the model's text is checked against the data sent; numbers
not found are returned as ``unverified_numbers``.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.schemas.ai_operations import (
    OperationsAnswer,
    OperationsQuestion,
    OperationsSnapshot,
    OpsMetric,
    OpsSuggestion,
)
from app.services.ai.analytics_assistant import unverified_numbers
from app.services.ai.availability import VN_TZ
from app.services.ai.guard import UNTRUSTED_INPUT_RULE, wrap_user_input
from app.services.ai.llm import LLMClient
from app.services.ai.operations import operations_snapshot

SYSTEM = """Bạn là trợ lý vận hành cho nhân viên điều hành một công ty xe khách tại Việt Nam.
Bạn chỉ được dùng dữ liệu trong JSON do hệ thống cung cấp (metrics và các danh sách). Bạn không có công cụ nào để
ghi, sửa, huỷ, xác nhận hay phân công: mọi thay đổi do con người thực hiện trên màn hình nghiệp vụ.
Quy tắc bắt buộc:
- Không bịa, không ước đoán số liệu, biển số, tên, ngày giờ. Thiếu dữ liệu thì ghi vào insufficient_data.
- answer: trả lời trực tiếp, ngắn gọn (tối đa 5 câu), tiếng Việt.
- cited_metric_keys: các key trong metrics mà câu trả lời dựa vào (đây là phần "dữ liệu thực tế").
- insights: nhận định của bạn rút ra từ dữ liệu (tối đa 5 ý), mỗi ý nêu dựa trên số liệu nào.
- suggestions: đề xuất bước tiếp theo cho người điều hành (tối đa 5), mỗi đề xuất có reason dựa trên dữ liệu. Chỉ đề xuất
  việc con người làm qua màn hình hiện có (kiểm tra, mở chuyến để xem xét đổi xe/tài xế, cập nhật hồ sơ, liên hệ khách).
  Không đề xuất huỷ đơn, xác nhận thanh toán, hoàn tiền, đổi vai trò hay cấp quyền.
- insufficient_data: những điều dữ liệu không đủ để kết luận (tối đa 5).
- Các mục "cần kiểm tra" là cảnh báo. Quy tắc chặn khi bảo dưỡng, thời gian nghỉ, giãn cách, điều kiện đủ của xe/tài xế
  chưa được phê duyệt: không khẳng định xe/tài xế "không được phép" chạy, chỉ nói cần kiểm tra.
- Không nói về doanh thu, lợi nhuận hay giá vé: các định nghĩa này đang chờ phê duyệt.
- Tài xế được gọi bằng mã TX-xx, chuyến bằng mã CH-xx; dùng đúng các mã đó, không đoán tên.
- Chuyến có thời điểm kết thúc "chưa xác định" là chuyến thiếu giờ về: xe và tài xế vẫn đang được giữ lịch. Không đoán giờ
  kết thúc hay thời lượng; hãy nói rõ là thiếu dữ liệu và đề nghị bổ sung giờ về cho đơn.
- Nếu câu hỏi không liên quan tới vận hành xe, tài xế, chuyến, đơn, bảo dưỡng hay sự cố: answerable = false.
""" + UNTRUSTED_INPUT_RULE

SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "answerable": {"type": "BOOLEAN"},
        "cited_metric_keys": {"type": "ARRAY", "items": {"type": "STRING"}},
        "insights": {"type": "ARRAY", "items": {"type": "STRING"}},
        "suggestions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"text": {"type": "STRING"}, "reason": {"type": "STRING"}},
                "required": ["text", "reason"],
            },
        },
        "insufficient_data": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["answer", "answerable", "cited_metric_keys", "insights", "suggestions", "insufficient_data"],
}

_ALIAS = re.compile(r"\b(TX|CH)-(\d{2,3})\b")


def _iso(value: datetime) -> str:
    return value.astimezone(VN_TZ).strftime("%Y-%m-%d %H:%M")


def _end(value: Optional[datetime]) -> str:
    """An unknown end is said to be unknown, never replaced by the departure."""
    return _iso(value) if value else "chưa xác định"


def build_payload(snapshot: OperationsSnapshot) -> tuple[dict[str, Any], dict[str, str]]:
    """Payload for the model and alias -> display text for the reader."""
    aliases: dict[str, str] = {}
    driver_alias: dict[str, str] = {}
    trip_alias: dict[str, str] = {}

    def tx(driver_key: str | None, name: str | None) -> str | None:
        if driver_key is None:
            return None
        if driver_key not in driver_alias:
            code = f"TX-{len(driver_alias) + 1:02d}"
            driver_alias[driver_key] = code
            aliases[code] = name or "tài xế (chưa có tên)"
        return driver_alias[driver_key]

    def ch(trip_id: str, departure: datetime, plate: str) -> str:
        if trip_id not in trip_alias:
            code = f"CH-{len(trip_alias) + 1:02d}"
            trip_alias[trip_id] = code
            aliases[code] = f"chuyến {departure.astimezone(VN_TZ):%d/%m %H:%M} (xe {plate})"
        return trip_alias[trip_id]

    payload = {
        "hom_nay": snapshot.generated_at.astimezone(VN_TZ).date().isoformat(),
        "metrics": {m.key: {"label": m.label, "value": m.value} for m in snapshot.metrics},
        "xe_can_kiem_tra": [
            {"bien_so": v.license_plate, "loai": v.vehicle_type, "so_cho": v.seat_capacity, "trang_thai": v.status, "ly_do": v.reasons}
            for v in snapshot.vehicle_issues
        ],
        "bao_duong": [
            {"bien_so": x.license_plate, "loai": x.maintenance_type, "tu": x.start_date.isoformat(), "den": x.end_date.isoformat(),
             "den_han": x.next_due_date.isoformat() if x.next_due_date else None, "tinh_trang": x.state}
            for x in snapshot.maintenance
        ],
        "tai_xe_can_kiem_tra": [
            {"ma": tx(str(d.driver_id), d.full_name), "trang_thai": d.status, "hang_bang": d.license_class,
             "han_bang": d.license_expiry.isoformat(), "so_chuyen_trong_khoang": d.trips_in_window, "ly_do": d.reasons}
            for d in snapshot.driver_issues
        ],
        "chuyen_can_kiem_tra": [
            {"ma": ch(str(t.trip_id), t.departure_time, t.license_plate), "khoi_hanh": _iso(t.departure_time),
             "ket_thuc": _end(t.end_time), "trang_thai": t.trip_status, "bien_so": t.license_plate,
             "ly_do": t.reasons}
            for t in snapshot.trip_issues
        ],
        "xung_dot": [
            {"chuyen_a": ch(str(c.trip_id), c.departure_time, c.license_plate),
             "chuyen_b": ch(str(c.other_trip_id), c.other_departure_time, c.other_license_plate),
             "dung_chung": c.shared, "a_tu": _iso(c.departure_time), "a_den": _end(c.end_time),
             "b_tu": _iso(c.other_departure_time), "b_den": _end(c.other_end_time),
             "xe_a": c.license_plate, "xe_b": c.other_license_plate}
            for c in snapshot.conflicts
        ],
        "su_co": [
            {"loai": i.incident_type, "nhom": i.category, "luc": _iso(i.occurred_at), "bien_so": i.license_plate}
            for i in snapshot.incidents
        ],
        "so_chuyen_theo_xe": [{"bien_so": x.license_plate, "so_chuyen": x.trips_in_window} for x in snapshot.vehicle_load],
        "ghi_chu": snapshot.notes,
    }
    return payload, aliases


def _resolve(text: str, aliases: dict[str, str]) -> str:
    return _ALIAS.sub(lambda m: aliases.get(m.group(0), m.group(0)), text)


def _strings(value: Any, limit: int, size: int) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:size] for v in value[:limit] if isinstance(v, str) and v.strip()]


def answer_operations_question(db: Session, llm: LLMClient, request: OperationsQuestion) -> OperationsAnswer:
    snapshot = operations_snapshot(db, request.horizon_days)
    payload, aliases = build_payload(snapshot)
    payload_json = json.dumps(payload, ensure_ascii=False)
    prompt = (
        "Dữ liệu vận hành (JSON):\n" + wrap_user_input(payload_json, tag="data")
        + "\nCâu hỏi của nhân viên:\n" + wrap_user_input(request.question)
    )
    data = llm.generate_json(SYSTEM, prompt, SCHEMA)
    raw = data.data

    answer = str(raw.get("answer") or "").strip()[:2000] or "AI không đưa ra được câu trả lời. Vui lòng xem số liệu bên dưới."
    insights = _strings(raw.get("insights"), 5, 400)
    insufficient = _strings(raw.get("insufficient_data"), 5, 300)
    suggestions: list[tuple[str, str]] = []
    for item in (raw.get("suggestions") if isinstance(raw.get("suggestions"), list) else [])[:5]:
        if isinstance(item, dict):
            text, reason = str(item.get("text") or "").strip()[:300], str(item.get("reason") or "").strip()[:400]
            if text and reason:  # a suggestion without a reason is dropped
                suggestions.append((text, reason))

    metrics = {m.key: (m.label, m.value) for m in snapshot.metrics}
    facts: list[OpsMetric] = []
    keys = raw.get("cited_metric_keys") if isinstance(raw.get("cited_metric_keys"), list) else []
    for key in keys[:20]:
        if isinstance(key, str) and key in metrics and all(f.key != key for f in facts):
            label, value = metrics[key]
            facts.append(OpsMetric(key=key, label=label, value=value))

    model_text = " ".join([answer, *insights, *insufficient, *(f"{t} {r}" for t, r in suggestions)])
    unverified = unverified_numbers(model_text, metrics, [payload_json, request.question])

    return OperationsAnswer(
        question=request.question,
        answer=_resolve(answer, aliases),
        answerable=bool(raw.get("answerable", False)),
        facts=facts,
        insights=[_resolve(x, aliases) for x in insights],
        suggestions=[OpsSuggestion(text=_resolve(t, aliases), reason=_resolve(r, aliases)) for t, r in suggestions],
        insufficient_data=[_resolve(x, aliases) for x in insufficient],
        unverified_numbers=unverified,
        snapshot=snapshot,
        model=data.model,
    )
