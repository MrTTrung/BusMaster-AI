"""Booking analytics (TASK 20): fixed, parameterised aggregations only.

There is no free-form query path: the AI analytics assistant receives the
output of this module, never database access (TASK 20 §9.2).

Definitions used (factual, no business policy invented):
- Period: Asia/Ho_Chi_Minh calendar dates, both ends inclusive, on the chosen
  basis (created_at or departure_time).
- Status values are reported exactly as stored. REJECTED and CANCELLED bookings
  will not run (D-10): they are left out of the agreed-price total and of the
  "needs a trip" list. A CANCELLED trip occupies nothing.
- Prices: sums of the stored quoted_price / confirmed_price per status. They
  are not "revenue": no revenue definition is approved.
- Flags are data checks, not decisions. The spike-day rule is a statistical
  heuristic (count >= mean + 2 standard deviations and >= 3).
"""

from __future__ import annotations

import statistics
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import Integer, and_, cast, func, literal_column, or_
from sqlalchemy.orm import Session, aliased

from app.models.booking import Booking
from app.models.trip import Trip
from app.models.vehicle import Vehicle
from app.schemas.booking_analytics import (
    AnalyticsFlag,
    AnalyticsPeriod,
    BookingAnalyticsResponse,
    BookingBrief,
    ConflictPair,
    CountItem,
    DayCount,
    PriceByStatus,
)
from app.services.ai.availability import VN_TZ
from app.services.charter_states import NOT_PROCEEDING

TZ_NAME = "Asia/Ho_Chi_Minh"
CANCELLED = "CANCELLED"
PENDING = "PENDING"
LIST_LIMIT = 10
WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")
ZERO = Decimal("0.00")


def resolve_period(period: AnalyticsPeriod, today: Optional[date] = None) -> tuple[date, date]:
    """Default: the current calendar month in Vietnam time."""
    today = today or datetime.now(VN_TZ).date()
    start = period.date_from or (today.replace(day=1) if not period.date_to else period.date_to.replace(day=1))
    if period.date_to:
        end = period.date_to
    else:
        next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        end = next_month - timedelta(days=1)
    if end < start:
        end = start
    return start, end


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return (
        datetime.combine(start, time.min, tzinfo=VN_TZ),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=VN_TZ),
    )


def _local(column):
    # The zone name is a code constant, rendered as a literal so SELECT and
    # GROUP BY are the same expression for PostgreSQL (bound parameters
    # would get different names). Never built from user input.
    return func.timezone(literal_column(f"'{TZ_NAME}'"), column)


def _brief(b: Booking) -> BookingBrief:
    return BookingBrief(
        id=b.id, status=b.status, created_at=b.created_at, departure_time=b.departure_time,
        pickup_address=b.pickup_address, destination=b.destination,
        passenger_count=b.passenger_count, requested_seat_capacity=b.requested_seat_capacity,
    )


