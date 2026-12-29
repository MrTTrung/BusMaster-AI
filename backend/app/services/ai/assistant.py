"""AI booking assistant (TASK 17).

Flow (ARCHITECTURE.md §6, human approval required by AGENTS.md §5):

1. The LLM turns the operator's Vietnamese request into structured fields.
2. The backend validates those fields and computes vehicle/driver candidates
   from real database data (``availability.check_availability``).
3. The LLM picks one vehicle and one driver *from those candidates only* and
   explains why. Candidates are shown to the LLM as call-local codes (XE-01,
   TX-01), never as database ids (NEW-01, TASK 27); the backend maps the
   chosen codes back and rejects anything that is not one of its candidates.
4. Nothing is written. The operator reviews, edits and confirms; confirmation
   calls the existing /bookings and /trips endpoints.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any, Optional

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.schemas.ai import (
    AIAvailabilityResponse,
    AICustomerDraftResponse,
    AICustomerMatch,
    AIDraftContext,
    AIDriverCandidate,
    AIExcludedResource,
    AIExtractedBooking,
    AIParseResponse,
    AIRecommendation,
    AIScoreComponent,
    AITimeSlot,
    AIVehicleCandidate,
)
from app.services.ai.availability import (
    VN_TZ,
    AvailabilityResult,
    check_availability,
    ensure_aware,
    suggest_time_slots,
)
from app.services.ai.guard import UNTRUSTED_INPUT_RULE, wrap_user_input
from app.services.ai.llm import LLMClient, LLMResult

logger = logging.getLogger(__name__)

WEEKDAYS_VI = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")

# Required to build a booking request; shown to the operator when missing.
REQUIRED_FIELDS = {
    "origin": ("Điểm đón", "Đón khách ở đâu?"),
    "destination": ("Điểm đến", "Đoàn đi đến đâu?"),
    "departure_date": ("Ngày khởi hành", "Khởi hành ngày nào?"),
    "departure_clock": ("Giờ khởi hành", "Khởi hành lúc mấy giờ?"),
    "passenger_count": ("Số khách", "Đoàn có bao nhiêu khách?"),
}
CUSTOMER_MISSING = "Khách hàng (chọn trong danh sách khách hàng)"
SEATS_MISSING = ("Số chỗ xe yêu cầu", "Quý khách cần xe loại bao nhiêu chỗ?")

EXTRACTION_SYSTEM = """Bạn là trợ lý điều hành của một công ty cho thuê xe khách tại Việt Nam.
Nhiệm vụ: đọc yêu cầu của nhân viên điều hành và trích xuất thông tin lập chuyến thành JSON theo schema.
Quy tắc bắt buộc:
- Chỉ dùng thông tin có trong yêu cầu. Không tự bịa địa điểm, ngày giờ, số khách, số điện thoại, tên khách, giá,
  biển số, tài xế hay trạng thái. Trường nào không được nêu thì trả null.
- Mọi ngày giờ là giờ Việt Nam (Asia/Ho_Chi_Minh). departure_date/return_date dạng YYYY-MM-DD,
  departure_time/return_time dạng HH:MM (24 giờ). Quy đổi "hôm nay", "ngày mai", "thứ Bảy này", "7 giờ sáng",
  "8h tối"... dựa trên thời điểm hiện tại được cung cấp. Không đoán giờ nếu yêu cầu không nêu giờ.
  return_date/return_time chỉ điền khi yêu cầu nêu rõ; không suy ra từ ngày khởi hành, quãng đường hay thời lượng.
- passenger_count là số khách. vehicle_capacity chỉ điền khi yêu cầu nêu rõ số chỗ (ví dụ "xe 29 chỗ").
  vehicle_class chỉ điền khi yêu cầu nêu loại xe bằng chữ (ví dụ "limousine", "giường nằm").
