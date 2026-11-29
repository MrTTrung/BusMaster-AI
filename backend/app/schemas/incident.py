from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

IncidentType = Literal[
    "VEHICLE",
    "DRIVER",
    "PASSENGER",
    "ROUTE",
    "OTHER",
]
IncidentCategory = Literal[
    "COLLISION",
    "BREAKDOWN",
    "SEVERE_TRAFFIC",
    "CUSTOMER_LATE",
    "OTHER",
]

_REQUIRED_UPDATE_FIELDS = {
    "incident_type",
    "category",
    "description",
    "occurred_at",
}


def _normalize_enum(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip().upper()
    if not normalized:
        raise ValueError("Value must not be empty")
    return normalized


def _normalize_description(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("Description must not be empty")
    return normalized


class TripIncidentCreate(BaseModel):
    """Incident body for the documented trip-reporting endpoint."""

    model_config = ConfigDict(extra="forbid")

    incident_type: IncidentType
    category: IncidentCategory
    description: str = Field(..., min_length=1, max_length=5000)
    occurred_at: Optional[datetime] = None

    @field_validator("incident_type", "category", mode="before")
    @classmethod
    def normalize_enum(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_enum(value)

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_description(value)


class IncidentCreate(TripIncidentCreate):
    """General incident body.

    All links are optional so independent incidents are supported. Severity
    and status are not accepted because the documentation does not define
    them.
    """

    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    trip_id: Optional[UUID] = None
    schedule_id: Optional[UUID] = None


class IncidentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    incident_type: Optional[IncidentType] = None
    category: Optional[IncidentCategory] = None
    description: Optional[str] = Field(None, min_length=1, max_length=5000)
    occurred_at: Optional[datetime] = None
    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    trip_id: Optional[UUID] = None
    schedule_id: Optional[UUID] = None

    @field_validator("incident_type", "category", mode="before")
    @classmethod
    def normalize_enum(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_enum(value)

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_description(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        for field in _REQUIRED_UPDATE_FIELDS & self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class IncidentResponse(BaseModel):
    id: UUID
    incident_type: str
    category: str
    description: str
    occurred_at: datetime
    vehicle_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    trip_id: Optional[UUID] = None
    schedule_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class IncidentListResponse(BaseModel):
    items: list[IncidentResponse]
    total: int
    skip: int
    limit: int