def booking_analytics(db: Session, period: AnalyticsPeriod, now: Optional[datetime] = None) -> BookingAnalyticsResponse:
    now = now or datetime.now(VN_TZ)
    start, end = resolve_period(period, now.astimezone(VN_TZ).date())
    lo, hi = _bounds(start, end)
    basis_col = Booking.created_at if period.basis == "created" else Booking.departure_time
    in_period = and_(basis_col >= lo, basis_col < hi)
    status_upper = func.upper(Booking.status)

    total, passengers = db.query(func.count(Booking.id), func.coalesce(func.sum(Booking.passenger_count), 0)).filter(in_period).one()
    total = int(total)
    passengers = int(passengers)

    by_status = [
        CountItem(key=s, label=s, count=int(c))
        for s, c in db.query(Booking.status, func.count(Booking.id)).filter(in_period)
        .group_by(Booking.status).order_by(func.count(Booking.id).desc(), Booking.status)
    ]

    day_rows = dict(
        (d, int(c)) for d, c in db.query(func.date(_local(basis_col)), func.count(Booking.id))
        .filter(in_period).group_by(func.date(_local(basis_col)))
    )
    by_day: list[DayCount] = []
    cursor = start
    while cursor <= end:
        by_day.append(DayCount(date=cursor, count=day_rows.get(cursor, 0)))
        cursor += timedelta(days=1)

    weekday_counts = [0] * 7
    for item in by_day:
        weekday_counts[item.date.weekday()] += item.count
    by_weekday = [CountItem(key=str(i), label=WEEKDAYS[i], count=c) for i, c in enumerate(weekday_counts)]

    hour_expr = cast(func.extract("hour", _local(Booking.departure_time)), Integer)
    by_departure_hour = [
        CountItem(key=str(h), label=f"{h:02d}:00", count=int(c))
        for h, c in db.query(hour_expr, func.count(Booking.id)).filter(in_period).group_by(hour_expr).order_by(hour_expr)
    ]

    seat_demand = [
        CountItem(key=str(s), label=f"{s} chỗ", count=int(c))
        for s, c in db.query(Booking.requested_seat_capacity, func.count(Booking.id)).filter(in_period)
        .group_by(Booking.requested_seat_capacity).order_by(func.count(Booking.id).desc(), Booking.requested_seat_capacity)
    ]

    vehicle_type_demand = [
        CountItem(key=f"{vt}|{seats}", label=f"{vt} {seats} chỗ", count=int(c))
        for vt, seats, c in db.query(Vehicle.vehicle_type, Vehicle.seat_capacity, func.count(func.distinct(Trip.id)))
        .join(Trip, Trip.vehicle_id == Vehicle.id)
        .join(Booking, Booking.id == Trip.booking_id)
        .filter(in_period, func.upper(Trip.status) != CANCELLED)
        .group_by(Vehicle.vehicle_type, Vehicle.seat_capacity)
        .order_by(func.count(func.distinct(Trip.id)).desc(), Vehicle.vehicle_type)
    ]

    price_by_status: list[PriceByStatus] = []
    confirmed_excl_cancelled = ZERO
    for s, qc, qs, cc, cs in (
        db.query(
            Booking.status,
            func.count(Booking.quoted_price), func.coalesce(func.sum(Booking.quoted_price), 0),
            func.count(Booking.confirmed_price), func.coalesce(func.sum(Booking.confirmed_price), 0),
        )
        .filter(in_period).group_by(Booking.status).order_by(Booking.status)
    ):
        row = PriceByStatus(status=s, quoted_count=int(qc), quoted_sum=Decimal(qs).quantize(ZERO),
                            confirmed_count=int(cc), confirmed_sum=Decimal(cs).quantize(ZERO))
        price_by_status.append(row)
        if s.upper() not in NOT_PROCEEDING:
            confirmed_excl_cancelled += row.confirmed_sum

    # ---- point-in-time operational state ----------------------------------
    pending_q = db.query(Booking).filter(status_upper == PENDING)
    pending_total = pending_q.count()
    pending_oldest = [_brief(b) for b in pending_q.order_by(Booking.created_at).limit(LIST_LIMIT)]

    has_trip = (
        db.query(Trip.id)
        .filter(Trip.booking_id == Booking.id, func.upper(Trip.status) != CANCELLED)
        .exists()
    )
    upcoming_q = db.query(Booking).filter(Booking.departure_time >= now, status_upper.notin_(NOT_PROCEEDING), ~has_trip)
    upcoming_total = upcoming_q.count()
    upcoming = [_brief(b) for b in upcoming_q.order_by(Booking.departure_time).limit(LIST_LIMIT)]

    conflicts = _trip_conflicts(db, lo, hi)

    flags = _flags(db, in_period, now, by_day)
    notes = [
        f"Kỳ báo cáo {start:%d/%m/%Y}–{end:%d/%m/%Y} theo giờ Việt Nam, tính theo "
        + ("ngày tạo đơn." if period.basis == "created" else "ngày khởi hành."),
        "Trạng thái được báo cáo đúng giá trị đang lưu; tổng giá chốt và đơn chưa có chuyến không tính đơn đã từ chối (REJECTED) hoặc đã huỷ (CANCELLED).",
        "Tổng giá là tổng quoted_price/confirmed_price nhân viên đã nhập, không phải doanh thu kế toán (chưa có định nghĩa doanh thu được duyệt).",
        "Đơn chờ xử lý, đơn sắp chạy chưa có chuyến và xung đột là trạng thái hiện tại, không giới hạn theo kỳ (xung đột: chuyến khởi hành trong kỳ).",
    ]

    return BookingAnalyticsResponse(
        date_from=start, date_to=end, basis=period.basis, generated_at=now,
        total_bookings=total,
        passengers_total=passengers,
        passengers_avg=(Decimal(passengers) / Decimal(total)).quantize(Decimal("0.1")) if total else None,
        by_status=by_status, by_day=by_day, by_weekday=by_weekday, by_departure_hour=by_departure_hour,
        seat_demand=seat_demand, vehicle_type_demand=vehicle_type_demand,
        price_by_status=price_by_status, confirmed_price_sum_excluding_cancelled=confirmed_excl_cancelled.quantize(ZERO),
        pending_total=pending_total, pending_oldest=pending_oldest,
        upcoming_without_trip_total=upcoming_total, upcoming_without_trip=upcoming,
        trip_conflicts=conflicts, flags=flags, notes=notes,
    )


