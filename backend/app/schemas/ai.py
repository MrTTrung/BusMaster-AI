from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AIParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=5, max_length=2000)

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class AIAvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    departure_time: datetime
    return_time: Optional[datetime] = None
    required_seats: int = Field(..., ge=1, le=100)

    @model_validator(mode="after")
    def check_order(self):
        if self.return_time is not None:
            vn = timezone(timedelta(hours=7))
            dep = self.departure_time if self.departure_time.tzinfo else self.departure_time.replace(tzinfo=vn)
            ret = self.return_time if self.return_time.tzinfo else self.return_time.replace(tzinfo=vn)
            if ret < dep:
                raise ValueError("return_time must not be earlier than departure_time")
        return self


class AIExtractedBooking(BaseModel):
    """What the model read from the operator's text. Every field may be missing.

    ``origin``/``pickup_address`` and ``vehicle_capacity``/``requested_seat_capacity``
    carry the same value: the first name follows the TASK 17 spec, the second
    keeps the booking field name the frontend already uses.
    ``departure_time`` is the full Asia/Ho_Chi_Minh datetime composed by the
    backend from ``departure_date`` + ``departure_clock`` (HH:MM).
    """

    origin: Optional[str] = None
    pickup_address: Optional[str] = None
    destination: Optional[str] = None
    departure_date: Optional[date] = None
    departure_clock: Optional[str] = None
    departure_time: Optional[datetime] = None
    return_time: Optional[datetime] = None
    passenger_count: Optional[int] = None
    vehicle_capacity: Optional[int] = None
    requested_seat_capacity: Optional[int] = None
    vehicle_class: Optional[str] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    notes: Optional[str] = None


class AIVehicleCandidate(BaseModel):
    id: UUID
    license_plate: str
    vehicle_type: str
    seat_capacity: int
    status: str
    registration_expiry: Optional[date] = None
    insurance_expiry: Optional[date] = None
    warnings: list[str] = []


class AIDriverCandidate(BaseModel):
    id: UUID
    full_name: str
    license_class: str
    license_expiry: date
    status: str


class AIExcludedResource(BaseModel):
    id: UUID
    label: str
    reasons: list[str]


class AIAvailabilityResponse(BaseModel):
    window_start: datetime
    window_end: datetime
    required_seats: int
    vehicle_candidates: list[AIVehicleCandidate]
    driver_candidates: list[AIDriverCandidate]
    excluded_vehicles: list[AIExcludedResource]
    excluded_drivers: list[AIExcludedResource]
    notes: list[str]


class AICustomerMatch(BaseModel):
    id: UUID
    full_name: str
    phone: str
    matched_by: Literal["phone", "name"]


class AIRecommendation(BaseModel):
    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    reasoning: str
    # "ai": chosen by the model among backend-validated candidates.
    # "rule": the model was unavailable or proposed an invalid id; a plain
    # fallback (smallest adequate vehicle, first eligible driver) was used.
    source: Literal["ai", "rule"]


class AIParseResponse(BaseModel):
    input_text: str
    is_booking_request: bool
    clarification: Optional[str] = None
    extracted: AIExtractedBooking
    missing_fields: list[str]
    clarification_questions: list[str] = []
    warnings: list[str]
    availability: Optional[AIAvailabilityResponse] = None
    customer_matches: list[AICustomerMatch]
    recommendation: Optional[AIRecommendation] = None
    model: str
    # Parsing never writes. Creating the booking/trip is a separate,
    # human-confirmed call to POST /ai/confirm, which re-checks everything.
    requires_confirmation: bool = True


class AIConfirmRequest(BaseModel):
    """The operator-reviewed draft. Every value is re-validated by the backend."""

    model_config = ConfigDict(extra="forbid")

    customer_id: UUID
    pickup_address: str = Field(..., min_length=2, max_length=2000)
    destination: str = Field(..., min_length=2, max_length=2000)
    departure_time: datetime
    return_time: Optional[datetime] = None
    passenger_count: int = Field(..., ge=1, le=1000)
    requested_seat_capacity: int = Field(..., ge=1, le=1000)
    notes: Optional[str] = Field(default=None, max_length=5000)
    vehicle_id: UUID
    driver_id: UUID
    # Allowed values: trip_guard.TRIP_STATUSES (validated through TripCreate).
    # A new trip starts as PLANNED unless the operator chooses another value.
    trip_status: str = Field(default="PLANNED", min_length=1, max_length=20)


class AIConfirmResponse(BaseModel):
    booking_id: UUID
    booking_status: str
    trip_id: UUID
    trip_status: str
    vehicle_id: UUID
    vehicle_license_plate: str
    driver_id: UUID
    driver_name: Optional[str] = None
    departure_time: datetime
    return_time: Optional[datetime] = None
