"""Driver and vehicle public profiles (SM-D2). Contract: API_INTEGRATION_CONTRACT.md §16.5."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProfileStatus = Literal["DRAFT", "PENDING_REVIEW", "APPROVED", "REJECTED"]

# Public text must not carry contact data (decision SM-04): e-mail addresses
# and phone-like digit runs (9+ digits, spaces/dots/dashes allowed between).
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?:\+?\d[\s.\-]?){9,}")


def no_contact_data(value: Optional[str]) -> Optional[str]:
    if value and (_EMAIL.search(value) or _PHONE.search(value)):
        raise ValueError("Public text must not contain a phone number or an e-mail address")
    return value


def _clean_list(values: list[str], max_items: int, max_len: int) -> list[str]:
    cleaned: list[str] = []
    for v in values:
        v = v.strip()
        if not v:
            continue
        if len(v) > max_len:
            raise ValueError(f"each item is at most {max_len} characters")
        no_contact_data(v)
        if v.lower() not in {c.lower() for c in cleaned}:
            cleaned.append(v)
    if len(cleaned) > max_items:
        raise ValueError(f"at most {max_items} items")
    return cleaned


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VehicleProfileIn(_In):
    headline: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=4000)
    amenities: list[str] = Field(default_factory=list)

    @field_validator("headline", "description")
    @classmethod
    def _text(cls, v: Optional[str]) -> Optional[str]:
        return no_contact_data(v or None)

    @field_validator("amenities")
    @classmethod
    def _amenities(cls, v: list[str]) -> list[str]:
        return _clean_list(v, 20, 60)


class DriverProfileIn(_In):
    display_name: Optional[str] = Field(default=None, max_length=80)
    bio: Optional[str] = Field(default=None, max_length=2000)
    years_experience: Optional[int] = Field(default=None, ge=0, le=60)
    languages: list[str] = Field(default_factory=list)

    @field_validator("display_name", "bio")
    @classmethod
    def _text(cls, v: Optional[str]) -> Optional[str]:
        return no_contact_data(v or None)

    @field_validator("languages")
    @classmethod
    def _languages(cls, v: list[str]) -> list[str]:
        return _clean_list(v, 10, 40)


class RejectIn(_In):
    reason: str = Field(min_length=5, max_length=1000)


class ProfileResponse(BaseModel):
    """Staff/owner view: working copy, workflow state and the approved snapshot."""

    id: UUID
    kind: Literal["vehicle", "driver"]
    subject_id: UUID          # vehicle_id or driver_id
    subject_label: str        # plate (vehicle) or account name (driver): staff/owner view only
    content: dict[str, Any]
    status: ProfileStatus
    published: Optional[dict[str, Any]] = None
    published_at: Optional[datetime] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    review_note: Optional[str] = None
    has_unpublished_changes: bool
    updated_at: datetime