- customer_phone chỉ gồm chữ số.
- is_booking_request = false nếu yêu cầu không phải đặt/tạo chuyến xe; khi đó viết clarification bằng tiếng Việt.
- clarification_questions: tối đa 3 câu hỏi ngắn bằng tiếng Việt về thông tin còn thiếu hoặc mơ hồ (có thể rỗng).
- notes: ghi chú ngắn các yêu cầu đặc biệt có trong câu (nếu có), không thêm nội dung mới.
- Nếu có "Bản nháp hiện tại", tin nhắn mới là phần bổ sung hoặc sửa đổi cho bản nháp đó: chỉ trả giá trị cho các
  trường mà tin nhắn mới nêu hoặc sửa; trường không được nhắc tới thì trả null (hệ thống tự giữ giá trị cũ).
  Khi đó is_booking_request = true nếu tin nhắn liên quan tới chuyến đi đang đặt.
""" + UNTRUSTED_INPUT_RULE

_NULLABLE_STRING = {"type": "STRING", "nullable": True}
EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "is_booking_request": {"type": "BOOLEAN"},
        "clarification": _NULLABLE_STRING,
        "clarification_questions": {"type": "ARRAY", "items": {"type": "STRING"}},
        "origin": _NULLABLE_STRING,
        "destination": _NULLABLE_STRING,
        "departure_date": _NULLABLE_STRING,
        "departure_time": _NULLABLE_STRING,
        "return_date": _NULLABLE_STRING,
        "return_time": _NULLABLE_STRING,
        "passenger_count": {"type": "INTEGER", "nullable": True},
        "vehicle_capacity": {"type": "INTEGER", "nullable": True},
        "vehicle_class": _NULLABLE_STRING,
        "customer_name": _NULLABLE_STRING,
        "customer_phone": _NULLABLE_STRING,
        "notes": _NULLABLE_STRING,
    },
    "required": [
        "is_booking_request", "clarification_questions", "origin", "destination",
        "departure_date", "departure_time", "passenger_count",
    ],
}

RECOMMEND_SYSTEM = """Bạn là trợ lý điều hành xe khách. Backend đã lọc sẵn danh sách xe và tài xế hợp lệ
(đủ chỗ, đang sẵn sàng, không trùng giờ, tài xế còn hạn bằng). Hãy chọn đúng 1 xe và 1 tài xế
từ danh sách và giải thích ngắn gọn bằng tiếng Việt (2-4 câu) vì sao phù hợp.
Quy tắc bắt buộc:
- Mỗi xe có mã "ma" dạng XE-01, mỗi tài xế có mã dạng TX-01. Trả về vehicle_id là đúng một mã XE-.. và driver_id là
  đúng một mã TX-.. có trong danh sách. Không bịa mã, biển số hay tên. Danh sách tài xế không có tên: khi giải thích,
  gọi là "tài xế được chọn" và nêu hạng bằng, hạn bằng.
- Chỉ dựa vào dữ liệu được cung cấp (số chỗ so với số khách, cảnh báo đăng kiểm/bảo hiểm, hạn bằng lái).
- Nếu xe có cảnh báo, hãy nêu rõ trong lý do.
- Nếu gio_ve là "chưa xác định": danh sách mới chỉ được kiểm tra tại thời điểm khởi hành. Không đoán giờ về; hãy nêu rõ
  cần bổ sung giờ về trước khi tạo chuyến.
