"""User management schemas (TASK 19, D-14: ADMIN creates staff and driver
accounts and assigns roles)."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.validators import normalize_phone

# Roles an ADMIN may create accounts with. CUSTOMER accounts come from public
# registration (TASK 21, owner decision on D-14), not from this API.
ASSIGNABLE_ROLES = ("ADMIN", "STAFF", "DRIVER")
ALL_ROLES = ("ADMIN", "STAFF", "DRIVER", "CUSTOMER")
# An ADMIN may change an existing account to any role, CUSTOMER included
# (TASK 21, option B), with a recorded reason.
ROLE_CHANGE_TARGETS = ALL_ROLES
MIN_PASSWORD_LENGTH = 8
BCRYPT_MAX_PASSWORD_BYTES = 72


def _normalize_name(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("Full name must not be empty")
    return cleaned


def _normalize_role(value: Optional[str], allowed: tuple[str, ...] = ASSIGNABLE_ROLES) -> Optional[str]:
    if value is None:
        return None
    role = value.strip().upper()
    if role == "CUSTOMER" and "CUSTOMER" not in allowed:
        raise ValueError(
            "CUSTOMER accounts are created by public registration, not by an ADMIN"
        )
    if role not in allowed:
        raise ValueError(f"Role must be one of {', '.join(allowed)}")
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
    # Required when ``role`` changes (TASK 21): stored in the audit log.
    role_change_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value):
        return _normalize_name(value)

    @field_validator("role")
    @classmethod
    def clean_role(cls, value):
        return _normalize_role(value, ROLE_CHANGE_TARGETS)

    @field_validator("role_change_reason")
    @classmethod
    def clean_reason(cls, value):
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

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


class UserBranchUpdate(BaseModel):
    """SM-A2: assign a STAFF account to a branch, or clear it with null."""

    model_config = ConfigDict(extra="forbid")

    branch_id: Optional[UUID] = None


class UserAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    branch_id: Optional[UUID] = None
    driver_id: Optional[UUID] = None
    customer_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime


class UserListResponse(BaseModel):
    items: list[UserAdminResponse]
    total: int
    skip: int
    limit: int
