"""Public showcase (SM-E1). Allowlist DTOs only: no plate (D-13), phone,
e-mail, licence number, documents or internal user id. Ids are profile ids."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel

from app.schemas.review import PublicReview


class ShowcaseVehicle(BaseModel):
    id: UUID
    headline: str
    description: Optional[str] = None
    amenities: list[str]
    vehicle_type: str
    seat_capacity: int
    brand: Optional[str] = None
    model: Optional[str] = None
    manufacture_year: Optional[int] = None
    rating_avg: Optional[float] = None
    rating_count: int
    published_at: datetime
    is_demo: bool = False


class ShowcaseVehicleDetail(ShowcaseVehicle):
    reviews: list[PublicReview]


class ShowcaseDriver(BaseModel):
    id: UUID
    display_name: str
    bio: Optional[str] = None
    years_experience: Optional[int] = None
    languages: list[str]
    rating_avg: Optional[float] = None
    rating_count: int
    published_at: datetime
    is_demo: bool = False
    avatar: Optional[str] = None  # drawing number of a fictional demo driver


class ShowcaseDriverDetail(ShowcaseDriver):
    reviews: list[PublicReview]