- Đây chỉ là đề xuất; người điều hành sẽ quyết định.
- Mỗi xe có "diem" (0-100) do hệ thống tính; ưu tiên xe điểm cao trừ khi có lý do rõ ràng từ dữ liệu."""

RECOMMEND_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "vehicle_id": {"type": "STRING"},
        "driver_id": {"type": "STRING"},
        "reasoning": {"type": "STRING"},
    },
    "required": ["vehicle_id", "driver_id", "reasoning"],
}

_CLOCK = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")


def _clean_text(value: Any, limit: int = 2000) -> Optional[str]:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned[:limit] or None


def _parse_date(value: Any, label: str, warnings: list[str]) -> Optional[date]:
    text = _clean_text(value, 40)
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        warnings.append(f"{label} không hợp lệ ('{text}'); vui lòng nhập lại.")
        return None


def _parse_clock(value: Any, label: str, warnings: list[str]) -> Optional[time]:
    text = _clean_text(value, 20)
    if not text:
        return None
    match = _CLOCK.match(text)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour, minute)
    warnings.append(f"{label} không hợp lệ ('{text}'); vui lòng nhập lại.")
    return None


def _positive_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and int(value) == value and 0 < value <= 1000:
        return int(value)
    return None


RETURN_DATE_QUESTION = "Quý khách về ngày nào?"
# Staff only: a trip cannot be created without it. Customers may leave it out.
RETURN_MISSING = ("Giờ về (giờ kết thúc dự kiến)", "Chuyến về ngày nào, lúc mấy giờ?")


def _normalize_extraction(
    raw: dict[str, Any], warnings: list[str]
) -> AIExtractedBooking:
    """Validate the model output; compose datetimes in Asia/Ho_Chi_Minh.

    A lone return clock is kept in return_clock and its day is asked for. It is
    never read as the departure day: on a trip of several days that would free
    the vehicle and driver too early.
    """
    phone = _clean_text(raw.get("customer_phone"), 50)
    if phone:
        phone = re.sub(r"\D", "", phone) or None

    dep_date = _parse_date(raw.get("departure_date"), "Ngày khởi hành", warnings)
    dep_clock = _parse_clock(raw.get("departure_time"), "Giờ khởi hành", warnings)
    departure = datetime.combine(dep_date, dep_clock, tzinfo=VN_TZ) if dep_date and dep_clock else None

    ret_date = _parse_date(raw.get("return_date"), "Ngày về", warnings)
    ret_clock = _parse_clock(raw.get("return_time"), "Giờ về", warnings)
    return_at = None
    lone_return_clock = None
    if ret_clock and not ret_date:
        lone_return_clock = ret_clock.strftime("%H:%M")
        warnings.append("Có giờ về nhưng chưa có ngày về; vui lòng cho biết ngày về.")
    if ret_date and ret_clock:
        return_at = datetime.combine(ret_date, ret_clock, tzinfo=VN_TZ)
    elif ret_date and not ret_clock:
        warnings.append("Có ngày về nhưng chưa có giờ về; chưa dùng để kiểm tra lịch.")

    origin = _clean_text(raw.get("origin"))
    capacity = _positive_int(raw.get("vehicle_capacity"))
    extracted = AIExtractedBooking(
        origin=origin,
        pickup_address=origin,
        destination=_clean_text(raw.get("destination")),
        departure_date=dep_date,
        departure_clock=dep_clock.strftime("%H:%M") if dep_clock else None,
        departure_time=departure,
        return_time=return_at,
        return_clock=lone_return_clock,
        passenger_count=_positive_int(raw.get("passenger_count")),
        vehicle_capacity=capacity,
        requested_seat_capacity=capacity,
        vehicle_class=_clean_text(raw.get("vehicle_class"), 100),
        customer_name=_clean_text(raw.get("customer_name"), 255),
        customer_phone=phone,
        notes=_clean_text(raw.get("notes"), 5000),
    )
    if raw.get("passenger_count") is not None and extracted.passenger_count is None:
        warnings.append("Số khách AI đọc được không hợp lệ; vui lòng nhập lại.")
    if departure and return_at and return_at <= departure:
        warnings.append("Giờ về sớm hơn hoặc trùng giờ khởi hành; đã bỏ giờ về, vui lòng kiểm tra lại.")
        extracted.return_time = None
    if departure and departure < datetime.now(VN_TZ):
        warnings.append("Thời gian khởi hành nằm trong quá khứ.")
    if extracted.passenger_count and capacity and capacity < extracted.passenger_count:
        warnings.append(f"Xe {capacity} chỗ không đủ cho {extracted.passenger_count} khách.")
    return extracted


def _clarification_questions(raw: dict[str, Any], extracted: AIExtractedBooking) -> tuple[list[str], list[str]]:
    """Missing-field labels and questions: backend ones first, then up to 3 from the model."""
    missing: list[str] = []
    questions: list[str] = []
    for key, (label, question) in REQUIRED_FIELDS.items():
        if getattr(extracted, key) in (None, ""):
            missing.append(label)
            questions.append(question)
    model_questions = raw.get("clarification_questions")
    if isinstance(model_questions, list):
        for item in model_questions[:3]:
            text = _clean_text(item, 300)
            if text and text not in questions:
                questions.append(text)
    missing.append(CUSTOMER_MISSING)
    return missing, questions


def availability_to_schema(result: AvailabilityResult) -> AIAvailabilityResponse:
    return AIAvailabilityResponse(
        window_start=result.window.start,
        window_end=None if result.window.open_ended else result.window.end,
        required_seats=result.required_seats,
        vehicle_candidates=[
            AIVehicleCandidate(
                **{k: val for k, val in vars(v).items() if k != "score_breakdown"},
                score_breakdown=[AIScoreComponent(**vars(c)) for c in v.score_breakdown],
            )
            for v in result.vehicles
        ],
        driver_candidates=[AIDriverCandidate(**vars(d)) for d in result.drivers],
        excluded_vehicles=[AIExcludedResource(**vars(e)) for e in result.excluded_vehicles],
        excluded_drivers=[AIExcludedResource(**vars(e)) for e in result.excluded_drivers],
        notes=result.notes,
    )


def _match_customers(db: Session, extracted: AIExtractedBooking) -> list[AICustomerMatch]:
    """Read-only lookup so the operator can pick an existing customer."""
    matches: list[AICustomerMatch] = []
    if extracted.customer_phone and len(extracted.customer_phone) >= 9:
        tail = extracted.customer_phone[-9:]
        for customer in db.query(Customer).filter(Customer.phone.like(f"%{tail}")).limit(5):
            matches.append(AICustomerMatch(id=customer.id, full_name=customer.full_name, phone=customer.phone, matched_by="phone"))
    if not matches and extracted.customer_name:
        term = f"%{extracted.customer_name}%"
        for customer in db.query(Customer).filter(or_(Customer.full_name.ilike(term))).limit(5):
            matches.append(AICustomerMatch(id=customer.id, full_name=customer.full_name, phone=customer.phone, matched_by="name"))
    return matches


def _rule_recommendation(result: AvailabilityResult, reason_prefix: str) -> Optional[AIRecommendation]:
    if not result.vehicles or not result.drivers:
        return None
    # Vehicles are already ordered by score (best first); ties keep the
    # earlier rule: fewer warnings, then the smallest adequate vehicle.
    vehicle = min(result.vehicles, key=lambda v: (-v.score, bool(v.warnings), v.seat_capacity))
    driver = result.drivers[0]
    return AIRecommendation(
        vehicle_id=vehicle.id,
        driver_id=driver.id,
        reasoning=(
            f"{reason_prefix} Hệ thống chọn xe {vehicle.license_plate} ({vehicle.seat_capacity} chỗ) "
            f"có điểm phù hợp cao nhất ({vehicle.score}/100), và tài xế {driver.full_name} trong danh sách hợp lệ."
        ),
        source="rule",
    )


# NEW-01 (TASK 27): the provider never sees vehicle or driver UUIDs. Each call
# numbers the candidates it offers (XE-01.., TX-01..) in the order they are
# shown; the numbers carry no information about the real ids. The mapping lives
# only in this function's local variables: it is not sent, logged or returned,
# and a reference is accepted only if it belongs to this call's own list of the
# right kind. Anything else (unknown code, a code of the other kind, a raw UUID)
# falls back to the backend's rule, exactly like an invented id did before.
VEHICLE_REF_PREFIX = "XE"
DRIVER_REF_PREFIX = "TX"
MAX_RECOMMEND_CANDIDATES = 20
_REF_TOKEN = re.compile(rf"\b(?:{VEHICLE_REF_PREFIX}|{DRIVER_REF_PREFIX})-\d{{2}}\b")


@dataclass(frozen=True)
class _CandidateRefs:
    vehicles: dict[str, Any]  # "XE-01" -> VehicleOption
    drivers: dict[str, Any]   # "TX-01" -> DriverOption


def _candidate_refs(result: AvailabilityResult) -> _CandidateRefs:
    return _CandidateRefs(
        vehicles={f"{VEHICLE_REF_PREFIX}-{i:02d}": v for i, v in enumerate(result.vehicles[:MAX_RECOMMEND_CANDIDATES], 1)},
        drivers={f"{DRIVER_REF_PREFIX}-{i:02d}": d for i, d in enumerate(result.drivers[:MAX_RECOMMEND_CANDIDATES], 1)},
    )


def _resolve_ref(value: Any, table: dict[str, Any]) -> Optional[Any]:
    """The candidate a model reference names in this call's table, or None."""
    if not isinstance(value, str):
        return None
    return table.get(value.strip().upper())


