from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _validate_dates(start_date: date, end_date: date) -> None:
    if end_date < start_date:
        raise ValueError("end_date must not be earlier than start_date")


def _normalize_type(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("maintenance_type must not be empty")
    return normalized


class MaintenanceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    maintenance_type: str = Field(..., min_length=1, max_length=50)
    start_date: date
    end_date: date
    odometer: Optional[Decimal] = Field(
        None, ge=0, max_digits=10, decimal_places=2
    )
    cost: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    description: Optional[str] = Field(None, max_length=5000)
    next_due_date: Optional[date] = None

    @field_validator("maintenance_type", mode="before")
    @classmethod
    def normalize_type(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_type(value)

    @model_validator(mode="after")
    def validate_dates(self):
        _validate_dates(self.start_date, self.end_date)
        return self


class MaintenanceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    maintenance_type: Optional[str] = Field(None, min_length=1, max_length=50)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    odometer: Optional[Decimal] = Field(
        None, ge=0, max_digits=10, decimal_places=2
    )
    cost: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    description: Optional[str] = Field(None, max_length=5000)
    next_due_date: Optional[date] = None

    @field_validator("maintenance_type", mode="before")
    @classmethod
    def normalize_type(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_type(value)

    @model_validator(mode="after")
    def validate_update(self):
        for field in {"maintenance_type", "start_date", "end_date"} & (
            self.model_fields_set
        ):
            if getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        if self.start_date is not None and self.end_date is not None:
            _validate_dates(self.start_date, self.end_date)
        return self


class MaintenanceResponse(BaseModel):
    id: UUID
    vehicle_id: UUID
    maintenance_type: str
    start_date: date
    end_date: date
    odometer: Optional[Decimal] = None
    cost: Optional[Decimal] = None
    description: Optional[str] = None
    next_due_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class MaintenanceListResponse(BaseModel):
    items: list[MaintenanceResponse]
    total: int
    skip: int
    limit: int
