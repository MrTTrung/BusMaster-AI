"""Social Mobility API shapes (contract: API_INTEGRATION_CONTRACT.md §19).
Public shapes are allowlists: no coordinates, plate, phone, e-mail or user id."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.showcase import ShowcaseDriver, ShowcaseVehicle

FeedStatus = Literal["SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED"]
GpsStatus = Literal["LIVE", "STALE", "NO_SIGNAL"]
ReportReason = Literal["SPAM", "ABUSE", "PRIVACY", "IMPERSONATION", "OTHER"]
ReportStatus = Literal["OPEN", "ACTIONED", "DISMISSED"]
NO_NUL = r"^[^\x00]*$"  # PostgreSQL text cannot hold NUL: refuse it as input (422), not as a server error
MAX_SKIP = 1_000_000  # keeps an absurd offset out of the bigint of the database


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PostRoute(_Out):
    id: UUID
    code: str
    name: str


class PostVehicle(_Out):
    vehicle_type: str
    seat_capacity: int
    profile_id: Optional[UUID] = None
    headline: Optional[str] = None


class PostDriver(_Out):
    profile_id: UUID
    display_name: str


class PostStop(_Out):
    stop_order: int
    stop_id: UUID
    name: str
    address: str
    planned_time: datetime
    allow_pickup: bool
    allow_dropoff: bool
    arrived_at: Optional[datetime] = None
    departed_at: Optional[datetime] = None
    eta: Optional[datetime] = None


class BookingHint(_Out):
    from_stop_id: UUID
    to_stop_id: UUID
    day: datetime


class ViewerState(_Out):
    liked: bool
    saved: bool
    my_booking_id: Optional[UUID] = None


class Operator(_Out):
    name: str
    slug: Optional[str] = None  # demo companies only
    is_demo: bool = False


class TripPost(_Out):
    id: UUID
    status: Literal["SCHEDULED", "OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
    departure_time: datetime
    arrival_time: datetime
    actual_start: Optional[datetime] = None
    actual_end: Optional[datetime] = None
    operator: Operator
    route: PostRoute
    vehicle: PostVehicle
    driver: Optional[PostDriver] = None
    stops: list[PostStop]
    delay_minutes: Optional[int] = None
    seats_available: Optional[int] = None
    booking_hint: Optional[BookingHint] = None
    gps_status: Optional[GpsStatus] = None
    last_position_at: Optional[datetime] = None
    like_count: int
    comment_count: int
    viewer: Optional[ViewerState] = None
    interactive: bool = True  # demo network: False on a trip of another demo company


class FeedPage(_Out):
    items: list[TripPost]
    total: int
    skip: int
    limit: int


class FilterRoute(_Out):
    id: UUID
    code: str
    name: str


class FilterOperator(_Out):
    slug: str
    name: str


class FeedFilters(_Out):
    routes: list[FilterRoute]
    vehicle_types: list[str]
    operators: list[FilterOperator] = []  # demo network only


class Toggle(_Out):
    active: bool
    count: int


class Author(_Out):
    label: str
    kind: Literal["CUSTOMER", "DRIVER", "OPERATOR"]
    avatar: Optional[str] = None  # seeded demo accounts only


class CommentOut(_Out):
    id: UUID
    ride_trip_id: UUID
    parent_id: Optional[UUID] = None
    body: Optional[str] = None
    status: Literal["VISIBLE", "HIDDEN", "DELETED"]
    author: Author
    created_at: datetime
    edited_at: Optional[datetime] = None
    reply_count: int = 0
    is_mine: bool = False


class CommentThread(CommentOut):
    replies: list[CommentOut] = []


class CommentPage(_Out):
    items: list[CommentThread]
    total: int
    skip: int
    limit: int


class MyComment(CommentOut):
    moderation_reason: Optional[str] = None


class CommentIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=1000, pattern=NO_NUL)
    parent_id: Optional[UUID] = None

    @field_validator("body")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Comment is empty")
        return v


class CommentEdit(BaseModel):
    body: str = Field(..., min_length=1, max_length=1000, pattern=NO_NUL)


class ReportIn(BaseModel):
    reason: ReportReason
    note: Optional[str] = Field(None, max_length=500, pattern=NO_NUL)


class HideIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500, pattern=NO_NUL)

    @field_validator("reason")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("A reason is required")
        return v


class ReportComment(_Out):
    id: UUID
    body: str
    status: str
    moderation_reason: Optional[str] = None
    author: Optional[Author] = None
    created_at: datetime


class ReportTrip(_Out):
    id: UUID
    departure_time: datetime
    branch_id: UUID


class ReportOut(_Out):
    id: UUID
    reason: ReportReason
    note: Optional[str] = None
    status: ReportStatus
    created_at: datetime
    handled_at: Optional[datetime] = None
    comment: ReportComment
    trip: ReportTrip


class ModerationResult(_Out):
    id: UUID
    status: str


class TripCounts(_Out):
    upcoming: int
    running: int
    completed: int


class OperatorProfile(_Out):
    name: str
    slug: Optional[str] = None  # demo companies only
    is_demo: bool
    follower_count: int
    vehicle_count: int
    driver_count: int
    trips: TripCounts
    rating_avg: Optional[float] = None
    rating_count: int
    is_following: Optional[bool] = None


class OperatorDetail(OperatorProfile):
    vehicles: list[ShowcaseVehicle]
    drivers: list[ShowcaseDriver]


class Member(_Out):
    name: str
    role: Literal["ADMIN", "STAFF", "DRIVER", "CUSTOMER"]
    area: str
    bio: str
    avatar: str
    operator: Operator
    joined_at: datetime


class NotificationOut(_Out):
    id: UUID
    kind: str
    title: str
    body: Optional[str] = None
    link: Optional[str] = None
    ride_trip_id: Optional[UUID] = None
    created_at: datetime
    read_at: Optional[datetime] = None


class NotificationPage(_Out):
    items: list[NotificationOut]
    total: int
    skip: int
    limit: int


class UnreadCount(_Out):
    unread: int
