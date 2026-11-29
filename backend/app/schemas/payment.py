from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_required_text(value: Optional[str], label: str) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{label} must not be empty")
    return normalized


class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booking_id: UUID
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    # Cash/transfer are documented examples, not a confirmed supported-method
    # list, so the value stays free text with shape validation only.
    payment_method: str = Field(..., min_length=1, max_length=50)
    # Deposit/payment are documented examples; no deposit policy is applied.
    payment_type: str = Field(..., min_length=1, max_length=50)
    payment_date: datetime
    # payments.status values are unresolved in DATABASE.md §9. The caller must
    # supply the operator value; no invented default or enum is applied.
    status: str = Field(..., min_length=1, max_length=30)

    @field_validator(
        "payment_method",
        "payment_type",
        "status",
        mode="before",
    )
    @classmethod
    def normalize_text(cls, value: Optional[str], info) -> Optional[str]:
        return _normalize_required_text(
            value, info.field_name.replace("_", " ").title()
        )


class PaymentStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Values remain unresolved by the business; only non-empty shape is
    # enforced. The refund service applies the refund-derived values.
    status: str = Field(..., min_length=1, max_length=30)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_required_text(value, "Status")


class PaymentResponse(BaseModel):
    id: UUID
    booking_id: UUID
    amount: Decimal
    payment_method: str
    payment_type: str
    payment_date: datetime
    status: str
    # Actual refunded money: SUCCEEDED refunds only.
    refunded_amount: Decimal
    # Held/committed money: PENDING + APPROVED + SUCCEEDED.
    committed_refund_amount: Decimal
    # Amount still available for new refund requests.
    remaining_refundable_amount: Decimal
    created_at: datetime
    updated_at: datetime


class PaymentListResponse(BaseModel):
    items: list[PaymentResponse]
    total: int
    skip: int
    limit: int
