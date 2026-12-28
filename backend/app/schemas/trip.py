from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.trip_guard import NON_OCCUPYING_STATUS, normalize_trip_status


def _normalize_status(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    # Allowed values come from the shared Trip rules (trip_guard.TRIP_STATUSES).
    return normalize_trip_status(value)


def _validate_trip_times(
    actual_start: Optional[datetime], actual_end: Optional[datetime]
) -> None:
    if actual_start is None or actual_end is None:
        return
    try:
        invalid = actual_end < actual_start
    except TypeError as exc:
        raise ValueError(
            "actual_start and actual_end must use the same timezone awareness"
        ) from exc
    if invalid:
        raise ValueError("actual_end must not be earlier than actual_start")


class TripCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booking_id: UUID
    vehicle_id: UUID
    driver_id: UUID
    # Allowed values: trip_guard.TRIP_STATUSES (DATABASE.md:502 recommendation).
    status: str = Field(..., min_length=1, max_length=20)
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    distance_km: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )

    @field_validator("status", mode="before")
    @classmethod
    def normalize_trip_status(cls, v: Optional[str]) -> Optional[str]:
        normalized = _normalize_status(v)
        if normalized == NON_OCCUPYING_STATUS:
            raise ValueError("A new trip cannot be CANCELLED")
        return normalized

    @model_validator(mode="after")
    def validate_times(self):
        _validate_trip_times(self.actual_start, self.actual_end)
        return self


class TripUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booking_id: Optional[UUID] = None
    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    distance_km: Optional[Decimal] = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )

    @model_validator(mode="after")
    def validate_update(self):
        non_nullable = {"booking_id", "vehicle_id", "driver_id"}
        for field in non_nullable & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        _validate_trip_times(self.actual_start, self.actual_end)
        return self


class TripStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Allowed values: trip_guard.TRIP_STATUSES. Only the rules around CANCELLED
    # are enforced (D-10); the order of the others is undecided.
    status: str = Field(..., min_length=1, max_length=20)
    # Required to cancel; recorded in the audit log.
    reason: Optional[str] = Field(default=None, min_length=3, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def normalize_reason(cls, v: Optional[str]) -> Optional[str]:
        return (v.strip() or None) if isinstance(v, str) else v

    @field_validator("status", mode="before")
    @classmethod
    def normalize_trip_status(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_status(v)


class TripResponse(BaseModel):
    id: UUID
    booking_id: UUID
    vehicle_id: UUID
    driver_id: UUID
    vehicle_license_plate: Optional[str] = None
    driver_name: Optional[str] = None
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    distance_km: Optional[float] = None
    status: str
    created_at: datetime
    updated_at: datetime


class TripListResponse(BaseModel):
    items: list[TripResponse]
    total: int
    skip: int
    limit: int


class TripStopResponse(BaseModel):
    id: UUID
    trip_id: UUID
    stop_order: int
    stop_type: str
    address: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    planned_time: Optional[datetime] = None
