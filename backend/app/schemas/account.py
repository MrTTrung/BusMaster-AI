"""Self-service account schemas (TASK 21): public registration, own profile,
password change.

Every request model forbids unknown fields, so a client cannot send ``role``,
``is_active``, ``user_id`` or a status and have it applied (mass assignment).
Public registration always creates a CUSTOMER: the role is set by the server.
The password policy is the existing one (schemas/user.py, TASK 19).
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.user import BCRYPT_MAX_PASSWORD_BYTES, MIN_PASSWORD_LENGTH
from app.schemas.validators import normalize_phone


def canonical_phone(phone: Optional[str]) -> Optional[str]:
    """+84xxxxxxxxx and 0xxxxxxxxx are the same number (matches the DB index)."""
    if phone is None:
        return None
    return "0" + phone[3:] if phone.startswith("+84") else phone


def check_password_policy(value: str) -> str:
    if not value.strip():
        raise ValueError("Mật khẩu không được để trống")
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự")
    if len(value.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
        raise ValueError(f"Mật khẩu tối đa {BCRYPT_MAX_PASSWORD_BYTES} byte")
    return value


def _clean_name(value: str) -> str:
    cleaned = " ".join(str(value).split())
    if len(cleaned) < 2:
        raise ValueError("Họ và tên phải có ít nhất 2 ký tự")
    return cleaned


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., max_length=255)
    email: EmailStr = Field(..., max_length=255)
    phone: str = Field(..., max_length=20)
    password: str = Field(..., max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_phone(value)

    @field_validator("password")
    @classmethod
    def password_policy(cls, value: str) -> str:
        return check_password_policy(value)


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_policy(cls, value: str) -> str:
        return check_password_policy(value)


class MyProfileUpdate(BaseModel):
    """Only these fields can be changed by the account owner. Email is the
    login identifier and stays unchanged here."""

    model_config = ConfigDict(extra="forbid")

    full_name: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=20)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else _clean_name(value)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: Optional[str]) -> Optional[str]:
        return normalize_phone(value)


class MyProfileResponse(BaseModel):
    id: UUID
    full_name: str
    email: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    customer_id: Optional[UUID] = None
