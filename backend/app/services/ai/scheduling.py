"""Scheduling intelligence (TASK 23 Phase 4): conflicts and rule-based alternatives.

Read-only. For every trip that needs re-planning in the review window the
report lists vehicles and/or drivers that the existing availability rule
(``availability.check_availability``, the TASK 17 rule shared with
``trip_guard``) finds free for that trip's own window, with the reason for
each. Nothing is applied: a person opens the trip and changes it through
PUT /trips, which re-checks RBAC and every conflict under advisory locks.

Which trip of a conflicting pair is re-planned: the one that departs later
(ties: the one created later, i.e. the second id of the pair). This only
decides where alternatives are computed; it is a presentation choice, not a
business rule, and the note says so.

No LLM is used, so the report costs nothing and cannot invent a resource.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models.driver import Driver
from app.models.trip import Trip
from app.schemas.ai_operations import (
    AltDriver,
    AltVehicle,
    ConflictResolution,
    OpsConflict,
    SchedulingConflictItem,
    SchedulingReport,
)
from app.services.ai.assistant import _no_option_reason
from app.services.ai.availability import VN_TZ, check_availability
from app.services.ai.operations import BLOCKING_VEHICLE_STATUSES, find_trip_conflicts, trips_in_window
from app.services.trip_guard import NO_END, NO_END_HOLDS, known_end

MAX_ALTERNATIVES = 3

REPORT_NOTES = [
    "Đề xuất do quy tắc kiểm tra khả dụng hiện có tạo ra (cùng quy tắc trùng giờ khi ghi chuyến), không dùng AI tạo sinh.",
    "Hệ thống không tự đổi xe, tài xế hay lịch. Người có quyền mở chuyến và sửa qua màn hình Chuyến đi; "
    "khi lưu, hệ thống kiểm tra lại quyền và trùng giờ.",
    "Với một cặp chuyến trùng, phương án được tính cho chuyến khởi hành sau (cách trình bày, không phải quy tắc nghiệp vụ); "
    "người điều hành có thể chọn sửa chuyến còn lại.",
    "Chưa áp dụng thời gian nghỉ, giãn cách hay chặn khi bảo dưỡng (D-08, Q6 chưa duyệt); cảnh báo của xe được hiển thị kèm.",
    "Tài xế không ở trạng thái ACTIVE không được đề xuất (T21-O1 chưa duyệt việc gán tài xế INACTIVE).",
]


def _fmt(value: datetime) -> str:
    return value.astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")


def _resolution(db: Session, trip: Trip, replace: str) -> ConflictResolution:
    booking = trip.booking
    departure, end = booking.departure_time, known_end(trip, booking)
    required = max(booking.passenger_count, booking.requested_seat_capacity)
    if end is None:
        # Nobody can be called free for a window whose end is unknown.
        return ConflictResolution(
            trip_id=trip.id, booking_id=booking.id, departure_time=departure, end_time=None, required_seats=required,
            replace=replace, vehicle_alternatives=[], driver_alternatives=[],
            notes=[f"Bổ sung giờ về hợp lệ cho đơn #{str(booking.id)[:8]} trước; khi đó hệ thống mới tìm được xe, tài xế thay thế."],
        )
    result = check_availability(db, departure, end, required)
    window = f"{_fmt(departure)}–{_fmt(end)}"
    notes: list[str] = []

    vehicles: list[AltVehicle] = []
    if "vehicle" in replace:
        for v in [v for v in result.vehicles if v.id != trip.vehicle_id][:MAX_ALTERNATIVES]:
            reason = (
                f"{v.seat_capacity} chỗ, đủ cho yêu cầu {required} chỗ; trạng thái {v.status}; "
                f"không có chuyến hay lịch nào trùng khung {window}; điểm phù hợp {v.score}/100."
            )
            vehicles.append(AltVehicle(
                vehicle_id=v.id, license_plate=v.license_plate, vehicle_type=v.vehicle_type,
                seat_capacity=v.seat_capacity, score=v.score, warnings=list(v.warnings), reason=reason,
            ))
        if not vehicles:
            notes.append(_no_option_reason("xe", result.excluded_vehicles))

    drivers: list[AltDriver] = []
    if "driver" in replace:
        for d in [d for d in result.drivers if d.id != trip.driver_id][:MAX_ALTERNATIVES]:
            reason = (
                f"Trạng thái {d.status}; bằng hạng {d.license_class} còn hạn đến {d.license_expiry:%d/%m/%Y}; "
                f"không có chuyến hay lịch nào trùng khung {window}."
            )
            drivers.append(AltDriver(
                driver_id=d.id, full_name=d.full_name, license_class=d.license_class,
                license_expiry=d.license_expiry, reason=reason,
            ))
        if not drivers:
            notes.append(_no_option_reason("tài xế", result.excluded_drivers))

    return ConflictResolution(
        trip_id=trip.id, booking_id=booking.id, departure_time=departure, end_time=end, required_seats=required,
        replace=replace, vehicle_alternatives=vehicles, driver_alternatives=drivers, notes=notes,
    )


def _later(conflict: OpsConflict) -> str:
    if conflict.other_departure_time >= conflict.departure_time:
        return str(conflict.other_trip_id)
    return str(conflict.trip_id)


def scheduling_report(db: Session, horizon_days: int = 7, now: Optional[datetime] = None) -> SchedulingReport:
    now = (now or datetime.now(VN_TZ)).astimezone(VN_TZ)
    window_end = now + timedelta(days=horizon_days)
    items: list[SchedulingConflictItem] = []
    handled: set[str] = set()

    conflicts = find_trip_conflicts(db, now, window_end)
    trip_ids = {str(c.trip_id) for c in conflicts} | {str(c.other_trip_id) for c in conflicts}
    trips = {
        str(t.id): t
        for t in db.query(Trip).options(joinedload(Trip.booking)).filter(Trip.id.in_(trip_ids))
    } if trip_ids else {}

    for c in conflicts:
        target = trips.get(_later(c))
        if target is None:
            continue
        # TASK 26 (ISSUE-05): describe the other trip by its departure time,
        # never by (a slice of) its internal id.
        other_departure, other_end = (
            (c.departure_time, c.end_time) if str(target.id) == str(c.other_trip_id) else (c.other_departure_time, c.other_end_time)
        )
        other = f"chuyến xe liên quan khởi hành {other_departure.astimezone(VN_TZ):%d/%m/%Y %H:%M}"
        reasons = []
        if "vehicle" in c.shared:
            reasons.append(f"Trùng xe {c.license_plate} với {other}")
        if "driver" in c.shared:
            reasons.append(f"Trùng tài xế {c.driver_name or ''} với {other}".replace("  ", " "))
        if other_end is None:
            held = {"vehicle": "xe", "driver": "tài xế"}.get(c.shared, "xe và tài xế")
            reasons.append(f"{NO_END} của {other}: {held} vẫn được giữ lịch cho đến khi đơn đó có giờ về hợp lệ")
        if known_end(target, target.booking) is None:
            reasons.append(NO_END_HOLDS)
        items.append(SchedulingConflictItem(kind="conflict", conflict=c, reasons=reasons, resolution=_resolution(db, target, c.shared)))
        handled.add(str(target.id))

    for t in trips_in_window(db, now, window_end):
        if str(t.id) in handled:
            continue
        reasons, replace = [], []
        v, d = t.vehicle, t.driver
        if v is not None and (not v.is_active or v.status in BLOCKING_VEHICLE_STATUSES):
            reasons.append("Xe đã ngừng hoạt động" if not v.is_active else f"Xe {v.license_plate} đang ở trạng thái {v.status}")
            replace.append("vehicle")
        if d is not None and d.status != "ACTIVE":
            reasons.append(f"Tài xế đang ở trạng thái {d.status}")
            replace.append("driver")
        if replace:
            if known_end(t, t.booking) is None:
                reasons.append(NO_END_HOLDS)
            items.append(SchedulingConflictItem(
                kind="resource_status", conflict=None, reasons=reasons,
                resolution=_resolution(db, t, "+".join(replace)),
            ))

    return SchedulingReport(
        generated_at=now, horizon_days=horizon_days, window_start=now, window_end=window_end,
        items=items, notes=list(REPORT_NOTES),
    )