def _resolve_refs_in_text(text: str, refs: _CandidateRefs) -> str:
    """Show the operator plates and names instead of the call-local codes."""
    def name(match: re.Match) -> str:
        code = match.group(0)
        if code in refs.vehicles:
            return f"xe {refs.vehicles[code].license_plate}"
        if code in refs.drivers:
            return f"tài xế {refs.drivers[code].full_name}"
        return code
    return _REF_TOKEN.sub(name, text)


def _ai_recommendation(
    llm: LLMClient, extracted: AIExtractedBooking, result: AvailabilityResult
) -> Optional[AIRecommendation]:
    if not result.vehicles or not result.drivers:
        return None
    refs = _candidate_refs(result)
    payload = {
        "yeu_cau": {
            "diem_don": extracted.pickup_address,
            "diem_den": extracted.destination,
            "khoi_hanh": result.window.start.isoformat(),
            "gio_ve": "chưa xác định" if result.window.open_ended else result.window.end.isoformat(),
            "so_khach": extracted.passenger_count,
            "so_cho_toi_thieu": result.required_seats,
        },
        # NEW-01: call-local codes instead of UUIDs (see _candidate_refs).
        "xe_hop_le": [
            {"ma": code, "bien_so": v.license_plate, "loai": v.vehicle_type, "so_cho": v.seat_capacity,
             "canh_bao": v.warnings, "diem": v.score}
            for code, v in refs.vehicles.items()
        ],
        # TASK 23 data minimisation: no driver name goes to the provider; the
        # code, licence class and expiry are enough to choose.
        "tai_xe_hop_le": [
            {"ma": code, "hang_bang": d.license_class, "han_bang": d.license_expiry.isoformat()}
            for code, d in refs.drivers.items()
        ],
    }
    try:
        answer = llm.generate_json(RECOMMEND_SYSTEM, json.dumps(payload, ensure_ascii=False), RECOMMEND_SCHEMA)
    except HTTPException as exc:
        logger.warning("AI recommendation unavailable: %s", exc.detail)
        return _rule_recommendation(result, "AI chưa đưa ra được đề xuất.")

    vehicle = _resolve_ref(answer.data.get("vehicle_id"), refs.vehicles)
    driver = _resolve_ref(answer.data.get("driver_id"), refs.drivers)
    reasoning = _clean_text(answer.data.get("reasoning"), 1500)
    if vehicle is None or driver is None or not reasoning:
        # Backend is the source of truth: never pass on a reference that is not
        # one of this call's candidates, and never fall back to a raw id.
        logger.warning("AI proposed a reference outside the validated candidates; using rule fallback")
        return _rule_recommendation(result, "AI đề xuất phương án không nằm trong danh sách hợp lệ nên đã bị loại.")
    return AIRecommendation(
        vehicle_id=vehicle.id, driver_id=driver.id, reasoning=_resolve_refs_in_text(reasoning, refs), source="ai"
    )


