"""Booking analytics DTOs (TASK 20). ADMIN/STAFF only, aggregates first.

Money is a Decimal serialised as a string, like every other money field
(TASK 18 BUG-05). Dates are Asia/Ho_Chi_Minh calendar dates (D-09).
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_RANGE_DAYS = 366
DateBasis = Literal["created", "departure"]


class AnalyticsPeriod(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_from: Optional[date] = None
    date_to: Optional[date] = None
    # created: when the booking was made. departure: when the trip leaves.
    basis: DateBasis = "created"

    @model_validator(mode="after")
    def check_range(self):
        if self.date_from and self.date_to:
            if self.date_to < self.date_from:
                raise ValueError("date_to must not be earlier than date_from")
            if (self.date_to - self.date_from).days + 1 > MAX_RANGE_DAYS:
                raise ValueError(f"the period must not exceed {MAX_RANGE_DAYS} days")
        return self


class CountItem(BaseModel):
    key: str
    label: str
    count: int


class DayCount(BaseModel):
    date: date
    count: int


class PriceByStatus(BaseModel):
    status: str
    quoted_count: int
    quoted_sum: Decimal
    confirmed_count: int
    confirmed_sum: Decimal


class BookingBrief(BaseModel):
    """Operational row for staff. No customer name, phone or e-mail."""

    id: UUID
    status: str
    created_at: datetime
    departure_time: datetime
    pickup_address: str
    destination: str
    passenger_count: int
    requested_seat_capacity: int


class ConflictPair(BaseModel):
    trip_id: UUID
    other_trip_id: UUID
    shared: Literal["vehicle", "driver", "vehicle+driver"]
    departure_time: datetime


class AnalyticsFlag(BaseModel):
    kind: str
    label: str
    count: int
    explanation: str
    booking_ids: list[UUID] = []


class BookingAnalyticsResponse(BaseModel):
    date_from: date
    date_to: date
    basis: DateBasis
    timezone: str = "Asia/Ho_Chi_Minh"
    generated_at: datetime

    total_bookings: int
    passengers_total: int
    passengers_avg: Optional[Decimal] = None
    by_status: list[CountItem]
    by_day: list[DayCount]
    by_weekday: list[CountItem]
    by_departure_hour: list[CountItem]
    seat_demand: list[CountItem]
    vehicle_type_demand: list[CountItem]
    price_by_status: list[PriceByStatus]
    confirmed_price_sum_excluding_cancelled: Decimal

    # Point-in-time operational state (not limited to the period).
    pending_total: int
    pending_oldest: list[BookingBrief]
    upcoming_without_trip_total: int
    upcoming_without_trip: list[BookingBrief]
    trip_conflicts: list[ConflictPair]
    flags: list[AnalyticsFlag]
    notes: list[str]


class BookingAnalyticsQuestion(AnalyticsPeriod):
    question: str = Field(..., min_length=3, max_length=500)


class CitedMetric(BaseModel):
    key: str
    label: str
    value: str


class PeriodComparison(BaseModel):
    """The previous period of the same length and basis (TASK 23 Phase 3).

    Counts come from the same fixed queries as the current period. A change
    is plain arithmetic on those counts; percent_change is null when the
    previous count is 0 (no ratio is invented).
    """

    date_from: date
    date_to: date
    basis: DateBasis
    total_bookings: int
    passengers_total: int
    by_status: list[CountItem]
    total_change: int
    total_percent_change: Optional[Decimal] = None


class BookingAnalyticsAnswer(BaseModel):
    question: str
    answer: str
    answerable: bool
    cited_metrics: list[CitedMetric]
    # Numbers in the answer that do not appear in the data sent to the model.
    unverified_numbers: list[str]
    follow_up_questions: list[str]
    analytics: BookingAnalyticsResponse
    # TASK 23: what the comparison metrics were computed from.
    previous_period: Optional[PeriodComparison] = None
    model: str
