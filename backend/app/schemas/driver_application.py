"""Driver membership application schemas (TASK 21)."""

from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.driver import normalize_license_number


class DriverApplicationCreate(BaseModel):
    """Sent by the applicant. Name and phone are copied from the account; the
    status is always PENDING. Unknown fields (status, role, user_id...) -> 422."""

    model_config = ConfigDict(extra="forbid")

    license_number: str = Field(..., min_length=3, max_length=50)
    license_class: str = Field(..., min_length=1, max_length=10)
    license_expiry: date
    experience_years: int = Field(..., ge=0, le=60)
    note: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("license_number", mode="before")
    @classmethod
    def clean_license(cls, value):
        return normalize_license_number(value)

    @field_validator("license_class", mode="before")
    @classmethod
    def clean_class(cls, value):
        if isinstance(value, str):
            value = value.strip().upper()
            if not value:
                raise ValueError("Hạng giấy phép không được để trống")
        return value

    @field_validator("license_expiry")
    @classmethod
    def not_expired(cls, value: date) -> date:
        if value <= date.today():
            raise ValueError("Giấy phép lái xe đã hết hạn")
        return value

    @field_validator("note", mode="before")
    @classmethod
    def clean_note(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class DriverApplicationApprove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: Optional[str] = Field(default=None, max_length=1000)


class DriverApplicationReject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., max_length=1000)

    @field_validator("reason")
    @classmethod
    def reason_required(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Lý do từ chối phải có ít nhất 5 ký tự")
        return value


class DriverApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    full_name: str
    phone: str
    license_number: str
    license_class: str
    license_expiry: date
    experience_years: int
    note: Optional[str] = None
    status: str
    decision_reason: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    driver_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    # ADMIN view only (the applicant does not see which admin reviewed).
    applicant_email: Optional[str] = None
    applicant_role: Optional[str] = None
    reviewer_name: Optional[str] = None


class DriverApplicationListResponse(BaseModel):
    items: list[DriverApplicationResponse]
    total: int
    skip: int
    limit: int
