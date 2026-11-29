from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _normalize_status(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("Status must not be empty")
    return normalized


def _validate_window(
    start_time: Optional[datetime], end_time: Optional[datetime]
) -> None:
    if start_time is None or end_time is None:
        return
    try:
        invalid = end_time <= start_time
    except TypeError as exc:
        raise ValueError(
            "start_time and end_time must use the same timezone awareness"
        ) from exc
    if invalid:
        raise ValueError("end_time must be later than start_time")


class ScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: UUID
    driver_id: UUID
    # Both links are documented as nullable; a schedule does not have to be
    # linked to a trip or a booking yet (DATABASE.md §4.3).
    trip_id: Optional[UUID] = None
    booking_id: Optional[UUID] = None
    start_time: datetime
    end_time: datetime
    # Schedule status values are unresolved (DATABASE.md §9). No default is
    # invented; the caller supplies the status string.
    status: str = Field(..., min_length=1, max_length=20)
    include_deadhead: bool = False

    @field_validator("status", mode="before")
    @classmethod
    def normalize_schedule_status(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_status(v)

    @model_validator(mode="after")
    def validate_window(self):
        _validate_window(self.start_time, self.end_time)
        return self


class ScheduleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    trip_id: Optional[UUID] = None
    booking_id: Optional[UUID] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    include_deadhead: Optional[bool] = None

    @model_validator(mode="after")
    def validate_update(self):
        non_nullable = {
            "vehicle_id",
            "driver_id",
            "start_time",
            "end_time",
            "include_deadhead",
        }
        for field in non_nullable & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        _validate_window(self.start_time, self.end_time)
        return self


class ScheduleStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # No allowed values or transition rules are enforced because schedule
    # statuses are not finalized by the business (DATABASE.md §9).
    status: str = Field(..., min_length=1, max_length=20)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_schedule_status(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_status(v)


class ScheduleResponse(BaseModel):
    id: UUID
    vehicle_id: UUID
    driver_id: UUID
    trip_id: Optional[UUID] = None
    booking_id: Optional[UUID] = None
    vehicle_license_plate: Optional[str] = None
    driver_name: Optional[str] = None
    start_time: datetime
    end_time: datetime
    status: str
    include_deadhead: bool
    created_at: datetime
    updated_at: datetime


class ScheduleListResponse(BaseModel):
    items: list[ScheduleResponse]
    total: int
    skip: int
    limit: int
