"""AI assistant endpoints (TASK 17, API_SPEC.md: POST /api/ai/parse-booking [C]).

- parse-booking and availability are read-only: they never write data.
- confirm is the only write path. It is an explicit ADMIN/STAFF action on the
  operator-reviewed draft; the backend re-checks every condition and writes
  the booking and trip in one transaction (AGENTS.md §5: human approval).
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.api.deps.db import get_db
from app.models.user import User
from app.schemas.ai import (
    AIAvailabilityRequest,
    AIAvailabilityResponse,
    AIConfirmRequest,
    AIConfirmResponse,
    AIParseRequest,
    AIParseResponse,
)
from app.services.ai.assistant import availability_to_schema, parse_booking_request
from app.services.ai.availability import check_availability
from app.services.ai.confirm import confirm_draft
from app.services.ai.llm import LLMClient, get_llm_client

router = APIRouter()

AI_ROLES = ("ADMIN", "STAFF")


@router.post("/parse-booking", response_model=AIParseResponse)
def parse_booking(
    request: AIParseRequest,
    db: Session = Depends(get_db),
    # FastAPI resolves dependencies in parameter order: authenticate and
    # authorise first, so an anonymous or unauthorised caller gets 401/403 and
    # never learns whether the AI provider is configured (TASK 18 BUG-03).
    _: User = Depends(require_roles(*AI_ROLES)),
    llm: LLMClient = Depends(get_llm_client),
) -> AIParseResponse:
    """Read a natural-language request, check real fleet data, propose a plan."""
    return parse_booking_request(db, llm, request.text)


@router.post("/availability", response_model=AIAvailabilityResponse)
def availability(
    request: AIAvailabilityRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> AIAvailabilityResponse:
    """Recheck candidates after the operator edits the time window. No LLM call."""
    result = check_availability(
        db, request.departure_time, request.return_time, request.required_seats
    )
    return availability_to_schema(result)


@router.post("/confirm", response_model=AIConfirmResponse, status_code=201)
def confirm(
    request: AIConfirmRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*AI_ROLES)),
) -> AIConfirmResponse:
    """Create the booking (PENDING) and trip the operator approved. No LLM call."""
    return confirm_draft(db, request)
