from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

# The confirmed target states for PATCH. PENDING is the initial state only and
# terminal states cannot be targeted again.
RefundTargetStatus = Literal["APPROVED", "REJECTED", "SUCCEEDED", "FAILED"]


class RefundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_id: UUID
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)


class RefundStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: RefundTargetStatus

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not isinstance(value, str):
            return value
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Status must not be empty")
        return normalized


class RefundResponse(BaseModel):
    id: UUID
    payment_id: UUID
    booking_id: UUID
    amount: Decimal
    status: str
    created_at: datetime
    updated_at: datetime


class RefundListResponse(BaseModel):
    items: list[RefundResponse]
    total: int
    skip: int
    limit: int