def _no_option_reason(kind: str, excluded: list) -> str:
    """Explain why no vehicle/driver is eligible, from the backend's own reasons."""
    if not excluded:
        return f"Không có {kind} phù hợp: hệ thống chưa có {kind} nào đang hoạt động."
    counts: dict[str, int] = {}
    for item in excluded:
        for reason in item.reasons:
            key = reason.split(",")[0]
            key = re.sub(r"\d{2}/\d{2}/\d{4}", "", key).strip()
            key = re.sub(r"Chỉ có \d+ chỗ, cần \d+", "Không đủ chỗ", key)
            counts[key] = counts.get(key, 0) + 1
    detail = "; ".join(f"{reason} ({count})" for reason, count in counts.items())
    return f"Không có {kind} phù hợp trong {len(excluded)} {kind} đã kiểm tra: {detail}."


# Draft context field -> extraction (model output) field.
_CONTEXT_TO_RAW = {
    "origin": "origin",
    "destination": "destination",
    "departure_date": "departure_date",
    "departure_clock": "departure_time",
    "return_date": "return_date",
    "return_clock": "return_time",
    "passenger_count": "passenger_count",
    "vehicle_capacity": "vehicle_capacity",
    "vehicle_class": "vehicle_class",
    "customer_name": "customer_name",
    "customer_phone": "customer_phone",
    "notes": "notes",
}


