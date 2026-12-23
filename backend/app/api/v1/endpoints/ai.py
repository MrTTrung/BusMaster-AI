"""AI assistant endpoints (TASK 17, extended in TASK 20).

- parse-booking, customer/booking-draft, availability, time-slots and
  booking-analytics/ask are read-only: they never write data.
- confirm is the only write path. It is an explicit ADMIN/STAFF action on the
  operator-reviewed draft; the backend re-checks every condition and writes
  the booking and trip in one transaction (AGENTS.md §5: human approval).
- Customers create their booking through the normal POST /bookings after an
  explicit confirmation; the AI draft is never written by itself.

Dependency order matters: authentication and role checks run first, so an
anonymous or unauthorised caller gets 401/403 and never learns whether the AI
provider is configured (TASK 18 BUG-03). Endpoints that may call the LLM then
apply the per-user AI rate limit before the provider is built.

Provider and configuration errors carry setup details meant for operators
(environment variable names, provider messages). The customer endpoint
replaces them with a generic message, keeping the status code (TASK 21 BUG-02).
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status as http_status
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.core.config import settings
from app.models.user import User
from app.schemas.ai import (
    AIAvailabilityRequest,
    AIAvailabilityResponse,
    AIConfirmRequest,
    AIConfirmResponse,
    AICustomerDraftResponse,
    AIParseRequest,
    AIParseResponse,
    AITimeSlot,
    AITimeSlotsResponse,
    AIUsageResponse,
)
from app.schemas.ai_operations import (
    HORIZON_MAX_DAYS,
    HORIZON_MIN_DAYS,
    OperationsAnswer,
    OperationsQuestion,
    OperationsSnapshot,
    SchedulingReport,
)
from app.schemas.booking_analytics import BookingAnalyticsAnswer, BookingAnalyticsQuestion
from app.services.ai.analytics_assistant import answer_booking_question
from app.services.ai.assistant import availability_to_schema, customer_booking_draft, parse_booking_request
from app.services.ai.availability import check_availability, ensure_aware, suggest_time_slots
from app.services.ai.confirm import confirm_draft
from app.services.ai.guard import TrackedLLM, ai_ip_limiter, ai_limiter, response_dedup, usage_tracker
from app.services.ai.llm import LLMClient, get_llm_client
from app.services.ai.operations import operations_snapshot
from app.services.ai.operations_assistant import answer_operations_question
from app.services.ai.scheduling import scheduling_report

router = APIRouter()
logger = logging.getLogger(__name__)

AI_ROLES = ("ADMIN", "STAFF")
CUSTOMER_ROLES = ("CUSTOMER",)

CUSTOMER_AI_UNAVAILABLE = (
    "Trợ lý AI tạm thời không khả dụng. Quý khách vẫn có thể tự điền biểu mẫu và gửi yêu cầu."
)
CUSTOMER_AI_BUSY = (
    "Trợ lý AI đang bận. Quý khách vui lòng thử lại sau ít phút hoặc tự điền biểu mẫu."
)


def _customer_safe(exc: HTTPException) -> HTTPException:
    """Same status code, without provider or configuration details."""
    if exc.status_code == http_status.HTTP_429_TOO_MANY_REQUESTS:
        detail = CUSTOMER_AI_BUSY
    elif exc.status_code >= 500:
        detail = CUSTOMER_AI_UNAVAILABLE
    else:
        return exc
    logger.warning("Customer AI request failed (HTTP %s): %s", exc.status_code, exc.detail)
    return HTTPException(status_code=exc.status_code, detail=detail, headers=exc.headers)


def customer_llm_client(request: Request) -> LLMClient:
    """get_llm_client for the customer endpoint, with customer-safe errors.

    Resolved here rather than through Depends(get_llm_client) so a configuration
    error can be rewritten; dependency overrides (tests) are honoured.
    """
    factory = request.app.dependency_overrides.get(get_llm_client, get_llm_client)
    try:
        return factory()
    except HTTPException as exc:
        raise _customer_safe(exc) from None


def _too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Bạn đã gửi quá nhiều yêu cầu tới trợ lý AI. Vui lòng thử lại sau {retry_after} giây.",
        headers={"Retry-After": str(retry_after)},
    )


def rate_limited(*roles: str):
    """require_roles + the per-user (TASK 20) and per-IP (TASK 23) AI request limits.

    Both run after authentication, so anonymous callers never consume them,
    and before the provider is built, so a refused request costs nothing. The
    peer address is used, like the login limiter (X-Forwarded-For is not
    trusted without a configured proxy).
    """
    role_dependency = require_roles(*roles)

    def dependency(request: Request, user: User = Depends(role_dependency)) -> User:
        retry_after = ai_limiter.hit(str(user.id))
        if retry_after is not None:
            raise _too_many(retry_after)
        ip = request.client.host if request.client else "unknown"
        retry_after = ai_ip_limiter.hit(f"ip:{ip}")
        if retry_after is not None:
            raise _too_many(retry_after)
        return user

    return dependency


def tracked(llm: LLMClient, feature: str, user: User) -> TrackedLLM:
    """Usage tracking, prompt-length check and per-user duplicate reuse (TASK 23)."""
    return TrackedLLM(llm, feature, usage_tracker, user_key=str(user.id), dedup=response_dedup)


@router.post("/parse-booking", response_model=AIParseResponse)
def parse_booking(
    request: AIParseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(rate_limited(*AI_ROLES)),
    llm: LLMClient = Depends(get_llm_client),
) -> AIParseResponse:
    """Read a natural-language request (or a follow-up), check real fleet data, propose a plan."""
    return parse_booking_request(db, tracked(llm, "parse_booking", user), request.text, request.previous)


@router.post("/customer/booking-draft", response_model=AICustomerDraftResponse)
def customer_booking_draft_endpoint(
    request: AIParseRequest,
    user: User = Depends(rate_limited(*CUSTOMER_ROLES)),
    llm: LLMClient = Depends(customer_llm_client),
) -> AICustomerDraftResponse:
    """CUSTOMER conversation turn: returns only the caller's own draft. Writes nothing."""
    try:
        return customer_booking_draft(tracked(llm, "customer_booking_draft", user), request.text, request.previous)
    except HTTPException as exc:
        raise _customer_safe(exc) from None


