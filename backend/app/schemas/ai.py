from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AIDraftContext(BaseModel):
    """The draft as the user currently sees it (TASK 20 conversation).

    Sent back with a follow-up message so the model only changes what the new
    message mentions. Untrusted client data: every field is re-validated and
    the merged result goes through the same normalisation as a first message.
    Clock values are HH:MM in Asia/Ho_Chi_Minh.
    """

    model_config = ConfigDict(extra="forbid")

    origin: Optional[str] = Field(default=None, max_length=2000)
    destination: Optional[str] = Field(default=None, max_length=2000)
    departure_date: Optional[date] = None
    departure_clock: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    return_date: Optional[date] = None
    return_clock: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    passenger_count: Optional[int] = Field(default=None, ge=1, le=1000)
    vehicle_capacity: Optional[int] = Field(default=None, ge=1, le=1000)
    vehicle_class: Optional[str] = Field(default=None, max_length=100)
    customer_name: Optional[str] = Field(default=None, max_length=255)
    customer_phone: Optional[str] = Field(default=None, max_length=50)
    notes: Optional[str] = Field(default=None, max_length=5000)


class AIParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=2, max_length=2000)
    # TASK 20: present on a follow-up message in the same booking conversation.
    previous: Optional[AIDraftContext] = None

    @field_validator("text", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def first_message_length(self):
        # A first message must say something; a follow-up may be short ("8h", "30 người").
        if self.previous is None and len(self.text) < 5:
            raise ValueError("text must have at least 5 characters")
        return self


class AIAvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    departure_time: datetime
    return_time: Optional[datetime] = None
    required_seats: int = Field(..., ge=1, le=100)
    # Optional preferences used only to order candidates (TASK 20 scoring).
    vehicle_class: Optional[str] = Field(default=None, max_length=100)
    preferred_seat_capacity: Optional[int] = Field(default=None, ge=1, le=100)

    @model_validator(mode="after")
    def check_order(self):
        if self.return_time is not None:
            vn = timezone(timedelta(hours=7))
            dep = self.departure_time if self.departure_time.tzinfo else self.departure_time.replace(tzinfo=vn)
            ret = self.return_time if self.return_time.tzinfo else self.return_time.replace(tzinfo=vn)
            if ret <= dep:
                raise ValueError("return_time must be later than departure_time")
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
    # TASK 23: a return clock (HH:MM) read without a return date. Customer
    # drafts keep it here instead of assuming a date; return_time stays null.
    return_clock: Optional[str] = None
    passenger_count: Optional[int] = None
    vehicle_capacity: Optional[int] = None
    requested_seat_capacity: Optional[int] = None
    vehicle_class: Optional[str] = None
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    notes: Optional[str] = None


class AIScoreComponent(BaseModel):
    criterion: Literal["capacity_fit", "documents", "preference"]
    label: str
    weight: int
    # 0..1, how well the vehicle meets this criterion.
    value: float
    note: str


class AIVehicleCandidate(BaseModel):
    id: UUID
    license_plate: str
    vehicle_type: str
    seat_capacity: int
    status: str
    registration_expiry: Optional[date] = None
    insurance_expiry: Optional[date] = None
    warnings: list[str] = []
    # TASK 20: 0..100 ranking score with its breakdown. Ranks only vehicles
    # that already pass every hard rule; weights are configurable proposals.
    score: int = 0
    score_breakdown: list[AIScoreComponent] = []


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
    # null: no return time was given, only the departure was checked.
    window_end: Optional[datetime] = None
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


class AITimeSlot(BaseModel):
    """A shifted window where at least one vehicle AND one driver are free."""

    departure_time: datetime
    return_time: Optional[datetime] = None
    offset_hours: int
    vehicle_count: int
    driver_count: int
    best_vehicle_score: int


class AITimeSlotsResponse(BaseModel):
    requested_departure: datetime
    requested_return: Optional[datetime] = None
    slots: list[AITimeSlot]
    notes: list[str]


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
    # TASK 20: filled when no vehicle or no driver is free at the requested time.
    alternative_slots: list[AITimeSlot] = []
    model: str
    # Parsing never writes. Creating the booking/trip is a separate,
    # human-confirmed call to POST /ai/confirm, which re-checks everything.
    requires_confirmation: bool = True


class AICustomerDraftResponse(BaseModel):
    """Customer-facing result of one conversation turn (TASK 20).

    Contains only the customer's own draft. No fleet, driver, plate,
    availability or other-customer data is included (D-13, data isolation).
    The booking is created only by the customer's explicit POST /bookings,
    which re-validates every field.
    """

    is_booking_request: bool
    clarification: Optional[str] = None
    extracted: AIExtractedBooking
    missing_fields: list[str]
    clarification_questions: list[str] = []
    warnings: list[str]
    model: str
    requires_confirmation: bool = True


class AIUsageRow(BaseModel):
    feature: str
    model: str
    calls: int
    failures: int
    failure_statuses: dict[str, int]
    prompt_tokens: int
    output_tokens: int
    thinking_tokens: int
    total_tokens: int
    calls_without_usage: int
    # TASK 23: identical requests answered from the duplicate cache (no tokens).
    reused_calls: int = 0


class AIUsageResponse(BaseModel):
    since: datetime
    rows: list[AIUsageRow]
    total_tokens: int
    rate_limit_per_user: int
    rate_limit_per_ip: int = 0
    rate_limit_window_seconds: int
    # TASK 23 cost limits in force (technical settings).
    max_output_tokens: int = 0
    thinking_budget: int = 0
    max_prompt_chars: int = 0
    dedup_ttl_seconds: int = 0
    note: str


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
