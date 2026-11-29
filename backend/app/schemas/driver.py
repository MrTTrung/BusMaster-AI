from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.validators import normalize_phone


def normalize_license_number(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip().upper()
    if not normalized:
        raise ValueError("License number must not be empty")
    return normalized


def normalize_status(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("Status must not be empty")
    return normalized


class DriverCreate(BaseModel):
    user_id: UUID
    license_number: str = Field(..., min_length=3, max_length=50)
    license_class: str = Field(..., min_length=1, max_length=10)
    license_expiry: date
    # Status values are unresolved in DATABASE.md §9. Keep the existing
    # default for compatibility but do not treat it as a business enum.
    status: str = Field(default="ACTIVE", max_length=20)
    phone: Optional[str] = Field(default=None, max_length=20)

    @field_validator("license_number", mode="before")
    @classmethod
    def normalize_license(cls, v: Optional[str]) -> Optional[str]:
        return normalize_license_number(v)

    @field_validator("license_class", mode="before")
    @classmethod
    def normalize_license_class(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not isinstance(v, str):
            return v
        normalized = v.strip()
        if not normalized:
            raise ValueError("License class must not be empty")
        return normalized

    @field_validator("status", mode="before")
    @classmethod
    def normalize_driver_status(cls, v: Optional[str]) -> Optional[str]:
        return normalize_status(v)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_driver_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone(v)


class DriverUpdate(BaseModel):
    license_number: Optional[str] = Field(None, min_length=3, max_length=50)
    license_class: Optional[str] = Field(None, min_length=1, max_length=10)
    license_expiry: Optional[date] = None
    status: Optional[str] = Field(None, max_length=20)
    phone: Optional[str] = Field(None, max_length=20)

    @field_validator("license_number", mode="before")
    @classmethod
    def normalize_license(cls, v: Optional[str]) -> Optional[str]:
        return normalize_license_number(v)

    @field_validator("license_class", mode="before")
    @classmethod
    def normalize_license_class(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not isinstance(v, str):
            return v
        normalized = v.strip()
        if not normalized:
            raise ValueError("License class must not be empty")
        return normalized

    @field_validator("status", mode="before")
    @classmethod
    def normalize_driver_status(cls, v: Optional[str]) -> Optional[str]:
        return normalize_status(v)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_driver_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone(v)


class DriverStatusUpdate(BaseModel):
    # No allowed values or transition rules are enforced because the
    # business has not finalized driver statuses (DATABASE.md §9).
    status: str = Field(..., min_length=1, max_length=20)

    @field_validator("status", mode="before")
    @classmethod
    def normalize_driver_status(cls, v: Optional[str]) -> Optional[str]:
        return normalize_status(v)


class DriverResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    license_number: str
    license_class: str
    license_expiry: date
    status: str
    created_at: datetime
    updated_at: datetime


class DriverListResponse(BaseModel):
    items: list[DriverResponse]
    total: int
    skip: int
    limit: int
