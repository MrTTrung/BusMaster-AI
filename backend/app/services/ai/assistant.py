"""AI booking assistant (TASK 17).

Flow (ARCHITECTURE.md §6, human approval required by AGENTS.md §5):

1. The LLM turns the operator's Vietnamese request into structured fields.
2. The backend validates those fields and computes vehicle/driver candidates
   from real database data (``availability.check_availability``).
3. The LLM picks one vehicle and one driver *from those candidates only* and
   explains why. The backend rejects any id that is not a candidate.
4. Nothing is written. The operator reviews, edits and confirms; confirmation
   calls the existing /bookings and /trips endpoints.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, time
from typing import Any, Optional

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.schemas.ai import (
    AIAvailabilityResponse,
    AICustomerMatch,
    AIDriverCandidate,
    AIExcludedResource,
    AIExtractedBooking,
    AIParseResponse,
    AIRecommendation,
    AIVehicleCandidate,
)
from app.services.ai.availability import (
    VN_TZ,
    AvailabilityResult,
    check_availability,
    ensure_aware,
)
from app.services.ai.llm import LLMClient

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

EXTRACTION_SYSTEM = """Bạn là trợ lý điều hành của một công ty cho thuê xe khách tại Việt Nam.
Nhiệm vụ: đọc yêu cầu của nhân viên điều hành và trích xuất thông tin lập chuyến thành JSON theo schema.
Quy tắc bắt buộc:
- Chỉ dùng thông tin có trong yêu cầu. Không tự bịa địa điểm, ngày giờ, số khách, số điện thoại, tên khách, giá,
  biển số, tài xế hay trạng thái. Trường nào không được nêu thì trả null.
- Mọi ngày giờ là giờ Việt Nam (Asia/Ho_Chi_Minh). departure_date/return_date dạng YYYY-MM-DD,
  departure_time/return_time dạng HH:MM (24 giờ). Quy đổi "hôm nay", "ngày mai", "thứ Bảy này", "7 giờ sáng",
  "8h tối"... dựa trên thời điểm hiện tại được cung cấp. Không đoán giờ nếu yêu cầu không nêu giờ.
- passenger_count là số khách. vehicle_capacity chỉ điền khi yêu cầu nêu rõ số chỗ (ví dụ "xe 29 chỗ").
  vehicle_class chỉ điền khi yêu cầu nêu loại xe bằng chữ (ví dụ "limousine", "giường nằm").
- customer_phone chỉ gồm chữ số.
- is_booking_request = false nếu yêu cầu không phải đặt/tạo chuyến xe; khi đó viết clarification bằng tiếng Việt.
- clarification_questions: tối đa 3 câu hỏi ngắn bằng tiếng Việt về thông tin còn thiếu hoặc mơ hồ (có thể rỗng).
- notes: ghi chú ngắn các yêu cầu đặc biệt có trong câu (nếu có), không thêm nội dung mới."""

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
- Chỉ dùng id có trong danh sách. Không bịa id, biển số hay tên.
- Chỉ dựa vào dữ liệu được cung cấp (số chỗ so với số khách, cảnh báo đăng kiểm/bảo hiểm, hạn bằng lái).
- Nếu xe có cảnh báo, hãy nêu rõ trong lý do.
- Đây chỉ là đề xuất; người điều hành sẽ quyết định."""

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


def _normalize_extraction(raw: dict[str, Any], warnings: list[str]) -> AIExtractedBooking:
    """Validate the model output; compose datetimes in Asia/Ho_Chi_Minh."""
    phone = _clean_text(raw.get("customer_phone"), 50)
    if phone:
        phone = re.sub(r"\D", "", phone) or None

    dep_date = _parse_date(raw.get("departure_date"), "Ngày khởi hành", warnings)
    dep_clock = _parse_clock(raw.get("departure_time"), "Giờ khởi hành", warnings)
    departure = datetime.combine(dep_date, dep_clock, tzinfo=VN_TZ) if dep_date and dep_clock else None

    ret_date = _parse_date(raw.get("return_date"), "Ngày về", warnings)
    ret_clock = _parse_clock(raw.get("return_time"), "Giờ về", warnings)
    return_at = None
    if ret_clock and not ret_date and dep_date:
        ret_date = dep_date
        warnings.append("Yêu cầu chỉ nêu giờ về; hệ thống hiểu là về trong ngày khởi hành, vui lòng kiểm tra.")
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
    if departure and return_at and return_at < departure:
        warnings.append("Giờ về sớm hơn giờ khởi hành; đã bỏ giờ về, vui lòng kiểm tra lại.")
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
        window_end=result.window.end,
        required_seats=result.required_seats,
        vehicle_candidates=[AIVehicleCandidate(**vars(v)) for v in result.vehicles],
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
    vehicle = min(result.vehicles, key=lambda v: (bool(v.warnings), v.seat_capacity))
    driver = result.drivers[0]
    return AIRecommendation(
        vehicle_id=vehicle.id,
        driver_id=driver.id,
        reasoning=(
            f"{reason_prefix} Hệ thống chọn xe {vehicle.license_plate} ({vehicle.seat_capacity} chỗ) "
            f"là xe nhỏ nhất đủ chỗ, và tài xế {driver.full_name} trong danh sách hợp lệ."
        ),
        source="rule",
    )