@router.post("/availability", response_model=AIAvailabilityResponse)
def availability(
    request: AIAvailabilityRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> AIAvailabilityResponse:
    """Recheck candidates after the operator edits the time window. No LLM call."""
    result = check_availability(
        db,
        request.departure_time,
        request.return_time,
        request.required_seats,
        vehicle_class=request.vehicle_class,
        preferred_capacity=request.preferred_seat_capacity,
    )
    return availability_to_schema(result)


@router.post("/time-slots", response_model=AITimeSlotsResponse)
def time_slots(
    request: AIAvailabilityRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> AITimeSlotsResponse:
    """Nearby windows (same duration) where a vehicle and a driver are free. No LLM call."""
    slots = suggest_time_slots(
        db,
        request.departure_time,
        request.return_time,
        request.required_seats,
        vehicle_class=request.vehicle_class,
        preferred_capacity=request.preferred_seat_capacity,
    )
    return AITimeSlotsResponse(
        requested_departure=ensure_aware(request.departure_time),
        requested_return=ensure_aware(request.return_time) if request.return_time else None,
        slots=[AITimeSlot(**vars(s)) for s in slots],
        notes=[
            "Khung giờ được dời nguyên khối (giữ nguyên thời lượng chuyến) trong cùng ngày ±1–3 giờ, rồi ngày trước/sau.",
            "Cùng quy tắc trùng giờ như kiểm tra xe/tài xế; hệ thống kiểm tra lại khi ghi.",
        ],
    )


@router.post("/confirm", response_model=AIConfirmResponse, status_code=201)
def confirm(
    request: AIConfirmRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> AIConfirmResponse:
    """Create the booking (PENDING) and trip the operator approved. No LLM call."""
    return confirm_draft(db, request)


@router.post("/booking-analytics/ask", response_model=BookingAnalyticsAnswer)
def ask_booking_analytics(
    request: BookingAnalyticsQuestion,
    db: Session = Depends(get_db),
    user: User = Depends(rate_limited(*AI_ROLES)),
    llm: LLMClient = Depends(get_llm_client),
) -> BookingAnalyticsAnswer:
    """Answer a question from aggregated booking data only. Writes nothing."""
    return answer_booking_question(db, tracked(llm, "booking_analytics", user), request)


@router.get("/operations/snapshot", response_model=OperationsSnapshot)
def get_operations_snapshot(
    horizon_days: int = Query(default=7, ge=HORIZON_MIN_DAYS, le=HORIZON_MAX_DAYS),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> OperationsSnapshot:
    """TASK 23: vehicles, drivers, trips, bookings, maintenance and incidents from fixed queries. No LLM, writes nothing."""
    return operations_snapshot(db, horizon_days)


@router.post("/operations/ask", response_model=OperationsAnswer)
def ask_operations(
    request: OperationsQuestion,
    db: Session = Depends(get_db),
    user: User = Depends(rate_limited(*AI_ROLES)),
    llm: LLMClient = Depends(get_llm_client),
) -> OperationsAnswer:
    """TASK 23: answer from the operations snapshot only; facts, insights, suggestions, gaps. Writes nothing."""
    return answer_operations_question(db, tracked(llm, "operations_copilot", user), request)


@router.get("/scheduling/report", response_model=SchedulingReport)
def get_scheduling_report(
    horizon_days: int = Query(default=7, ge=HORIZON_MIN_DAYS, le=HORIZON_MAX_DAYS),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> SchedulingReport:
    """TASK 23: conflicting trips and trips with an inactive vehicle/driver, with
    rule-based alternatives and reasons. No LLM. Applies nothing: changes go
    through PUT /trips (RBAC and conflict re-check)."""
    return scheduling_report(db, horizon_days)


@router.get("/usage", response_model=AIUsageResponse)
def usage(_: User = Depends(require_roles("ADMIN"))) -> AIUsageResponse:
    """Token usage reported by the provider since the backend process started."""
    snapshot = usage_tracker.snapshot()
    return AIUsageResponse(
        **snapshot,
        rate_limit_per_user=settings.AI_MAX_REQUESTS_PER_USER,
        rate_limit_per_ip=settings.AI_MAX_REQUESTS_PER_IP,
        rate_limit_window_seconds=settings.AI_RATE_LIMIT_WINDOW_SECONDS,
        max_output_tokens=settings.AI_MAX_OUTPUT_TOKENS,
        thinking_budget=settings.AI_THINKING_BUDGET,
        max_prompt_chars=settings.AI_MAX_PROMPT_CHARS,
        dedup_ttl_seconds=settings.AI_DEDUP_TTL_SECONDS,
        note=(
            "Số liệu tính từ lúc tiến trình backend khởi động và mất khi khởi động lại. "
            "Chi phí tiền chưa được tính vì chưa có bảng giá nhà cung cấp được duyệt."
        ),
    )
