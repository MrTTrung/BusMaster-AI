from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.validators import normalize_phone


def _normalize_full_name(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    if not normalized:
        raise ValueError("Full name must not be empty")
    return normalized


def _normalize_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    return normalized or None


def _normalize_email(value: Optional[str]) -> Optional[str]:
    if value is None or not isinstance(value, str):
        return value
    normalized = value.strip()
    return normalized or None


class CustomerCreate(BaseModel):
    # Nullable by design: guests may exist without an account.
    user_id: Optional[UUID] = None
    full_name: str = Field(..., min_length=2, max_length=255)
    phone: str = Field(..., min_length=10, max_length=50)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    # Loyalty classification values are not finalized in the documentation.
    # Keep this as free-form text; do not enforce an invented enum.
    loyalty_class: Optional[str] = Field(default=None, max_length=20)
    notes: Optional[str] = None

    @field_validator("full_name", mode="before")
    @classmethod
    def normalize_full_name(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_full_name(v)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_customer_phone(cls, v: Optional[str]) -> Optional[str]:
        return normalize_phone(v)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_customer_email(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_email(v)

    @field_validator("loyalty_class", mode="before")
    @classmethod
    def normalize_loyalty_class(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)


class CustomerUpdate(BaseModel):
    # A guest customer can later be linked to an existing user account.
    # This never creates a user.
    user_id: Optional[UUID] = None
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    phone: Optional[str] = Field(None, min_length=10, max_length=50)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    loyalty_class: Optional[str] = Field(default=None, max_length=20)
    notes: Optional[str] = None

    @field_validator("full_name", mode="before")
    @classmethod
    def normalize_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            raise ValueError("Full name must not be null")
        return _normalize_full_name(v)

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_customer_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            raise ValueError("Phone number must not be null")
        return normalize_phone(v)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_customer_email(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_email(v)

    @field_validator("loyalty_class", mode="before")
    @classmethod
    def normalize_loyalty_class(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: Optional[UUID] = None
    full_name: str
    phone: str
    email: Optional[str] = None
    loyalty_class: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CustomerListResponse(BaseModel):
    items: list[CustomerResponse]
    total: int
    skip: int
    limit: int
