from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.charter_states import BOOKING_STATUSES


def _normalize_required_text(value: Optional[str], label: str) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{label} must not be empty")
    return normalized


def _normalize_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    return normalized or None


def _normalize_status(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("Status must not be empty")
    return normalized


def _validate_time_order(
    departure_time: Optional[datetime], return_time: Optional[datetime]
) -> None:
    if departure_time is None or return_time is None:
        return
    try:
        invalid = return_time < departure_time
    except TypeError as exc:
        raise ValueError(
            "departure_time and return_time must use the same timezone awareness"
        ) from exc
    if invalid:
        raise ValueError("return_time must not be earlier than departure_time")


class BookingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # CUSTOMER callers may omit this; the service resolves their linked profile.
    # ADMIN/STAFF must supply the customer the request belongs to.
    customer_id: Optional[UUID] = None
    pickup_address: str = Field(..., min_length=2, max_length=2000)
    destination: str = Field(..., min_length=2, max_length=2000)
    departure_time: datetime
    return_time: Optional[datetime] = None
    passenger_count: int = Field(..., ge=1)
    requested_seat_capacity: int = Field(..., ge=1)
    # Quoted and confirmed prices are separate by design (DATABASE.md §7).
    # No formula, deposit, or auto-confirmation rule is applied here.
    quoted_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    confirmed_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    notes: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("pickup_address", "destination", mode="before")
    @classmethod
    def normalize_required_text(cls, v: Optional[str], info) -> Optional[str]:
        return _normalize_required_text(v, info.field_name.replace("_", " ").title())

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @model_validator(mode="after")
    def validate_times(self):
        _validate_time_order(self.departure_time, self.return_time)
        return self


class BookingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pickup_address: Optional[str] = Field(None, min_length=2, max_length=2000)
    destination: Optional[str] = Field(None, min_length=2, max_length=2000)
    departure_time: Optional[datetime] = None
    return_time: Optional[datetime] = None
    passenger_count: Optional[int] = Field(None, ge=1)
    requested_seat_capacity: Optional[int] = Field(None, ge=1)
    quoted_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    confirmed_price: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    notes: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("pickup_address", "destination", mode="before")
    @classmethod
    def normalize_required_text(cls, v: Optional[str], info) -> Optional[str]:
        return _normalize_required_text(v, info.field_name.replace("_", " ").title())

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @model_validator(mode="after")
    def validate_update(self):
        non_nullable = {
            "pickup_address",
            "destination",
            "departure_time",
            "passenger_count",
            "requested_seat_capacity",
        }
        for field in non_nullable & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        _validate_time_order(self.departure_time, self.return_time)
        return self


class BookingStatusUpdate(BaseModel):
    """One step of the D-10 state machine (app/services/charter_states.py).

    A price may be sent only with the step that needs it, so entering the
    price and moving the booking is one atomic, audited change.
    """

    model_config = ConfigDict(extra="forbid")

    status: str = Field(..., min_length=1, max_length=20)
    reason: Optional[str] = Field(default=None, min_length=3, max_length=500)
    # Staff statement: "the customer agreed". Never defaulted to true.
    customer_agreed: bool = False
    quoted_price: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    confirmed_price: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_booking_status(cls, v: Optional[str]) -> Optional[str]:
        normalized = _normalize_status(v)
        if isinstance(normalized, str):
            normalized = normalized.upper()
            if normalized not in BOOKING_STATUSES:
                raise ValueError(f"Status must be one of: {', '.join(BOOKING_STATUSES)}")
        return normalized

    @field_validator("reason", mode="before")
    @classmethod
    def normalize_reason(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @model_validator(mode="after")
    def validate_price_step(self):
        if self.quoted_price is not None and self.status != "QUOTED":
            raise ValueError("quoted_price can only be sent with QUOTED")
        if self.confirmed_price is not None and self.status != "CONFIRMED":
            raise ValueError("confirmed_price can only be sent with CONFIRMED")
        return self


class BookingTransitionOption(BaseModel):
    status: str
    # Why the step is not possible yet (Vietnamese), or null.
    blocker: Optional[str] = None
    requires_reason: bool
    requires_customer_agreement: bool
    requires_price: Optional[str] = None
    warnings: list[str] = []


class BookingTransitionsResponse(BaseModel):
    booking_id: UUID
    status: str
    is_final: bool
    options: list[BookingTransitionOption]


class BookingResponse(BaseModel):
    id: UUID
    customer_id: UUID
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_email: Optional[str] = None
    pickup_address: str
    destination: str
    departure_time: datetime
    return_time: Optional[datetime] = None
    passenger_count: int
    requested_seat_capacity: int
    # Money is returned as a Decimal string ("1234567.89"), the same as
    # payments and refunds, so no float rounding reaches the client
    # (TASK 18 BUG-05).
    quoted_price: Optional[Decimal] = None
    confirmed_price: Optional[Decimal] = None
    status: str
    # ASSIGNED / IN_TRIP derived from the booking's trips; not a stored status.
    operational_status: Optional[str] = None
    notes: Optional[str] = None
    # Filled only by the status change that caused them.
    warnings: list[str] = []
    created_at: datetime
    updated_at: datetime


class BookingListResponse(BaseModel):
    items: list[BookingResponse]
    total: int
    skip: int
    limit: int