def _trip_conflicts(db: Session, lo: datetime, hi: datetime) -> list[ConflictPair]:
    """Pairs of non-cancelled trips that share a vehicle or driver and overlap in time.

    The write paths already refuse new overlaps (trip_guard); this finds
    data that predates the guard or was written outside it.
    """
    t1, t2 = aliased(Trip), aliased(Trip)
    b1, b2 = aliased(Booking), aliased(Booking)
    end1 = func.coalesce(b1.return_time, b1.departure_time)
    end2 = func.coalesce(b2.return_time, b2.departure_time)
    rows = (
        db.query(t1.id, t2.id, t1.vehicle_id == t2.vehicle_id, t1.driver_id == t2.driver_id, b1.departure_time)
        .join(b1, b1.id == t1.booking_id)
        .join(t2, and_(t1.id < t2.id, or_(t1.vehicle_id == t2.vehicle_id, t1.driver_id == t2.driver_id)))
        .join(b2, b2.id == t2.booking_id)
        .filter(func.upper(t1.status) != CANCELLED, func.upper(t2.status) != CANCELLED)
        .filter(b1.departure_time >= lo, b1.departure_time < hi)
        .filter(b1.departure_time <= end2, end1 >= b2.departure_time)
        .order_by(b1.departure_time)
        .limit(LIST_LIMIT)
        .all()
    )
    pairs = []
    for a, b, same_vehicle, same_driver, departure in rows:
        shared = "vehicle+driver" if same_vehicle and same_driver else ("vehicle" if same_vehicle else "driver")
        pairs.append(ConflictPair(trip_id=a, other_trip_id=b, shared=shared, departure_time=departure))
    return pairs


def _flags(db: Session, in_period, now: datetime, by_day: list[DayCount]) -> list[AnalyticsFlag]:
    flags: list[AnalyticsFlag] = []

    past_pending = db.query(Booking.id).filter(func.upper(Booking.status) == PENDING, Booking.departure_time < now)
    count = past_pending.count()
    if count:
        flags.append(AnalyticsFlag(
            kind="past_departure_pending", label="Đã quá giờ khởi hành nhưng vẫn PENDING", count=count,
            explanation="Đơn có giờ khởi hành trong quá khứ mà trạng thái vẫn là PENDING; cần nhân viên rà soát.",
            booking_ids=[i for (i,) in past_pending.order_by(Booking.departure_time.desc()).limit(LIST_LIMIT)],
        ))

    low_seats = db.query(Booking.id).filter(in_period, Booking.requested_seat_capacity < Booking.passenger_count)
    count = low_seats.count()
    if count:
        flags.append(AnalyticsFlag(
            kind="seats_below_passengers", label="Số chỗ yêu cầu ít hơn số khách", count=count,
            explanation="Đơn trong kỳ có requested_seat_capacity nhỏ hơn passenger_count; dữ liệu có thể nhập sai.",
            booking_ids=[i for (i,) in low_seats.limit(LIST_LIMIT)],
        ))

    counts = [d.count for d in by_day]
    if len(counts) >= 7 and sum(counts):
        mean = statistics.fmean(counts)
        stdev = statistics.pstdev(counts)
        threshold = max(3.0, mean + 2 * stdev)
        spikes = [d for d in by_day if stdev > 0 and d.count >= threshold]
        if spikes:
            flags.append(AnalyticsFlag(
                kind="spike_days", label="Ngày có số đơn cao bất thường", count=len(spikes),
                explanation=(
                    f"Ngày có số đơn ≥ {threshold:.1f} (trung bình {mean:.1f} + 2 độ lệch chuẩn, tối thiểu 3): "
                    + ", ".join(f"{d.date:%d/%m} ({d.count})" for d in spikes[:LIST_LIMIT])
                    + ". Quy tắc thống kê, không phải chính sách."
                ),
            ))
    return flags