def _context_as_raw(previous: AIDraftContext, *, include_customer: bool) -> dict[str, Any]:
    raw: dict[str, Any] = {}
    for ctx_key, raw_key in _CONTEXT_TO_RAW.items():
        if not include_customer and ctx_key in ("customer_name", "customer_phone"):
            continue
        value = getattr(previous, ctx_key)
        if value is None or value == "":
            continue
        raw[raw_key] = value.isoformat() if isinstance(value, date) else value
    return raw


def _merge_previous(raw: dict[str, Any], previous_raw: dict[str, Any]) -> dict[str, Any]:
    """Keep every earlier value the new message did not change (backend-side, not trusted to the model)."""
    merged = dict(raw)
    for key, value in previous_raw.items():
        if merged.get(key) in (None, ""):
            merged[key] = value
    return merged


@dataclass
class _Extraction:
    raw: dict[str, Any]
    extracted: AIExtractedBooking
    warnings: list[str]
    is_booking: bool
    in_conversation: bool
    result: LLMResult


def _extract(
    llm: LLMClient,
    text: str,
    previous: Optional[AIDraftContext],
    *,
    speaker: str,
    include_customer: bool,
) -> _Extraction:
    now = datetime.now(VN_TZ)
    previous_raw = _context_as_raw(previous, include_customer=include_customer) if previous else {}
    parts = [f"Thời điểm hiện tại: {now.isoformat(timespec='minutes')} ({WEEKDAYS_VI[now.weekday()]}, giờ Việt Nam)."]
    if previous_raw:
        # The draft holds text the user typed (addresses, notes): untrusted data too (TASK 23).
        draft_json = json.dumps(previous_raw, ensure_ascii=False)
        parts.append("Bản nháp hiện tại (JSON, người dùng đã xem và có thể đã sửa):\n" + wrap_user_input(draft_json, tag="draft_context"))
    parts.append(f"Tin nhắn mới của {speaker}:\n{wrap_user_input(text)}")
    extraction = llm.generate_json(EXTRACTION_SYSTEM, "\n".join(parts), EXTRACTION_SCHEMA)
    raw = _merge_previous(extraction.data, previous_raw)
    if not include_customer:
        raw["customer_name"] = None
        raw["customer_phone"] = None
    warnings: list[str] = []
    try:
        extracted = _normalize_extraction(raw, warnings)
    except ValidationError as exc:  # defensive: normalisation already type-checks
        raise HTTPException(status_code=502, detail="AI trả về dữ liệu không hợp lệ") from exc
    return _Extraction(
        raw=raw,
        extracted=extracted,
        warnings=warnings,
        is_booking=bool(extraction.data.get("is_booking_request", True)),
        in_conversation=bool(previous_raw),
        result=extraction,
    )


