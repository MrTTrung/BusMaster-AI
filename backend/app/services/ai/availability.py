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

from app.models.booking import Booking
from app.models.driver import Driver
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
class VehicleOption:
    id: UUID
    license_plate: str
    vehicle_type: str
    seat_capacity: int
    status: str
    registration_expiry: Optional[date]
    insurance_expiry: Optional[date]
    warnings: list[str] = field(default_factory=list)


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
    return {row[0] for row in trip_ids} | {row[0] for row in schedule_ids}


def check_availability(
    db: Session,
    departure: datetime,
    return_time: Optional[datetime],
    required_seats: int,
) -> AvailabilityResult:
    window = Window.build(departure, return_time)
    departure_day = window.start.astimezone(VN_TZ).date()
    notes: list[str] = [
        "Kiểm tra trùng giờ chỉ mang tính tư vấn; không áp dụng thời gian đệm (OPEN Q6 chưa chốt)."
    ]
    if window.open_ended:
        notes.append("Chưa có giờ về nên chỉ kiểm tra trùng tại thời điểm khởi hành.")

    busy_vehicles = _busy_ids(db, window, Trip.vehicle_id, Schedule.vehicle_id)
    busy_drivers = _busy_ids(db, window, Trip.driver_id, Schedule.driver_id)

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
        vehicles.append(
            VehicleOption(
                id=vehicle.id,
                license_plate=vehicle.license_plate,
                vehicle_type=vehicle.vehicle_type,
                seat_capacity=vehicle.seat_capacity,
                status=vehicle.status,
                registration_expiry=vehicle.registration_expiry,
                insurance_expiry=vehicle.insurance_expiry,
                warnings=warnings,
            )
        )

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
