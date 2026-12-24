"""Reviews (SM-E2). Contract: API_INTEGRATION_CONTRACT.md §16.6."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.profile import no_contact_data

Source = Literal["ride", "charter"]
Subject = Literal["VEHICLE", "DRIVER"]


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: Source
    source_id: UUID
    subject: Subject
    rating: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def _comment(cls, v: Optional[str]) -> Optional[str]:
        return no_contact_data(v or None)


class HideIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=5, max_length=1000)


class EligibleTrip(BaseModel):
    source: Source
    source_id: UUID
    title: str
    completed_at: Optional[datetime] = None
    vehicle_reviewed: bool
    driver_reviewed: bool


class ReviewResponse(BaseModel):
    """Owner and staff view."""

    id: UUID
    subject_type: Subject
    subject_label: str
    source: Source
    source_id: UUID
    rating: int
    comment: Optional[str] = None
    status: Literal["VISIBLE", "HIDDEN"]
    hidden_reason: Optional[str] = None
    created_at: datetime


class PublicReview(BaseModel):
    """Public allowlist: no customer name, no booking or user id."""

    rating: int
    comment: Optional[str] = None
    created_at: datetime