def _preferences(extracted: AIExtractedBooking) -> dict[str, Any]:
    return {"vehicle_class": extracted.vehicle_class, "preferred_capacity": extracted.requested_seat_capacity}


def parse_booking_request(
    db: Session, llm: LLMClient, text: str, previous: Optional[AIDraftContext] = None
) -> AIParseResponse:
    ex = _extract(llm, text, previous, speaker="nhân viên điều hành", include_customer=True)
    extracted, warnings, raw = ex.extracted, ex.warnings, ex.raw
    # In a running conversation an off-topic message must not drop the draft.
    use_draft = ex.is_booking or ex.in_conversation
    missing, questions = _clarification_questions(raw, extracted) if use_draft else ([], [])
    if use_draft and extracted.return_time is None:
        at = len(missing) - 1  # after the required fields, before the customer
        missing.insert(at, RETURN_MISSING[0])
        questions.insert(at, "Chuyến về ngày nào?" if extracted.return_clock else RETURN_MISSING[1])

    availability = None
    recommendation = None
    slots: list[AITimeSlot] = []
    if use_draft and extracted.departure_time and extracted.passenger_count:
        required = max(extracted.passenger_count, extracted.requested_seat_capacity or 0)
        result = check_availability(db, extracted.departure_time, extracted.return_time, required, **_preferences(extracted))
        availability = availability_to_schema(result)
        if not result.vehicles:
            warnings.append(_no_option_reason("xe", result.excluded_vehicles))
        if not result.drivers:
            warnings.append(_no_option_reason("tài xế", result.excluded_drivers))
        if not result.vehicles or not result.drivers:
            slots = [
                AITimeSlot(**vars(s))
                for s in suggest_time_slots(db, extracted.departure_time, extracted.return_time, required, **_preferences(extracted))
            ]
        recommendation = _ai_recommendation(llm, extracted, result)
    elif use_draft:
        warnings.append("Thiếu ngày giờ khởi hành hoặc số khách nên chưa kiểm tra được xe và tài xế.")

    return AIParseResponse(
        input_text=text,
        is_booking_request=ex.is_booking,
        clarification=_clean_text(raw.get("clarification"), 500),
        extracted=extracted,
        missing_fields=missing,
        clarification_questions=questions,
        warnings=warnings,
        availability=availability,
        customer_matches=_match_customers(db, extracted) if use_draft else [],
        recommendation=recommendation,
        alternative_slots=slots,
        model=ex.result.model,
    )


def customer_booking_draft(llm: LLMClient, text: str, previous: Optional[AIDraftContext] = None) -> AICustomerDraftResponse:
    """One customer conversation turn: extraction only, no database reads.

    The booking belongs to the caller's own customer profile, so no customer
    is matched, and fleet availability is not disclosed to customers (D-13).
    """
    ex = _extract(llm, text, previous, speaker="khách hàng", include_customer=False)
    use_draft = ex.is_booking or ex.in_conversation
    missing: list[str] = []
    questions: list[str] = []
    if use_draft:
        missing, questions = _clarification_questions(ex.raw, ex.extracted)
        missing = [m for m in missing if m != CUSTOMER_MISSING]
        # POST /bookings requires a seat capacity; it is asked for, never assumed.
        if ex.extracted.requested_seat_capacity is None:
            missing.append(SEATS_MISSING[0])
            questions.insert(len(missing) - 1, SEATS_MISSING[1])
        if ex.extracted.return_clock and RETURN_DATE_QUESTION not in questions:
            questions.append(RETURN_DATE_QUESTION)
    return AICustomerDraftResponse(
        is_booking_request=ex.is_booking,
        clarification=_clean_text(ex.raw.get("clarification"), 500),
        extracted=ex.extracted,
        missing_fields=missing,
        clarification_questions=questions,
        warnings=ex.warnings,
        model=ex.result.model,
    )
