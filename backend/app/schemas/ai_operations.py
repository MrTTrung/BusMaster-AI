"""Operations copilot DTOs (TASK 23 Phase 2 and Phase 4). ADMIN/STAFF only.

Every number and list in ``OperationsSnapshot`` comes from fixed, read-only
queries. The AI answer separates backend facts (cited metrics, with the
backend's own values) from the model's insights, suggestions and the points
it cannot conclude. Nothing here writes data.
"""

from datetime import date, datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

HORIZON_MIN_DAYS = 1
HORIZON_MAX_DAYS = 31


class OpsMetric(BaseModel):
    key: str
    label: str
    value: str


class OpsCount(BaseModel):
    key: str
    count: int


class OpsVehicleIssue(BaseModel):
    vehicle_id: UUID
    license_plate: str
    vehicle_type: str
    seat_capacity: int
    status: str
    reasons: list[str]


class OpsMaintenanceItem(BaseModel):
    vehicle_id: UUID
    license_plate: str
    maintenance_type: str
    start_date: date
    end_date: date
    next_due_date: Optional[date] = None
    # ongoing: dates include today. upcoming: starts inside the window.
    # due / overdue: next_due_date inside the window / already past.
    state: Literal["ongoing", "upcoming", "due", "overdue"]


class OpsIncidentItem(BaseModel):
    """No description (free text may hold personal data); open the incident page for details."""

    id: UUID
    incident_type: str
    category: str
    occurred_at: datetime
    license_plate: Optional[str] = None
    driver_name: Optional[str] = None


class OpsDriverIssue(BaseModel):
    driver_id: UUID
    full_name: Optional[str] = None
    status: str
    license_class: str
    license_expiry: date
    trips_in_window: int
    reasons: list[str]


class OpsTripIssue(BaseModel):
    trip_id: UUID
    booking_id: UUID
    trip_status: str
    departure_time: datetime
    return_time: Optional[datetime] = None
    # The end that is really known; null = unknown (see OpsConflict.end_time).
    end_time: Optional[datetime] = None
    license_plate: str
    driver_name: Optional[str] = None
    reasons: list[str]


class OpsConflict(BaseModel):
    trip_id: UUID
    other_trip_id: UUID
    shared: Literal["vehicle", "driver", "vehicle+driver"]
    departure_time: datetime
    # null: the booking has no valid return time, so the vehicle and driver
    # stay held until one is entered. Never filled with another time.
    end_time: Optional[datetime] = None
    other_departure_time: datetime
    other_end_time: Optional[datetime] = None
    license_plate: str
    other_license_plate: str
    driver_name: Optional[str] = None
    other_driver_name: Optional[str] = None


class OpsVehicleLoad(BaseModel):
    vehicle_id: UUID
    license_plate: str
    trips_in_window: int


class OperationsSnapshot(BaseModel):
    generated_at: datetime
    timezone: str = "Asia/Ho_Chi_Minh"
    horizon_days: int
    window_start: datetime
    window_end: datetime
    incidents_since: datetime

    metrics: list[OpsMetric]
    vehicles_by_status: list[OpsCount]
    drivers_by_status: list[OpsCount]
    trips_by_status: list[OpsCount]
    bookings_by_status: list[OpsCount]

    vehicle_issues: list[OpsVehicleIssue]
    maintenance: list[OpsMaintenanceItem]
    incidents: list[OpsIncidentItem]
    driver_issues: list[OpsDriverIssue]
    trip_issues: list[OpsTripIssue]
    conflicts: list[OpsConflict]
    vehicle_load: list[OpsVehicleLoad]
    notes: list[str]


class OperationsQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=3, max_length=500)
    horizon_days: int = Field(default=7, ge=HORIZON_MIN_DAYS, le=HORIZON_MAX_DAYS)


class OpsSuggestion(BaseModel):
    text: str
    reason: str


class OperationsAnswer(BaseModel):
    question: str
    answer: str
    answerable: bool
    # Backend values for the metric keys the model cited (facts).
    facts: list[OpsMetric]
    # The model's reading of those facts.
    insights: list[str]
    # Proposed next steps; a person decides and acts through the normal screens.
    suggestions: list[OpsSuggestion]
    # What the data cannot settle.
    insufficient_data: list[str]
    unverified_numbers: list[str]
    snapshot: OperationsSnapshot
    model: str
    requires_human_action: bool = True


# ---- Phase 4: scheduling conflicts and alternatives ------------------------------


class AltVehicle(BaseModel):
    vehicle_id: UUID
    license_plate: str
    vehicle_type: str
    seat_capacity: int
    score: int
    warnings: list[str]
    reason: str


class AltDriver(BaseModel):
    driver_id: UUID
    full_name: str
    license_class: str
    license_expiry: date
    reason: str


class ConflictResolution(BaseModel):
    """Rule-based alternatives for ONE trip of a conflicting pair. Not applied."""

    trip_id: UUID
    booking_id: UUID
    departure_time: datetime
    # null = unknown; no alternatives are listed then.
    end_time: Optional[datetime] = None
    required_seats: int
    replace: Literal["vehicle", "driver", "vehicle+driver"]
    vehicle_alternatives: list[AltVehicle]
    driver_alternatives: list[AltDriver]
    notes: list[str]


class SchedulingConflictItem(BaseModel):
    """One trip to re-plan: either half of a conflicting pair, or a trip whose
    assigned vehicle/driver is not in an active status."""

    kind: Literal["conflict", "resource_status"]
    conflict: Optional[OpsConflict] = None
    reasons: list[str]
    resolution: ConflictResolution


class SchedulingReport(BaseModel):
    generated_at: datetime
    horizon_days: int
    window_start: datetime
    window_end: datetime
    items: list[SchedulingConflictItem]
    notes: list[str]
    requires_human_action: bool = True
