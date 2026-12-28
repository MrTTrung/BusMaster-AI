"""Operations snapshot for the AI operations copilot (TASK 23 Phase 2).

Fixed, read-only queries over vehicles, drivers, trips, bookings,
maintenance and incidents. No LLM is involved here and nothing is written.

The snapshot reports facts and flags things to check. It does not decide
eligibility: maintenance blocking, rest/buffer rules, driver eligibility and
trip status order are OPEN (D-08, Q6, T21-O1), so every flag is a
"cần kiểm tra" item for a person, never an exclusion or an action.

Windows follow the trip_guard rule: a trip occupies its booking's
departure_time .. return_time (departure only when there is no return time);
CANCELLED trips do not occupy. The review window is now .. now + horizon.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, aliased, joinedload

from app.models.booking import Booking
from app.models.driver import Driver
from app.models.incident import Incident
from app.models.maintenance import Maintenance
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.ai_operations import (
    OperationsSnapshot,
    OpsConflict,
    OpsCount,
    OpsDriverIssue,
    OpsIncidentItem,
    OpsMaintenanceItem,
    OpsMetric,
    OpsTripIssue,
    OpsVehicleIssue,
    OpsVehicleLoad,
)
from app.services.ai.availability import VN_TZ
from app.services.charter_states import NOT_PROCEEDING

CANCELLED = "CANCELLED"
PENDING = "PENDING"
LIST_LIMIT = 20
BLOCKING_VEHICLE_STATUSES = ("MAINTENANCE", "INACTIVE")

NOTES = [
    "Số liệu lấy trực tiếp từ cơ sở dữ liệu tại thời điểm tạo; không có số nào do AI tạo ra.",
    "Các mục 'cần kiểm tra' chỉ là cảnh báo: quy tắc chặn khi bảo dưỡng, thời gian nghỉ/giãn cách và điều kiện đủ của "
    "xe/tài xế chưa được phê duyệt (D-08, Q6), nên hệ thống không tự loại hay tự xử lý.",
    "Trạng thái được báo cáo đúng giá trị đang lưu; đơn đã từ chối hoặc đã huỷ không tính là đơn cần xếp chuyến (D-10).",
    "Sự cố chưa có trạng thái hay mức độ (Q19): chỉ đếm sự cố đã ghi nhận, không phân biệt đã xử lý hay chưa.",
    "Số chuyến của từng xe là số đếm thực tế, không phải 'hiệu suất sử dụng' (chưa có định nghĩa được duyệt).",
    "Xung đột lịch chỉ xét cặp chuyến–chuyến; lịch (schedules) được kiểm tra khi ghi bởi trip_guard.",
]


def _d(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _local_date(value: datetime) -> date:
    return value.astimezone(VN_TZ).date()


def _driver_name(driver: Optional[Driver]) -> Optional[str]:
    return driver.user.full_name if driver is not None and driver.user is not None else None


def trip_end_expr(booking=Booking):
    return func.coalesce(booking.return_time, booking.departure_time)


def trips_in_window(db: Session, start: datetime, end: datetime):
    """Non-cancelled trips whose occupation overlaps start..end, with booking, vehicle, driver loaded."""
    return (
        db.query(Trip)
        .join(Booking, Trip.booking_id == Booking.id)
        .options(joinedload(Trip.booking), joinedload(Trip.vehicle), joinedload(Trip.driver).joinedload(Driver.user))
        .filter(func.upper(Trip.status) != CANCELLED)
        .filter(Booking.departure_time <= end, trip_end_expr() >= start)
        .order_by(Booking.departure_time)
        .all()
    )


def find_trip_conflicts(db: Session, start: datetime, end: datetime, limit: int = LIST_LIMIT) -> list[OpsConflict]:
    """Pairs of non-cancelled trips sharing a vehicle or driver whose windows overlap, one of them in start..end."""
    t1, t2 = aliased(Trip), aliased(Trip)
    b1, b2 = aliased(Booking), aliased(Booking)
    end1, end2 = trip_end_expr(b1), trip_end_expr(b2)
    rows = (
        db.query(t1, t2, b1, b2)
        .join(b1, b1.id == t1.booking_id)
        .join(t2, and_(t1.id < t2.id, or_(t1.vehicle_id == t2.vehicle_id, t1.driver_id == t2.driver_id)))
        .join(b2, b2.id == t2.booking_id)
        .filter(func.upper(t1.status) != CANCELLED, func.upper(t2.status) != CANCELLED)
        .filter(b1.departure_time <= end2, end1 >= b2.departure_time)
        .filter(or_(and_(b1.departure_time <= end, end1 >= start), and_(b2.departure_time <= end, end2 >= start)))
        .order_by(b1.departure_time)
        .limit(limit)
        .all()
    )
    vehicle_ids = {r[0].vehicle_id for r in rows} | {r[1].vehicle_id for r in rows}
    driver_ids = {r[0].driver_id for r in rows} | {r[1].driver_id for r in rows}
    plates = dict(db.query(Vehicle.id, Vehicle.license_plate).filter(Vehicle.id.in_(vehicle_ids))) if vehicle_ids else {}
    names = (
        dict(db.query(Driver.id, User.full_name).join(User, Driver.user_id == User.id).filter(Driver.id.in_(driver_ids)))
        if driver_ids else {}
    )
    out: list[OpsConflict] = []
    for a, b, ba, bb in rows:
        same_v, same_d = a.vehicle_id == b.vehicle_id, a.driver_id == b.driver_id
        out.append(OpsConflict(
            trip_id=a.id, other_trip_id=b.id,
            shared="vehicle+driver" if same_v and same_d else ("vehicle" if same_v else "driver"),
            departure_time=ba.departure_time, end_time=ba.return_time or ba.departure_time,
            other_departure_time=bb.departure_time, other_end_time=bb.return_time or bb.departure_time,
            license_plate=plates.get(a.vehicle_id, "?"), other_license_plate=plates.get(b.vehicle_id, "?"),
            driver_name=names.get(a.driver_id), other_driver_name=names.get(b.driver_id),
        ))
    return out


def _expiry_reason(label: str, expiry: Optional[date], today: date, last_day: date) -> Optional[str]:
    if expiry is None:
        return None
    if expiry < today:
        return f"{label} đã hết hạn ({_d(expiry)})"
    if expiry <= last_day:
        return f"{label} hết hạn {_d(expiry)}, trong khoảng xem xét"
    return None


def operations_snapshot(db: Session, horizon_days: int = 7, now: Optional[datetime] = None) -> OperationsSnapshot:
    now = (now or datetime.now(VN_TZ)).astimezone(VN_TZ)
    window_end = now + timedelta(days=horizon_days)
    incidents_since = now - timedelta(days=horizon_days)
    today, last_day = now.date(), window_end.date()

    # ---- vehicles ----------------------------------------------------------------
    vehicles = db.query(Vehicle).all()
    active_vehicles = [v for v in vehicles if v.is_active]
    vehicles_by_status = Counter(v.status for v in active_vehicles)

    maint_rows = (
        db.query(Maintenance, Vehicle.license_plate)
        .join(Vehicle, Maintenance.vehicle_id == Vehicle.id)
        .filter(or_(
            and_(Maintenance.start_date <= last_day, Maintenance.end_date >= today),
            and_(Maintenance.next_due_date.isnot(None), Maintenance.next_due_date <= last_day),
        ))
        .order_by(Maintenance.start_date)
        .all()
    )
    maintenance: list[OpsMaintenanceItem] = []
    ongoing_by_vehicle: dict = defaultdict(list)
    for m, plate in maint_rows:
        state = None
        if m.start_date <= today <= m.end_date:
            state = "ongoing"
            ongoing_by_vehicle[m.vehicle_id].append(m)
        elif today < m.start_date <= last_day:
            state = "upcoming"
        elif m.next_due_date is not None and m.next_due_date < today:
            state = "overdue"
        elif m.next_due_date is not None and m.next_due_date <= last_day:
            state = "due"
        if state:
            maintenance.append(OpsMaintenanceItem(
                vehicle_id=m.vehicle_id, license_plate=plate, maintenance_type=m.maintenance_type,
                start_date=m.start_date, end_date=m.end_date, next_due_date=m.next_due_date, state=state,
            ))
    maint_counts = Counter(item.state for item in maintenance)

    vehicle_issues: list[OpsVehicleIssue] = []
    for v in sorted(active_vehicles, key=lambda x: x.license_plate):
        reasons = []
        if v.status != "AVAILABLE":
            reasons.append(f"Trạng thái {v.status}")
        for label, expiry in (("Đăng kiểm", v.registration_expiry), ("Bảo hiểm", v.insurance_expiry)):
            reason = _expiry_reason(label, expiry, today, last_day)
            if reason:
                reasons.append(reason)
        for m in ongoing_by_vehicle.get(v.id, []):
            reasons.append(f"Đang trong lịch bảo dưỡng ({m.maintenance_type}) đến {_d(m.end_date)}")
        if reasons:
            vehicle_issues.append(OpsVehicleIssue(
                vehicle_id=v.id, license_plate=v.license_plate, vehicle_type=v.vehicle_type,
                seat_capacity=v.seat_capacity, status=v.status, reasons=reasons,
            ))

    # ---- trips in the window ---------------------------------------------------------
    trips = trips_in_window(db, now, window_end)
    trips_by_status = Counter(t.status for t in trips)
    trips_per_driver = Counter(t.driver_id for t in trips)
    trips_per_vehicle = Counter(t.vehicle_id for t in trips)

    maint_by_vehicle: dict = defaultdict(list)
    if trips:
        first = min(_local_date(t.booking.departure_time) for t in trips)
        last = max(_local_date(t.booking.return_time or t.booking.departure_time) for t in trips)
        for m in db.query(Maintenance).filter(Maintenance.start_date <= last, Maintenance.end_date >= first):
            maint_by_vehicle[m.vehicle_id].append(m)

    trip_issues: list[OpsTripIssue] = []
    for t in trips:
        b, v, d = t.booking, t.vehicle, t.driver
        dep_day = _local_date(b.departure_time)
        end_day = _local_date(b.return_time or b.departure_time)
        reasons = []
        if v is not None:
            if not v.is_active:
                reasons.append("Xe đã ngừng hoạt động (is_active = false)")
            elif v.status in BLOCKING_VEHICLE_STATUSES:
                reasons.append(f"Xe đang ở trạng thái {v.status}")
            for label, expiry in (("Đăng kiểm", v.registration_expiry), ("Bảo hiểm", v.insurance_expiry)):
                if expiry is not None and expiry < end_day:
                    reasons.append(f"{label} xe hết hạn {_d(expiry)}, trước khi chuyến kết thúc")
            for m in maint_by_vehicle.get(v.id, []):
                if m.start_date <= end_day and m.end_date >= dep_day:
                    reasons.append(f"Xe có lịch bảo dưỡng {_d(m.start_date)}–{_d(m.end_date)} trùng ngày chuyến")
        if d is not None:
            if d.status != "ACTIVE":
                reasons.append(f"Tài xế đang ở trạng thái {d.status}")
            if d.license_expiry < dep_day:
                reasons.append(f"Bằng lái tài xế hết hạn {_d(d.license_expiry)}, trước ngày khởi hành")
        if reasons:
            trip_issues.append(OpsTripIssue(
                trip_id=t.id, booking_id=b.id, trip_status=t.status, departure_time=b.departure_time,
                return_time=b.return_time, license_plate=v.license_plate if v else "?",
                driver_name=_driver_name(d), reasons=reasons,
            ))

    # ---- drivers ----------------------------------------------------------------------
    drivers = db.query(Driver).options(joinedload(Driver.user)).all()
    drivers_by_status = Counter(d.status for d in drivers)
    driver_issues: list[OpsDriverIssue] = []
    for d in sorted(drivers, key=lambda x: (_driver_name(x) or "")):
        assigned = trips_per_driver.get(d.id, 0)
        if d.status != "ACTIVE" and not assigned:
            continue
        reasons = []
        reason = _expiry_reason("Bằng lái", d.license_expiry, today, last_day)
        if reason:
            reasons.append(reason)
        if d.status != "ACTIVE" and assigned:
            reasons.append(f"Trạng thái {d.status} nhưng có {assigned} chuyến trong khoảng xem xét")
        if reasons:
            driver_issues.append(OpsDriverIssue(
                driver_id=d.id, full_name=_driver_name(d), status=d.status, license_class=d.license_class,
                license_expiry=d.license_expiry, trips_in_window=assigned, reasons=reasons,
            ))
    active_drivers = [d for d in drivers if d.status == "ACTIVE"]
    active_without_trip = sum(1 for d in active_drivers if not trips_per_driver.get(d.id))

    # ---- conflicts --------------------------------------------------------------------
    conflicts = find_trip_conflicts(db, now, window_end)

    # ---- incidents --------------------------------------------------------------------
    incident_rows = (
        db.query(Incident)
        .options(joinedload(Incident.vehicle), joinedload(Incident.driver).joinedload(Driver.user))
        .filter(Incident.occurred_at >= incidents_since)
        .order_by(Incident.occurred_at.desc())
        .all()
    )
    incidents = [
        OpsIncidentItem(
            id=i.id, incident_type=i.incident_type, category=i.category, occurred_at=i.occurred_at,
            license_plate=i.vehicle.license_plate if i.vehicle else None, driver_name=_driver_name(i.driver),
        )
        for i in incident_rows[:LIST_LIMIT]
    ]
    incidents_by_category = Counter(i.category for i in incident_rows)

    # ---- bookings ---------------------------------------------------------------------
    status_upper = func.upper(Booking.status)
    bookings_by_status = {s: int(c) for s, c in db.query(Booking.status, func.count(Booking.id)).group_by(Booking.status)}
    has_trip = db.query(Trip.id).filter(Trip.booking_id == Booking.id, func.upper(Trip.status) != CANCELLED).exists()
    upcoming_without_trip = (
        db.query(func.count(Booking.id))
        .filter(Booking.departure_time >= now, Booking.departure_time <= window_end, status_upper.notin_(NOT_PROCEEDING), ~has_trip)
        .scalar()
    )
    pending_total = db.query(func.count(Booking.id)).filter(status_upper == PENDING).scalar()

    # ---- load -------------------------------------------------------------------------
    plate_by_id = {v.id: v.license_plate for v in vehicles}
    vehicle_load = [
        OpsVehicleLoad(vehicle_id=vid, license_plate=plate_by_id.get(vid, "?"), trips_in_window=n)
        for vid, n in trips_per_vehicle.most_common(10)
    ]
    available_without_trip = sum(
        1 for v in active_vehicles if v.status == "AVAILABLE" and not trips_per_vehicle.get(v.id)
    )

    def m(key: str, label: str, value) -> OpsMetric:
        return OpsMetric(key=key, label=label, value=str(value))

    window = f"{now:%d/%m/%Y %H:%M}–{window_end:%d/%m/%Y %H:%M}"
    metrics = [
        m("window", "Khoảng xem xét (giờ Việt Nam)", window),
        m("vehicles_active", "Số xe đang hoạt động (is_active)", len(active_vehicles)),
        m("vehicles_inactive_flag", "Số xe đã ngừng hoạt động (is_active = false)", len(vehicles) - len(active_vehicles)),
        m("vehicles_not_available", "Số xe hoạt động nhưng trạng thái khác AVAILABLE", sum(c for s, c in vehicles_by_status.items() if s != "AVAILABLE")),
        m("vehicles_with_issues", "Số xe có mục cần kiểm tra", len(vehicle_issues)),
        m("vehicles_available_without_trip", "Số xe AVAILABLE chưa có chuyến trong khoảng", available_without_trip),
        m("maintenance_ongoing", "Lịch bảo dưỡng đang diễn ra hôm nay", maint_counts.get("ongoing", 0)),
        m("maintenance_upcoming", "Lịch bảo dưỡng bắt đầu trong khoảng", maint_counts.get("upcoming", 0)),
        m("maintenance_due", "Bảo dưỡng đến hạn (next_due_date) trong khoảng", maint_counts.get("due", 0)),
        m("maintenance_overdue", "Bảo dưỡng đã quá hạn (next_due_date trước hôm nay)", maint_counts.get("overdue", 0)),
        m("drivers_total", "Tổng số hồ sơ tài xế", len(drivers)),
        m("drivers_active", "Số tài xế ACTIVE", len(active_drivers)),
        m("drivers_active_without_trip", "Tài xế ACTIVE chưa có chuyến trong khoảng", active_without_trip),
        m("drivers_with_issues", "Số tài xế có mục cần kiểm tra", len(driver_issues)),
        m("trips_in_window", "Số chuyến (không tính CANCELLED) trong khoảng", len(trips)),
        m("trips_with_issues", "Số chuyến trong khoảng có mục cần kiểm tra", len(trip_issues)),
        m("trip_conflicts", f"Cặp chuyến trùng xe/tài xế liên quan khoảng (tối đa {LIST_LIMIT})", len(conflicts)),
        m("incidents_recorded", f"Sự cố ghi nhận từ {incidents_since:%d/%m/%Y %H:%M}", len(incident_rows)),
        m("bookings_pending", "Đơn đang PENDING (mọi thời điểm)", pending_total),
        m("bookings_upcoming_without_trip", "Đơn khởi hành trong khoảng chưa có chuyến", upcoming_without_trip),
    ]
    metrics += [m(f"vehicle_status:{s}", f"Số xe hoạt động trạng thái {s}", c) for s, c in sorted(vehicles_by_status.items())]
    metrics += [m(f"driver_status:{s}", f"Số tài xế trạng thái {s}", c) for s, c in sorted(drivers_by_status.items())]
    metrics += [m(f"trip_status:{s}", f"Số chuyến trong khoảng trạng thái {s}", c) for s, c in sorted(trips_by_status.items())]
    metrics += [m(f"booking_status:{s}", f"Số đơn trạng thái {s} (mọi thời điểm)", c) for s, c in sorted(bookings_by_status.items())]
    metrics += [m(f"incident_category:{s}", f"Sự cố loại {s} trong khoảng ghi nhận", c) for s, c in sorted(incidents_by_category.items())]

    def counts(counter) -> list[OpsCount]:
        return [OpsCount(key=k, count=int(c)) for k, c in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))]

    return OperationsSnapshot(
        generated_at=now, horizon_days=horizon_days, window_start=now, window_end=window_end,
        incidents_since=incidents_since, metrics=metrics,
        vehicles_by_status=counts(vehicles_by_status), drivers_by_status=counts(drivers_by_status),
        trips_by_status=counts(trips_by_status), bookings_by_status=counts(Counter(bookings_by_status)),
        vehicle_issues=vehicle_issues[:LIST_LIMIT], maintenance=maintenance[:LIST_LIMIT], incidents=incidents,
        driver_issues=driver_issues[:LIST_LIMIT], trip_issues=trip_issues[:LIST_LIMIT], conflicts=conflicts,
        vehicle_load=vehicle_load, notes=list(NOTES),
    )