def _ai_recommendation(
    llm: LLMClient, extracted: AIExtractedBooking, result: AvailabilityResult
) -> Optional[AIRecommendation]:
    if not result.vehicles or not result.drivers:
        return None
    payload = {
        "yeu_cau": {
            "diem_don": extracted.pickup_address,
            "diem_den": extracted.destination,
            "khoi_hanh": result.window.start.isoformat(),
            "gio_ve": None if result.window.open_ended else result.window.end.isoformat(),
            "so_khach": extracted.passenger_count,
            "so_cho_toi_thieu": result.required_seats,
        },
        "xe_hop_le": [
            {"id": str(v.id), "bien_so": v.license_plate, "loai": v.vehicle_type, "so_cho": v.seat_capacity, "canh_bao": v.warnings}
            for v in result.vehicles[:20]
        ],
        "tai_xe_hop_le": [
            {"id": str(d.id), "ten": d.full_name, "hang_bang": d.license_class, "han_bang": d.license_expiry.isoformat()}
            for d in result.drivers[:20]
        ],
    }
    try:
        answer = llm.generate_json(RECOMMEND_SYSTEM, json.dumps(payload, ensure_ascii=False), RECOMMEND_SCHEMA)
    except HTTPException as exc:
        logger.warning("AI recommendation unavailable: %s", exc.detail)
        return _rule_recommendation(result, "AI chưa đưa ra được đề xuất.")

    vehicle_ids = {str(v.id) for v in result.vehicles[:20]}
    driver_ids = {str(d.id) for d in result.drivers[:20]}
    vehicle_id = str(answer.data.get("vehicle_id") or "")
    driver_id = str(answer.data.get("driver_id") or "")
    reasoning = _clean_text(answer.data.get("reasoning"), 1500)
    if vehicle_id not in vehicle_ids or driver_id not in driver_ids or not reasoning:
        # Backend is the source of truth: never pass on an id the model invented.
        logger.warning("AI proposed an id outside the validated candidates; using rule fallback")
        return _rule_recommendation(result, "AI đề xuất phương án không nằm trong danh sách hợp lệ nên đã bị loại.")
    return AIRecommendation(vehicle_id=vehicle_id, driver_id=driver_id, reasoning=reasoning, source="ai")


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


def parse_booking_request(db: Session, llm: LLMClient, text: str) -> AIParseResponse:
    now = datetime.now(VN_TZ)
    prompt = (
        f"Thời điểm hiện tại: {now.isoformat(timespec='minutes')} ({WEEKDAYS_VI[now.weekday()]}, giờ Việt Nam).\n"
        f"Yêu cầu của nhân viên điều hành:\n\"\"\"{text}\"\"\""
    )
    extraction = llm.generate_json(EXTRACTION_SYSTEM, prompt, EXTRACTION_SCHEMA)
    raw = extraction.data
    warnings: list[str] = []
    try:
        extracted = _normalize_extraction(raw, warnings)
    except ValidationError as exc:  # defensive: normalisation already type-checks
        raise HTTPException(status_code=502, detail="AI trả về dữ liệu không hợp lệ") from exc

    is_booking = bool(raw.get("is_booking_request", True))
    missing, questions = _clarification_questions(raw, extracted) if is_booking else ([], [])

    availability = None
    recommendation = None
    if is_booking and extracted.departure_time and extracted.passenger_count:
        required = max(extracted.passenger_count, extracted.requested_seat_capacity or 0)
        result = check_availability(db, extracted.departure_time, extracted.return_time, required)
        availability = availability_to_schema(result)
        if not result.vehicles:
            warnings.append(_no_option_reason("xe", result.excluded_vehicles))
        if not result.drivers:
            warnings.append(_no_option_reason("tài xế", result.excluded_drivers))
        recommendation = _ai_recommendation(llm, extracted, result)
    elif is_booking:
        warnings.append("Thiếu ngày giờ khởi hành hoặc số khách nên chưa kiểm tra được xe và tài xế.")

    return AIParseResponse(
        input_text=text,
        is_booking_request=is_booking,
        clarification=_clean_text(raw.get("clarification"), 500),
        extracted=extracted,
        missing_fields=missing,
        clarification_questions=questions,
        warnings=warnings,
        availability=availability,
        customer_matches=_match_customers(db, extracted) if is_booking else [],
        recommendation=recommendation,
        model=extraction.model,
    )
