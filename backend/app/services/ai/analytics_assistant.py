"""AI booking analytics assistant (TASK 20 §9).

Admin UI -> FastAPI -> booking_analytics (fixed aggregations) -> metrics ->
LLM explanation. The model never touches the database and receives only
aggregated numbers: no customer, address, phone, booking or trip id.

Grounding checks on the answer:
- cited metric keys must exist in the metrics sent; unknown keys are dropped,
  and the UI shows the backend's own value for each cited key;
- every number written in the answer is compared with the numbers in the
  data; the ones not found are returned as ``unverified_numbers``.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.schemas.booking_analytics import (
    BookingAnalyticsAnswer,
    BookingAnalyticsQuestion,
    BookingAnalyticsResponse,
    CitedMetric,
)
from app.services.ai.availability import VN_TZ
from app.services.ai.guard import UNTRUSTED_INPUT_RULE, wrap_user_input
from app.services.ai.llm import LLMClient
from app.services.booking_analytics import booking_analytics

SYSTEM = """Bạn là trợ lý phân tích dữ liệu đặt xe cho nhân viên điều hành một công ty xe khách tại Việt Nam.
Bạn chỉ được dùng các số liệu trong JSON "metrics" (key -> {label, value}) do hệ thống cung cấp.
Quy tắc bắt buộc:
- Không bịa, không ước đoán số liệu không có trong metrics. Thiếu dữ liệu thì nói rõ là thiếu và answerable = false.
- Không dự báo tương lai: hệ thống chưa có phương pháp dự báo được duyệt. Nếu được hỏi dự báo, trả lời answerable = false,
  nêu lý do và có thể mô tả số liệu lịch sử có sẵn.
- "Doanh thu", "lợi nhuận" và công thức giá vé chưa có định nghĩa được duyệt (P-01, P-02 đang chờ phê duyệt).
  Nếu được hỏi về doanh thu, lợi nhuận hay cách tính giá: answerable = false, nói rõ định nghĩa đang chờ phê duyệt,
  không tự tính, không gọi bất kỳ số nào là doanh thu hay lợi nhuận. Có thể nêu metric "Tổng giá chốt" đúng nhãn của nó
  (tổng giá đã chốt trên đơn), kèm câu "không phải doanh thu".
