"""Shared Ride request/response models (Smart Mobility Phase B).

Requests reject unknown fields, so a client can never send organization_id,
status, seat numbers or prices where the server decides them.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.validators import normalize_phone


_NO_CONTROL = r"^[^\x00-\x1f\x7f]*$"


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _code(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip().upper()
    if not cleaned or not all(c.isalnum() or c in "-_" for c in cleaned):
        raise ValueError("code: letters, digits, '-' and '_' only")
    return cleaned


# ---- stops -----------------------------------------------------------------
class StopCreate(_In):
    branch_id: Optional[UUID] = None  # ADMIN: required; STAFF: its own branch
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    address: str = Field(min_length=1, max_length=1000)
    lat: Optional[Decimal] = Field(default=None, ge=-90, le=90)
    lng: Optional[Decimal] = Field(default=None, ge=-180, le=180)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        return _code(value)


class StopUpdate(_In):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    address: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    lat: Optional[Decimal] = Field(default=None, ge=-90, le=90)
    lng: Optional[Decimal] = Field(default=None, ge=-180, le=180)


class StopStatusUpdate(_In):
    status: Literal["APPROVED", "INACTIVE"]
    # SM-K-Q1: required when approving (checked by the service, 422)
    approval_authority: Optional[str] = Field(default=None, max_length=255)
    approval_reference: Optional[str] = Field(default=None, max_length=255)
    approval_document_date: Optional[date] = None
    approval_note: Optional[str] = Field(default=None, max_length=1000)

    def basis(self) -> dict:
        return {f: getattr(self, f) for f in APPROVAL_BASIS_FIELDS}


APPROVAL_BASIS_FIELDS = ("approval_authority", "approval_reference", "approval_document_date", "approval_note")


class StopResponse(_Out):
    id: UUID
    branch_id: UUID
    code: str
    name: str
    address: str
    lat: Optional[Decimal] = None
    lng: Optional[Decimal] = None
    status: str
    approved_by: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    approval_authority: Optional[str] = None
    approval_reference: Optional[str] = None
    approval_document_date: Optional[date] = None
    approval_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---- routes ----------------------------------------------------------------
class RouteStopIn(_In):
    stop_id: UUID
    minutes_from_start: int = Field(ge=0, le=60 * 24 * 7)
    allow_pickup: bool = True
    allow_dropoff: bool = True


class RouteCreate(_In):
    branch_id: Optional[UUID] = None
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    stops: list[RouteStopIn] = Field(min_length=2, max_length=100)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        return _code(value)


class RouteUpdate(_In):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    is_active: Optional[bool] = None


class RouteStopsReplace(_In):
    stops: list[RouteStopIn] = Field(min_length=2, max_length=100)


class RouteStopOut(_Out):
    stop_id: UUID
    stop_order: int
    minutes_from_start: int
    allow_pickup: bool
    allow_dropoff: bool
    stop_code: str
    stop_name: str
    stop_status: str


class RouteResponse(_Out):
    id: UUID
    branch_id: UUID
    code: str
    name: str
    is_active: bool
    stops: list[RouteStopOut]
    created_at: datetime
    updated_at: datetime


class FareIn(_In):
    from_stop_id: UUID
    to_stop_id: UUID
    amount_per_seat: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    is_active: bool = True


class FaresReplace(_In):
    fares: list[FareIn] = Field(max_length=5000)


class FareResponse(_Out):
    id: UUID
    from_stop_id: UUID
    to_stop_id: UUID
    amount_per_seat: Decimal
    is_active: bool
    updated_at: datetime


# ---- trips -----------------------------------------------------------------
class RideTripCreate(_In):
    route_id: UUID
    vehicle_id: UUID
    driver_id: UUID
    departure_time: datetime
    seat_capacity: Optional[int] = Field(default=None, ge=1, le=100)

    @field_validator("departure_time")
    @classmethod
    def aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("departure_time must include a timezone offset")
        return value


class RideTripUpdate(_In):
    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    departure_time: Optional[datetime] = None
    seat_capacity: Optional[int] = Field(default=None, ge=1, le=100)

    @field_validator("departure_time")
    @classmethod
    def aware(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is not None and value.tzinfo is None:
            raise ValueError("departure_time must include a timezone offset")
        return value


class ReasonIn(_In):
    reason: str = Field(min_length=5, max_length=1000)


class OptionalReasonIn(_In):
    reason: Optional[str] = Field(default=None, max_length=1000)


class RideTripStopOut(_Out):
    stop_id: UUID
    stop_order: int
    planned_time: datetime
    allow_pickup: bool
    allow_dropoff: bool
    arrived_at: Optional[datetime] = None
    departed_at: Optional[datetime] = None
    stop_code: str
    stop_name: str


class RideTripResponse(_Out):
    id: UUID
    branch_id: UUID
    route_id: UUID
    route_code: str
    route_name: str
    vehicle_id: UUID
    vehicle_plate: str
    driver_id: UUID
    departure_time: datetime
    arrival_time: datetime
    seat_capacity: int
    status: str
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    cancel_reason: Optional[str] = None
    stops: list[RideTripStopOut]
    booked_seats_max: int  # most seats taken on any one segment


# ---- bookings --------------------------------------------------------------
class RideBookingCreate(_In):
    ride_trip_id: UUID
    pickup_stop_id: UUID
    dropoff_stop_id: UUID
    seats: int = Field(ge=1, le=20)
    customer_id: Optional[UUID] = None  # ADMIN/STAFF booking for a customer


class GuestBookingCreate(_In):
    """No account: name and phone are required, the rest is optional (D-03)."""

    ride_trip_id: UUID
    pickup_stop_id: UUID
    dropoff_stop_id: UUID
    seats: int = Field(ge=1, le=20)
    full_name: str = Field(min_length=2, max_length=255, pattern=_NO_CONTROL)
    phone: str = Field(max_length=50)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    note: Optional[str] = Field(default=None, max_length=500, pattern=r"^[^\x00]*$")
    idempotency_key: UUID  # made once per form; the same key never makes a second booking

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_phone(value)

    @field_validator("email", "note", mode="before")
    @classmethod
    def blank_is_none(cls, value):
        return None if isinstance(value, str) and not value.strip() else value


class GuestBookingLookup(_In):
    booking_code: str = Field(max_length=20)
    phone: str = Field(max_length=50)

    @field_validator("booking_code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        cleaned = value.replace("-", "").replace(" ", "").upper()
        if len(cleaned) != 10 or not (cleaned.isascii() and cleaned.isalnum()):
            raise ValueError("booking_code: 10 letters and digits")
        return cleaned

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_phone(value)


class GuestBookingResponse(BaseModel):
    """For the holder of code + phone. No name, phone, e-mail or internal id."""

    booking_code: str
    status: str
    trip_status: str
    operator_name: str
    route_name: str
    departure_time: datetime
    pickup_name: str
    pickup_address: str
    pickup_time: datetime
    dropoff_name: str
    dropoff_address: str
    dropoff_time: datetime
    seats: int
    seat_numbers: list[int]
    fare_per_seat: Decimal
    total_amount: Decimal
    created_at: datetime


class GuestInfo(BaseModel):
    """Guest passenger of a booking, for ADMIN/STAFF only."""

    booking_code: str
    full_name: str
    phone: str
    email: Optional[str] = None
    note: Optional[str] = None


class RideBookingResponse(_Out):
    id: UUID
    ride_trip_id: UUID
    customer_id: UUID
    pickup_stop_id: UUID
    dropoff_stop_id: UUID
    pickup_name: str
    dropoff_name: str
    pickup_time: datetime
    dropoff_time: datetime
    seats: int
    seat_numbers: list[int]
    fare_per_seat: Decimal
    total_amount: Decimal
    status: str
    trip_status: str
    cancel_reason: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    boarded_at: Optional[datetime] = None
    alighted_at: Optional[datetime] = None
    created_at: datetime
    guest: Optional[GuestInfo] = None  # set for ADMIN/STAFF when the booking was made without an account


class ManifestEntry(BaseModel):
    """What the assigned driver sees per booking (P-08: name, no contact data)."""

    booking_id: UUID
    customer_name: str
    seats: int
    seat_numbers: list[int]
    pickup_order: int
    dropoff_order: int
    pickup_name: str
    dropoff_name: str
    status: str


class DriverTripResponse(BaseModel):
    trip: RideTripResponse
    manifest: list[ManifestEntry]


# ---- public search ---------------------------------------------------------
class PublicStop(BaseModel):
    id: UUID
    code: str
    name: str
    address: str
    lat: Optional[Decimal] = None
    lng: Optional[Decimal] = None


class PublicTrip(BaseModel):
    """Public allowlist: no plate, no driver, no customer, no internal user id."""

    ride_trip_id: UUID
    route_code: str
    route_name: str
    status: str
    vehicle_type: str
    seat_capacity: int
    pickup_stop_id: UUID
    dropoff_stop_id: UUID
    pickup_time: datetime
    dropoff_time: datetime
    available_seats: int
    fare_per_seat: Optional[Decimal] = None  # None: fare not configured, not bookable


class MobilitySettings(BaseModel):
    ride_customer_cancel_cutoff_minutes: Optional[int] = None


class MobilitySettingsUpdate(_In):
    ride_customer_cancel_cutoff_minutes: Optional[int] = Field(default=None, ge=0, le=60 * 24 * 30)


# ---- Live Trip (Phase C) ------------------------------------------------------
class LocationIn(_In):
    """One real position from the assigned driver's device (no simulation, SM-06)."""

    lat: Decimal = Field(ge=-90, le=90)
    lng: Decimal = Field(ge=-180, le=180)
    accuracy_m: Optional[Decimal] = Field(default=None, ge=0, le=100000)
    recorded_at: datetime

    @field_validator("recorded_at")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("recorded_at must include a timezone offset")
        return value


class LocationAck(BaseModel):
    recorded_at: datetime
    received_at: datetime


class LiveLocation(BaseModel):
    lat: Decimal
    lng: Decimal
    accuracy_m: Optional[Decimal] = None
    recorded_at: datetime


class LiveStop(BaseModel):
    stop_order: int
    stop_name: str
    planned_time: datetime
    arrived_at: Optional[datetime] = None
    departed_at: Optional[datetime] = None
    eta: Optional[datetime] = None  # only for stops not reached yet


class LiveTripResponse(BaseModel):
    """Live view of a running trip. freshness: LIVE, STALE (older than the
    technical threshold) or NO_SIGNAL (no position received yet)."""

    ride_trip_id: UUID
    route_name: str
    status: str
    freshness: Literal["LIVE", "STALE", "NO_SIGNAL"]
    location_age_seconds: Optional[int] = None
    location: Optional[LiveLocation] = None
    estimate_basis: Literal["schedule", "schedule_with_observed_delay"]
    delay_minutes: Optional[int] = None
    stops: list[LiveStop]
    pickup_order: Optional[int] = None   # customer view: their own stops
    dropoff_order: Optional[int] = None
