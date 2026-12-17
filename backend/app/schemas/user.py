"""User management schemas (TASK 19, D-14: ADMIN creates staff and driver
accounts and assigns roles)."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.validators import normalize_phone

# Roles an ADMIN may create or assign. CUSTOMER accounts are not provisioned
# here: customer registration is still an OPEN decision (D-14).
ASSIGNABLE_ROLES = ("ADMIN", "STAFF", "DRIVER")
ALL_ROLES = ("ADMIN", "STAFF", "DRIVER", "CUSTOMER")
MIN_PASSWORD_LENGTH = 8
BCRYPT_MAX_PASSWORD_BYTES = 72


def _normalize_name(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("Full name must not be empty")
    return cleaned


def _normalize_role(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    role = value.strip().upper()
    if role == "CUSTOMER":
        raise ValueError(
            "CUSTOMER accounts cannot be created or assigned here: "
            "customer registration is not decided yet (D-14)"
        )
    if role not in ASSIGNABLE_ROLES:
        raise ValueError(f"Role must be one of {', '.join(ASSIGNABLE_ROLES)}")
    return role


def _normalize_email(value: Optional[str]) -> Optional[str]:
    return value.strip().lower() if value is not None else None


class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=20)
    role: str
    password: str = Field(..., min_length=MIN_PASSWORD_LENGTH)
    is_active: bool = True

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value):
        return _normalize_name(value)

    @field_validator("role")
    @classmethod
    def clean_role(cls, value):
        return _normalize_role(value)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        return _normalize_email(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value):
        return normalize_phone(value)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
            raise ValueError(f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes")
        if not value.strip():
            raise ValueError("Password must not be blank")
        return value


class UserUpdate(BaseModel):
    """Partial update; a key that is not sent is left unchanged. The password
    is not changed here."""

    full_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    role: Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value):
        return _normalize_name(value)

    @field_validator("role")
    @classmethod
    def clean_role(cls, value):
        return _normalize_role(value)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        return _normalize_email(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value):
        return normalize_phone(value)


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    driver_id: Optional[UUID] = None
    customer_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class UserListResponse(BaseModel):
    items: list[UserAdminResponse]
    total: int
    skip: int
    limit: int