- Trạng thái đơn được báo cáo đúng giá trị đang lưu; không tự suy diễn ý nghĩa ngoài tên trạng thái.
- Tiền tệ là VND. Viết số tiền đúng như value (có thể thêm dấu chấm phân cách hàng nghìn).
- Trả lời bằng tiếng Việt, ngắn gọn (tối đa 6 câu). cited_metric_keys: các key trong metrics bạn đã dùng.
- follow_up_questions: tối đa 3 câu hỏi tiếp theo hữu ích, trả lời được bằng các metrics này.
""" + UNTRUSTED_INPUT_RULE

SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "answerable": {"type": "BOOLEAN"},
        "cited_metric_keys": {"type": "ARRAY", "items": {"type": "STRING"}},
        "follow_up_questions": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["answer", "answerable", "cited_metric_keys", "follow_up_questions"],
}

_NUMBER = re.compile(r"\d[\d.,]*\d|\d")


def _fmt(value: Any) -> str:
    if isinstance(value, Decimal):
        return format(value.normalize(), "f") if value == value.to_integral_value() else format(value, "f")
    return str(value)


def build_metrics(a: BookingAnalyticsResponse) -> dict[str, tuple[str, str]]:
    """Flat, aggregated metrics: key -> (label, value). Nothing identifying."""
    m: dict[str, tuple[str, str]] = {
        "period": ("Kỳ báo cáo", f"{a.date_from.isoformat()} đến {a.date_to.isoformat()}"),
        "basis": ("Tính theo", "ngày tạo đơn" if a.basis == "created" else "ngày khởi hành"),
        "total_bookings": ("Tổng số đơn trong kỳ", _fmt(a.total_bookings)),
        "passengers_total": ("Tổng số khách", _fmt(a.passengers_total)),
        "confirmed_price_sum_excluding_cancelled": (
            "Tổng giá chốt (VND), không tính đơn CANCELLED", _fmt(a.confirmed_price_sum_excluding_cancelled)
        ),
        "pending_total": ("Số đơn đang PENDING (hiện tại, mọi kỳ)", _fmt(a.pending_total)),
        "upcoming_without_trip_total": ("Đơn sắp khởi hành chưa có chuyến (hiện tại)", _fmt(a.upcoming_without_trip_total)),
        "trip_conflicts_found": ("Cặp chuyến trùng xe/tài xế (khởi hành trong kỳ, tối đa 10)", _fmt(len(a.trip_conflicts))),
    }
    if a.passengers_avg is not None:
        m["passengers_avg"] = ("Số khách trung bình mỗi đơn", _fmt(a.passengers_avg))
    for item in a.by_status:
        m[f"status:{item.key}"] = (f"Số đơn trạng thái {item.label}", _fmt(item.count))
    for item in a.by_day:
        if item.count:
            m[f"day:{item.date.isoformat()}"] = (f"Số đơn ngày {item.date:%d/%m/%Y}", _fmt(item.count))
    for item in a.by_weekday:
        m[f"weekday:{item.key}"] = (f"Số đơn {item.label}", _fmt(item.count))
    for item in a.by_departure_hour:
        m[f"departure_hour:{item.key}"] = (f"Số đơn khởi hành khung {item.label}", _fmt(item.count))
    for item in a.seat_demand:
        m[f"seats:{item.key}"] = (f"Số đơn yêu cầu xe {item.label}", _fmt(item.count))
    for item in a.vehicle_type_demand:
        m[f"vehicle_type:{item.key}"] = (f"Số chuyến dùng xe {item.label}", _fmt(item.count))
    for p in a.price_by_status:
        m[f"confirmed_sum:{p.status}"] = (f"Tổng giá chốt (VND) đơn {p.status}", _fmt(p.confirmed_sum))
        m[f"confirmed_count:{p.status}"] = (f"Số đơn {p.status} có giá chốt", _fmt(p.confirmed_count))
        m[f"quoted_sum:{p.status}"] = (f"Tổng giá báo (VND) đơn {p.status}", _fmt(p.quoted_sum))
    for f in a.flags:
        m[f"flag:{f.kind}"] = (f.label, _fmt(f.count))
    return m


def _digits(token: str) -> str:
    return token.replace(".", "").replace(",", "").lstrip("0") or "0"


def _known_numbers(metrics: dict[str, tuple[str, str]], extra: list[str]) -> set[str]:
    known: set[str] = set()
    for key, (label, value) in metrics.items():
        for text in (key, label, value):
            for token in _NUMBER.findall(text):
                known.add(_digits(token))
                # Decimal values like 1500000.00 may be written as 1.500.000 or 1500000.
                if "." in token:
                    known.add(_digits(token.split(".")[0]))
    for text in extra:
        for token in _NUMBER.findall(text):
            known.add(_digits(token))
    return known


def unverified_numbers(answer: str, metrics: dict[str, tuple[str, str]], extra: list[str]) -> list[str]:
    known = _known_numbers(metrics, extra)
    found: list[str] = []
    for token in _NUMBER.findall(answer):
        candidates = {_digits(token)}
        # "12,5" / "1.234,5": also accept the integer part.
        for sep in (",", "."):
            if sep in token:
                candidates.add(_digits(token.rsplit(sep, 1)[0]))
        if not candidates & known and token not in found:
            found.append(token)
    return found


def answer_booking_question(db: Session, llm: LLMClient, request: BookingAnalyticsQuestion) -> BookingAnalyticsAnswer:
    analytics = booking_analytics(db, request)
    metrics = build_metrics(analytics)
    today = datetime.now(VN_TZ)
    payload = {
        "hom_nay": today.date().isoformat(),
        "metrics": {key: {"label": label, "value": value} for key, (label, value) in metrics.items()},
        "ghi_chu": analytics.notes,
    }
    prompt = (
        "Dữ liệu (JSON):\n" + json.dumps(payload, ensure_ascii=False)
        + "\nCâu hỏi của nhân viên:\n" + wrap_user_input(request.question)
    )
    result = llm.generate_json(SYSTEM, prompt, SCHEMA)
    data = result.data

    answer = str(data.get("answer") or "").strip()[:3000]
    if not answer:
        answer = "AI không đưa ra được câu trả lời. Vui lòng xem các số liệu bên dưới."
    keys = data.get("cited_metric_keys") if isinstance(data.get("cited_metric_keys"), list) else []
    cited: list[CitedMetric] = []
    for key in keys[:20]:
        if isinstance(key, str) and key in metrics and all(c.key != key for c in cited):
            label, value = metrics[key]
            cited.append(CitedMetric(key=key, label=label, value=value))
    follow = data.get("follow_up_questions") if isinstance(data.get("follow_up_questions"), list) else []
    follow_ups = [str(q).strip()[:200] for q in follow[:3] if isinstance(q, str) and q.strip()]

    return BookingAnalyticsAnswer(
        question=request.question,
        answer=answer,
        answerable=bool(data.get("answerable", False)),
        cited_metrics=cited,
        unverified_numbers=unverified_numbers(answer, metrics, [today.date().isoformat(), request.question]),
        follow_up_questions=follow_ups,
        analytics=analytics,
        model=result.model,
    )
