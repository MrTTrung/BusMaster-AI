"""Advisory vehicle/driver availability for the AI assistant (TASK 17).

Rule approved by the project owner for TASK 17 ("trùng giờ, chỉ tư vấn"):

- A vehicle or driver is busy when it has a trip or a schedule whose time
  window overlaps the requested window, unless that trip/schedule status is
  CANCELLED. No buffer/rest gap is applied (OPEN Q6 is still unresolved).
- A trip's window is its booking's departure_time .. return_time (departure
  only when there is no return time). A schedule's window is start..end.
- Windows overlap when other.start <= window.end and other.end >= window.start.
- A vehicle is a candidate when it is active, status AVAILABLE, has at least
  the required seats and is not busy.
- A driver is a candidate when status ACTIVE, the licence is valid on the
  departure date and the driver is not busy.

The candidate list is advice for the operator. Writes are guarded separately:
every Trip write path enforces the same overlap rule (app.services.trip_guard),
and /ai/confirm additionally re-runs this candidate check before writing.
Expired registration/insurance is reported as a warning, not as an exclusion,
because no exclusion rule was approved for it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.booking import Booking
from app.models.driver import Driver
from app.models.maintenance import Maintenance
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.vehicle import Vehicle

# Vietnam has no daylight saving time, so a fixed offset is exact. A fixed
# offset also avoids depending on the tzdata package on Windows.
VN_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")
CANCELLED = "CANCELLED"


@dataclass
class Window:
    start: datetime
    end: datetime
    open_ended: bool  # True when no return time was given

    @classmethod
    def build(cls, departure: datetime, return_time: Optional[datetime]) -> "Window":
        departure = ensure_aware(departure)
        end = ensure_aware(return_time) if return_time else departure
        return cls(start=departure, end=end, open_ended=return_time is None)


def ensure_aware(value: datetime) -> datetime:
    """Naive datetimes from operators are Vietnam local time."""
    return value if value.tzinfo else value.replace(tzinfo=VN_TZ)


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start <= b_end and a_end >= b_start


@dataclass
class ScoreComponent:
    criterion: str
    label: str
    weight: int
    value: float
    note: str


@dataclass
class VehicleOption:
    id: UUID
    license_plate: str
    vehicle_type: str
    seat_capacity: int
    status: str
    registration_expiry: Optional[date]
    insurance_expiry: Optional[date]
    warnings: list[str] = field(default_factory=list)
    score: int = 0
    score_breakdown: list[ScoreComponent] = field(default_factory=list)


def score_vehicle(
    vehicle: VehicleOption,
    required_seats: int,
    vehicle_class: Optional[str] = None,
    preferred_capacity: Optional[int] = None,
) -> tuple[int, list[ScoreComponent]]:
    """Transparent 0..100 ranking score (TASK 20).

    Applied only to vehicles that already pass every hard rule (status,
    seats, no overlap), so a score can never make an ineligible vehicle
    eligible. Weights come from settings and are PROPOSED defaults, not an
    approved policy (docs/audit/TASK_20_AI_SMART_BOOKING_IMPLEMENTATION_REPORT.md).

    - capacity_fit: required seats / vehicle seats (1.0 = no empty seat).
    - documents: 1.0 without warnings, minus 0.5 per warning (expired
      registration/insurance, maintenance record on the trip dates).
    - preference: requested class or seat count. 1.0 when matched or when
      nothing was requested (no effect on ranking), 0.0 when not matched.
    """
    fit = min(1.0, required_seats / vehicle.seat_capacity) if vehicle.seat_capacity else 0.0
    empty = vehicle.seat_capacity - required_seats
    documents = max(0.0, 1.0 - 0.5 * len(vehicle.warnings))

    wanted: list[str] = []
    matched: list[str] = []
    if vehicle_class and vehicle_class.strip():
        wanted.append(f"loại '{vehicle_class.strip()}'")
        if vehicle_class.strip().lower() in (vehicle.vehicle_type or "").lower():
            matched.append("loại xe")
    if preferred_capacity:
        wanted.append(f"{preferred_capacity} chỗ")
        if vehicle.seat_capacity == preferred_capacity:
            matched.append("số chỗ")
    if not wanted:
        preference, pref_note = 1.0, "Không có yêu cầu riêng về loại xe"
    else:
        preference = len(matched) / len(wanted)
        pref_note = f"Yêu cầu {', '.join(wanted)}; " + (f"khớp {', '.join(matched)}" if matched else "không khớp")

    components = [
        ScoreComponent("capacity_fit", "Độ vừa số chỗ", settings.AI_SCORE_WEIGHT_CAPACITY_FIT, round(fit, 3),
                       f"{vehicle.seat_capacity} chỗ cho {required_seats} chỗ cần, dư {empty}"),
        ScoreComponent("documents", "Giấy tờ và bảo dưỡng", settings.AI_SCORE_WEIGHT_DOCUMENTS, round(documents, 3),
                       "Không có cảnh báo" if not vehicle.warnings else f"{len(vehicle.warnings)} cảnh báo"),
        ScoreComponent("preference", "Đúng yêu cầu khách", settings.AI_SCORE_WEIGHT_PREFERENCE, round(preference, 3), pref_note),
    ]
    total_weight = sum(max(0, c.weight) for c in components)
    if total_weight <= 0:
        return 0, components
    score = sum(max(0, c.weight) * c.value for c in components) / total_weight * 100
    return int(round(score)), components


@dataclass
class DriverOption:
    id: UUID
    full_name: str
    license_class: str
    license_expiry: date
    status: str


@dataclass
class Excluded:
    id: UUID
    label: str
    reasons: list[str]


@dataclass
class AvailabilityResult:
    window: Window
    required_seats: int
    vehicles: list[VehicleOption]
    drivers: list[DriverOption]
    excluded_vehicles: list[Excluded]
    excluded_drivers: list[Excluded]
    notes: list[str]


def _busy_ids(db: Session, window: Window, column_trip, column_schedule) -> set[UUID]:
    trip_end = func.coalesce(Booking.return_time, Booking.departure_time)
    trip_ids = (
        db.query(column_trip)
        .join(Booking, Trip.booking_id == Booking.id)
        .filter(func.upper(Trip.status) != CANCELLED)
        .filter(Booking.departure_time <= window.end, trip_end >= window.start)
        .distinct()
        .all()
    )
    schedule_ids = (
        db.query(column_schedule)
        .filter(func.upper(Schedule.status) != CANCELLED)
        .filter(Schedule.start_time <= window.end, Schedule.end_time >= window.start)
        .distinct()
        .all()
    )
    # Smart Mobility: Shared Ride trips occupy vehicles and drivers too.
    from app.models.mobility import RideTrip

    ride_column = RideTrip.vehicle_id if column_trip is Trip.vehicle_id else RideTrip.driver_id
    ride_ids = (
        db.query(ride_column)
        .filter(RideTrip.status != CANCELLED)
        .filter(RideTrip.departure_time <= window.end, RideTrip.arrival_time >= window.start)
        .distinct()
        .all()
    )
    return {row[0] for row in trip_ids} | {row[0] for row in schedule_ids} | {row[0] for row in ride_ids}


def _maintenance_on_dates(db: Session, window: Window) -> dict[UUID, list[str]]:
    """Maintenance records whose dates touch the trip dates (Asia/Ho_Chi_Minh).

    D-08 (maintenance blocking) is OPEN, so these are warnings for the
    operator, never exclusions.
    """
    first = window.start.astimezone(VN_TZ).date()
    last = window.end.astimezone(VN_TZ).date()
    found: dict[UUID, list[str]] = {}
    rows = db.query(Maintenance).filter(Maintenance.start_date <= last, Maintenance.end_date >= first)
    for row in rows:
        found.setdefault(row.vehicle_id, []).append(
            f"Có lịch bảo dưỡng ({row.maintenance_type}) {row.start_date:%d/%m/%Y}–{row.end_date:%d/%m/%Y} trùng ngày chuyến"
        )
    return found


def check_availability(
    db: Session,
    departure: datetime,
    return_time: Optional[datetime],
    required_seats: int,
    vehicle_class: Optional[str] = None,
    preferred_capacity: Optional[int] = None,
) -> AvailabilityResult:
    window = Window.build(departure, return_time)
    departure_day = window.start.astimezone(VN_TZ).date()
    notes: list[str] = [
        "Kiểm tra trùng giờ chỉ mang tính tư vấn; không áp dụng thời gian đệm (OPEN Q6 chưa chốt).",
        "Điểm phù hợp chỉ dùng để sắp xếp các xe đã đạt mọi điều kiện; trọng số là đề xuất, có thể cấu hình.",
    ]
    if window.open_ended:
        notes.append("Chưa có giờ về nên chỉ kiểm tra trùng tại thời điểm khởi hành.")

    busy_vehicles = _busy_ids(db, window, Trip.vehicle_id, Schedule.vehicle_id)
    busy_drivers = _busy_ids(db, window, Trip.driver_id, Schedule.driver_id)
    maintenance = _maintenance_on_dates(db, window)

    vehicles: list[VehicleOption] = []
    excluded_vehicles: list[Excluded] = []
    for vehicle in db.query(Vehicle).filter(Vehicle.is_active.is_(True)).order_by(Vehicle.seat_capacity, Vehicle.license_plate):
        reasons: list[str] = []
        if (vehicle.status or "").upper() != "AVAILABLE":
            reasons.append(f"Trạng thái xe là {vehicle.status}")
        if vehicle.seat_capacity < required_seats:
            reasons.append(f"Chỉ có {vehicle.seat_capacity} chỗ, cần {required_seats}")
        if vehicle.id in busy_vehicles:
            reasons.append("Đã có chuyến hoặc lịch trùng giờ")
        if reasons:
            excluded_vehicles.append(Excluded(vehicle.id, vehicle.license_plate, reasons))
            continue
        warnings: list[str] = []
        if vehicle.registration_expiry and vehicle.registration_expiry < departure_day:
            warnings.append(f"Đăng kiểm hết hạn {vehicle.registration_expiry:%d/%m/%Y}")
        if vehicle.insurance_expiry and vehicle.insurance_expiry < departure_day:
            warnings.append(f"Bảo hiểm hết hạn {vehicle.insurance_expiry:%d/%m/%Y}")
        warnings.extend(maintenance.get(vehicle.id, []))
        option = VehicleOption(
            id=vehicle.id,
            license_plate=vehicle.license_plate,
            vehicle_type=vehicle.vehicle_type,
            seat_capacity=vehicle.seat_capacity,
            status=vehicle.status,
            registration_expiry=vehicle.registration_expiry,
            insurance_expiry=vehicle.insurance_expiry,
            warnings=warnings,
        )
        option.score, option.score_breakdown = score_vehicle(option, required_seats, vehicle_class, preferred_capacity)
        vehicles.append(option)
    # Best score first; ties keep the previous order (seats, then plate).
    vehicles.sort(key=lambda v: -v.score)

    drivers: list[DriverOption] = []
    excluded_drivers: list[Excluded] = []
    for driver in db.query(Driver).options(joinedload(Driver.user)).order_by(Driver.license_expiry.desc()):
        name = driver.user.full_name if driver.user else str(driver.id)
        reasons = []
        if (driver.status or "").upper() != "ACTIVE":
            reasons.append(f"Trạng thái tài xế là {driver.status}")
        if driver.license_expiry < departure_day:
            reasons.append(f"Bằng lái hết hạn {driver.license_expiry:%d/%m/%Y}")
        if driver.id in busy_drivers:
            reasons.append("Đã có chuyến hoặc lịch trùng giờ")
        if reasons:
            excluded_drivers.append(Excluded(driver.id, name, reasons))
            continue
        drivers.append(
            DriverOption(
                id=driver.id,
                full_name=name,
                license_class=driver.license_class,
                license_expiry=driver.license_expiry,
                status=driver.status,
            )
        )

    return AvailabilityResult(
        window=window,
        required_seats=required_seats,
        vehicles=vehicles,
        drivers=drivers,
        excluded_vehicles=excluded_vehicles,
        excluded_drivers=excluded_drivers,
        notes=notes,
    )


# Search offsets for alternative slots (TASK 20). A search parameter, not a
# business rule: same day ±1..3 h, then the next and the previous day.
SLOT_OFFSETS_HOURS = (-1, 1, -2, 2, -3, 3, 24, -24)
MAX_SLOTS = 5


@dataclass
class TimeSlot:
    departure_time: datetime
    return_time: Optional[datetime]
    offset_hours: int
    vehicle_count: int
    driver_count: int
    best_vehicle_score: int


def suggest_time_slots(
    db: Session,
    departure: datetime,
    return_time: Optional[datetime],
    required_seats: int,
    vehicle_class: Optional[str] = None,
    preferred_capacity: Optional[int] = None,
    now: Optional[datetime] = None,
) -> list[TimeSlot]:
    """Shift the whole window (same duration) and keep slots where a vehicle AND a driver are free.

    Uses exactly the same rule as check_availability, so a suggested slot is
    as reliable as the original check, and still advisory: the write paths
    re-check under locks.
    """
    departure = ensure_aware(departure)
    return_time = ensure_aware(return_time) if return_time else None
    now = now or datetime.now(VN_TZ)
    slots: list[TimeSlot] = []
    for offset in SLOT_OFFSETS_HOURS:
        shift = timedelta(hours=offset)
        start = departure + shift
        if start <= now:
            continue
        end = return_time + shift if return_time else None
        result = check_availability(db, start, end, required_seats, vehicle_class, preferred_capacity)
        if result.vehicles and result.drivers:
            slots.append(
                TimeSlot(
                    departure_time=start.astimezone(VN_TZ),
                    return_time=end.astimezone(VN_TZ) if end else None,
                    offset_hours=offset,
                    vehicle_count=len(result.vehicles),
                    driver_count=len(result.drivers),
                    best_vehicle_score=result.vehicles[0].score,
                )
            )
        if len(slots) >= MAX_SLOTS:
            break
    return slots
