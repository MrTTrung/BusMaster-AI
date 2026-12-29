"""Copilot tool registry (TASK 24 phases 6–7).

Every capability the Copilot can use is declared here with its name,
description, input schema, allowed roles, action kind (READ / PREPARE /
WRITE), equivalent REST API, confirmation rule and result. The model can
only *name* a tool; the backend validates the role and the arguments and
runs the tool with the signed-in user, through the same services the REST
API uses, so their permission checks apply unchanged.

Not in the registry, on purpose, and therefore impossible to call: cancel a
booking, confirm or refund a payment, assign or change a driver or vehicle,
edit a confirmed schedule, change roles or permissions, compute a price.

What a tool returns to the model is minimal and coded (DH-01, CH-02, TX-03):
no UUID, no customer or driver name, phone, e-mail or address (except a
customer's own trip endpoints), no incident description and no price sum
(P-01). The UI gets the readable table directly from the backend.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from types import UnionType
from typing import Any, Callable, Literal, Optional, Union, get_args, get_origin

from fastapi import HTTPException, status as http_status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.driver import Driver
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.booking_analytics import AnalyticsPeriod
from app.services.ai.availability import VN_TZ, check_availability
from app.services.ai.copilot.refs import RefRegistry
from app.services.ai.operations import operations_snapshot
from app.services.ai.scheduling import scheduling_report
from app.services.trip_guard import NO_END, valid_return
from app.services.booking import booking_service
from app.services.booking_analytics import booking_analytics
from app.services.charter_states import FINAL_STATUSES
from app.services.trip import trip_service

ToolKind = Literal["READ", "PREPARE", "WRITE"]
STAFF = frozenset({"ADMIN", "STAFF"})
DRIVER = frozenset({"DRIVER"})
CUSTOMER = frozenset({"CUSTOMER"})
NON_OCCUPYING = "CANCELLED"
MAX_RANGE_DAYS = 92
ROW_LIMIT = 20


class ToolError(Exception):
    """A tool could not run (bad reference, no access...). Shown to the user."""

    def __init__(self, detail: str, status_code: int = 400) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass
class ToolContext:
    db: Session
    user: User
    refs: RefRegistry
    now: datetime
    doc_owner: str
    writer: Optional[Callable[[Any], Any]] = None  # draft_text: calls the writing service


@dataclass
class ToolTable:
    columns: list[str]
    rows: list[list[str]]


@dataclass
class ToolOutput:
    title: str
    summary: str
    data: dict[str, Any]
    table: Optional[ToolTable] = None
    notes: list[str] = field(default_factory=list)
    link: Optional[str] = None
    draft: Optional[dict[str, Any]] = None


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    roles: frozenset[str]
    kind: ToolKind
    api: str
    confirmation: str
    result: str
    run: Optional[Callable[[ToolContext, Any], ToolOutput]] = None
    # WRITE tools (phase 7): build a preview now, execute after confirmation.
    prepare: Optional[Callable[[ToolContext, Any], Any]] = None
    execute: Optional[Callable[..., Any]] = None


# --- helpers ---------------------------------------------------------------

def vn(value: Optional[datetime]) -> str:
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=VN_TZ)
    return value.astimezone(VN_TZ).strftime("%d/%m/%Y %H:%M")


def booking_end(b: Booking) -> str:
    """The booking's valid return time, or plain words that it is not known."""
    end = valid_return(b)
    return vn(end) if end else NO_END


def _bounds(d_from: date, d_to: date) -> tuple[datetime, datetime]:
    start = datetime.combine(d_from, datetime.min.time(), tzinfo=VN_TZ)
    end = datetime.combine(d_to + timedelta(days=1), datetime.min.time(), tzinfo=VN_TZ)
    return start, end


def _short(text: Optional[str], size: int = 40) -> str:
    text = (text or "").strip().replace("\n", " ")
    return text if len(text) <= size else text[: size - 1] + "…"


def _from_http(exc: HTTPException) -> ToolError:
    detail = exc.detail if isinstance(exc.detail, str) else "Không thực hiện được"
    if exc.status_code == 403:
        detail = "Bạn không có quyền xem dữ liệu này."
    elif exc.status_code == 404:
        detail = "Không tìm thấy bản ghi."
    return ToolError(detail, exc.status_code)


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DateRange(_Input):
    date_from: Optional[date] = None
    date_to: Optional[date] = None

    @model_validator(mode="after")
    def check_range(self):
        if self.date_from and self.date_to:
            if self.date_to < self.date_from:
                raise ValueError("date_to phải sau date_from")
            if (self.date_to - self.date_from).days + 1 > MAX_RANGE_DAYS:
                raise ValueError(f"khoảng ngày tối đa {MAX_RANGE_DAYS} ngày")
        return self


# --- READ: staff --------------------------------------------------------------

class SearchBookingsIn(DateRange):
    status: Optional[str] = Field(None, pattern=r"^[A-Za-z_]{2,20}$")
    basis: Literal["departure", "created"] = "departure"
    limit: int = Field(10, ge=1, le=ROW_LIMIT)


def _trip_counts(db: Session, booking_ids: list) -> dict:
    if not booking_ids:
        return {}
    rows = (
        db.query(Trip.booking_id, func.count(Trip.id))
        .filter(Trip.booking_id.in_(booking_ids), func.upper(Trip.status) != NON_OCCUPYING)
        .group_by(Trip.booking_id)
        .all()
    )
    return {bid: n for bid, n in rows}


def _booking_code(ctx: ToolContext, b: Booking) -> str:
    return ctx.refs.code(
        "booking", b.id,
        label=f"Đơn {vn(b.departure_time)} · {_short(b.pickup_address, 30)} → {_short(b.destination, 30)}",
        hint=f"đơn khởi hành {vn(b.departure_time)}, trạng thái {b.status}",
    )


def search_bookings(ctx: ToolContext, args: SearchBookingsIn) -> ToolOutput:
    q = ctx.db.query(Booking)
    if args.status:
        q = q.filter(func.upper(Booking.status) == args.status.upper())
    column = Booking.departure_time if args.basis == "departure" else Booking.created_at
    if args.date_from or args.date_to:
        start, end = _bounds(args.date_from or args.date_to, args.date_to or args.date_from)
        q = q.filter(column >= start, column < end)
    total = q.count()
    items = q.order_by(Booking.departure_time.asc()).limit(args.limit).all()
    trips = _trip_counts(ctx.db, [b.id for b in items])
    rows, data_rows = [], []
    for b in items:
        code = _booking_code(ctx, b)
        n = trips.get(b.id, 0)
        data_rows.append({"ma": code, "trang_thai": b.status, "khoi_hanh": vn(b.departure_time), "ve": booking_end(b),
                          "so_khach": b.passenger_count, "so_cho_yeu_cau": b.requested_seat_capacity, "so_chuyen_da_xep": n})
        rows.append([code, b.status, vn(b.departure_time), booking_end(b), str(b.passenger_count),
                     str(b.requested_seat_capacity), str(n), f"{_short(b.pickup_address)} → {_short(b.destination)}"])
    scope = []
    if args.status:
        scope.append(f"trạng thái {args.status.upper()}")
    if args.date_from or args.date_to:
        scope.append(f"{'khởi hành' if args.basis == 'departure' else 'tạo'} từ {args.date_from or args.date_to} đến {args.date_to or args.date_from}")
    summary = f"{total} đơn" + (f" ({', '.join(scope)})" if scope else "") + (f", hiển thị {len(items)}" if total > len(items) else "")
    return ToolOutput(
        title="Tìm đơn đặt xe", summary=summary,
        data={"tong_so": total, "hien_thi": len(items), "loc": scope, "don": data_rows},
        table=ToolTable(["Mã", "Trạng thái", "Khởi hành", "Về", "Khách", "Chỗ", "Chuyến đã xếp", "Hành trình"], rows),
        link="/admin/bookings",
    )


class StatisticsIn(DateRange):
    basis: Literal["created", "departure"] = "created"


def booking_statistics(ctx: ToolContext, args: StatisticsIn) -> ToolOutput:
    try:
        period = AnalyticsPeriod(date_from=args.date_from, date_to=args.date_to, basis=args.basis)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    a = booking_analytics(ctx.db, period, ctx.now)
    pending = [_booking_code(ctx, b) for b in a.pending_oldest[:5]] if a.pending_oldest else []
    without_trip = [_booking_code(ctx, b) for b in a.upcoming_without_trip[:5]] if a.upcoming_without_trip else []
    data = {
        "khoang": f"{a.date_from:%d/%m/%Y}–{a.date_to:%d/%m/%Y}", "theo": "ngày tạo đơn" if a.basis == "created" else "ngày khởi hành",
        "tong_don": a.total_bookings, "tong_khach": a.passengers_total,
        "theo_trang_thai": {c.key: c.count for c in a.by_status},
        "don_cho_xu_ly_toan_he_thong": a.pending_total, "don_cho_xu_ly_cu_nhat": pending,
        "don_sap_di_chua_co_chuyen": a.upcoming_without_trip_total, "vi_du_chua_co_chuyen": without_trip,
        "canh_bao": [{"loai": f.label, "so_luong": f.count} for f in a.flags],
    }
    rows = [[c.label, str(c.count)] for c in a.by_status]
    rows += [["Đơn chờ xử lý (toàn hệ thống)", str(a.pending_total)], ["Đơn sắp đi chưa có chuyến", str(a.upcoming_without_trip_total)]]
    return ToolOutput(
        title="Thống kê đơn đặt xe", summary=f"{a.total_bookings} đơn trong {data['khoang']} ({data['theo']})", data=data,
        table=ToolTable(["Chỉ số", "Giá trị"], rows),
        notes=["Không có số liệu doanh thu: cách tính doanh thu chưa được duyệt (P-01)."], link="/admin/booking-analytics",
    )


class HorizonIn(_Input):
    horizon_days: int = Field(7, ge=1, le=31)


def _vehicle_code(ctx: ToolContext, vehicle_id, plate: str) -> str:
    return ctx.refs.code("vehicle", vehicle_id, label=f"Xe {plate}", hint=f"xe {plate}")


def _driver_code(ctx: ToolContext, driver_id, name: Optional[str]) -> str:
    return ctx.refs.code("driver", driver_id, label=name or "Tài xế", hint="tài xế")


def _trip_code(ctx: ToolContext, trip_id, departure: Optional[datetime], plate: str) -> str:
    when = vn(departure) if departure else "chưa rõ giờ"
    return ctx.refs.code("trip", trip_id, label=f"Chuyến {when} · xe {plate}", hint=f"chuyến {when}, xe {plate}")


def operations_overview(ctx: ToolContext, args: HorizonIn) -> ToolOutput:
    s = operations_snapshot(ctx.db, args.horizon_days, ctx.now)
    data = {
        "so_ngay": args.horizon_days,
        "chi_so": {m.key: {"ten": m.label, "gia_tri": m.value} for m in s.metrics},
        "xe_theo_trang_thai": {c.key: c.count for c in s.vehicles_by_status},
        "tai_xe_theo_trang_thai": {c.key: c.count for c in s.drivers_by_status},
        "chuyen_theo_trang_thai": {c.key: c.count for c in s.trips_by_status},
        "xe_can_kiem_tra": [{"ma": _vehicle_code(ctx, v.vehicle_id, v.license_plate), "trang_thai": v.status, "ly_do": v.reasons}
                            for v in s.vehicle_issues[:10]],
        "tai_xe_can_kiem_tra": [{"ma": _driver_code(ctx, d.driver_id, d.full_name), "trang_thai": d.status, "ly_do": d.reasons}
                                for d in s.driver_issues[:10]],
        "chuyen_can_kiem_tra": [{"ma": _trip_code(ctx, t.trip_id, t.departure_time, t.license_plate),
                                 "ket_thuc": vn(t.end_time) if t.end_time else NO_END, "ly_do": t.reasons}
                                for t in s.trip_issues[:10]],
        "so_cap_trung_lich": len(s.conflicts),
        "su_co_gan_day": len(s.incidents),
        "ghi_chu": s.notes,
    }
    rows = [[m.label, m.value] for m in s.metrics]
    return ToolOutput(
        title="Tổng quan vận hành", summary=f"Ảnh chụp vận hành {args.horizon_days} ngày tới, lấy lúc {vn(s.generated_at)}",
        data=data, table=ToolTable(["Chỉ số", "Giá trị"], rows), notes=list(s.notes), link="/admin/ai-operations",
    )


STATE_LABEL = {"ongoing": "Đang bảo dưỡng", "upcoming": "Sắp bảo dưỡng", "due": "Sắp đến hạn", "overdue": "Quá hạn"}


def maintenance_overview(ctx: ToolContext, args: HorizonIn) -> ToolOutput:
    s = operations_snapshot(ctx.db, args.horizon_days, ctx.now)
    items, rows = [], []
    for m in s.maintenance:
        code = _vehicle_code(ctx, m.vehicle_id, m.license_plate)
        items.append({"xe": code, "loai": m.maintenance_type, "tu": m.start_date.isoformat(), "den": m.end_date.isoformat(),
                      "den_han": m.next_due_date.isoformat() if m.next_due_date else None, "tinh_trang": m.state})
        rows.append([code, m.license_plate, m.maintenance_type, f"{m.start_date:%d/%m}–{m.end_date:%d/%m/%Y}",
                     f"{m.next_due_date:%d/%m/%Y}" if m.next_due_date else "—", STATE_LABEL.get(m.state, m.state)])
    in_maintenance = [v for v in s.vehicle_issues if v.status == "MAINTENANCE"]
    counts = Counter(m.state for m in s.maintenance)
    return ToolOutput(
        title="Lịch bảo dưỡng xe", summary=f"{len(items)} mục bảo dưỡng trong {args.horizon_days} ngày tới; {len(in_maintenance)} xe đang ở trạng thái bảo dưỡng",
        data={"so_ngay": args.horizon_days, "theo_tinh_trang": dict(counts), "bao_duong": items,
              "xe_dang_bao_duong": [_vehicle_code(ctx, v.vehicle_id, v.license_plate) for v in in_maintenance]},
        table=ToolTable(["Mã", "Biển số", "Loại", "Thời gian", "Đến hạn", "Tình trạng"], rows),
        notes=["Chưa có quy tắc chặn xếp chuyến trong thời gian bảo dưỡng (D-08/Q6): chỉ là cảnh báo."],
        link="/admin/vehicles",
    )


def scheduling_conflicts(ctx: ToolContext, args: HorizonIn) -> ToolOutput:
    r = scheduling_report(ctx.db, args.horizon_days, ctx.now)
    items, rows = [], []
    for it in r.items:
        res = it.resolution
        plate = it.conflict.license_plate if it.conflict else "?"
        code = _trip_code(ctx, res.trip_id, res.departure_time, plate)
        alt_v = [_vehicle_code(ctx, v.vehicle_id, v.license_plate) for v in res.vehicle_alternatives]
        alt_d = [_driver_code(ctx, d.driver_id, d.full_name) for d in res.driver_alternatives]
        items.append({"chuyen": code, "ket_thuc": vn(res.end_time) if res.end_time else NO_END, "loai": it.kind, "ly_do": it.reasons, "can_thay": res.replace,
                      "xe_thay_the": alt_v, "tai_xe_thay_the": alt_d, "ghi_chu": res.notes})
        rows.append([code, "Trùng lịch" if it.kind == "conflict" else "Tài nguyên không hoạt động", "; ".join(it.reasons),
                     ", ".join(v.license_plate for v in res.vehicle_alternatives) or "—",
                     ", ".join(d.full_name for d in res.driver_alternatives) or "—"])
    return ToolOutput(
        title="Chuyến trùng lịch và phương án", summary=f"{len(items)} chuyến cần xem lại trong {args.horizon_days} ngày tới",
        data={"so_ngay": args.horizon_days, "muc": items, "ghi_chu": r.notes, "can_nguoi_quyet_dinh": True},
        table=ToolTable(["Chuyến", "Loại", "Lý do", "Xe thay thế", "Tài xế thay thế"], rows),
        notes=list(r.notes) + ["Phương án chỉ là đề xuất; không có gì được áp dụng tự động."], link="/admin/trips",
    )


class BookingRefIn(_Input):
    booking_ref: str = Field(..., pattern=r"^(?i:DH)-\d{2,3}$")


def _trips_of(db: Session, booking_id) -> list[Trip]:
    return db.query(Trip).filter(Trip.booking_id == booking_id).order_by(Trip.created_at).all()


def booking_detail(ctx: ToolContext, args: BookingRefIn) -> ToolOutput:
    booking_id = ctx.refs.resolve_uuid(args.booking_ref, "booking")
    if booking_id is None:
        raise ToolError(f"Không có đơn {args.booking_ref.upper()} trong cuộc trò chuyện này. Hãy tìm đơn trước.", 404)
    try:
        b = booking_service.get(ctx.db, booking_id, ctx.user)
    except HTTPException as exc:
        raise _from_http(exc) from exc
    code = _booking_code(ctx, b)
    trips = [t for t in _trips_of(ctx.db, b.id) if (t.status or "").upper() != NON_OCCUPYING]
    trip_rows = []
    for t in trips:
        vehicle = ctx.db.get(Vehicle, t.vehicle_id)
        driver = ctx.db.get(Driver, t.driver_id)
        name = driver.user.full_name if driver and getattr(driver, "user", None) else None
        trip_rows.append({"ma": _trip_code(ctx, t.id, b.departure_time, vehicle.license_plate if vehicle else "?"),
                          "trang_thai": t.status, "xe": _vehicle_code(ctx, t.vehicle_id, vehicle.license_plate if vehicle else "?"),
                          "tai_xe": _driver_code(ctx, t.driver_id, name)})
    data: dict[str, Any] = {
        "ma": code, "trang_thai": b.status, "khoi_hanh": vn(b.departure_time), "ve": booking_end(b),
        "so_khach": b.passenger_count, "so_cho_yeu_cau": b.requested_seat_capacity, "chuyen": trip_rows,
    }
    notes: list[str] = []
    if not trips and (b.status or "").upper() not in FINAL_STATUSES:
        data["giai_thich"] = "Đơn chưa có chuyến nào, nên chưa có xe và tài xế. Tài xế chỉ được phân công khi nhân viên tạo chuyến."
        avail = check_availability(ctx.db, b.departure_time, valid_return(b), b.requested_seat_capacity)
        excluded = Counter(reason for e in avail.excluded_drivers for reason in e.reasons)
        data["kiem_tra_san_sang"] = {
            "so_xe_dat_dieu_kien": len(avail.vehicles), "so_tai_xe_dat_dieu_kien": len(avail.drivers),
            "ly_do_tai_xe_bi_loai": dict(excluded.most_common(5)),
            "ly_do_xe_bi_loai": dict(Counter(r for e in avail.excluded_vehicles for r in e.reasons).most_common(5)),
        }
        if avail.window.open_ended:
            data["kiem_tra_san_sang"]["pham_vi"] = "Chỉ kiểm tra tại thời điểm khởi hành vì đơn chưa có giờ về hợp lệ; cần giờ về trước khi tạo chuyến."
        notes = list(avail.notes) + ["Không có phân công nào được thực hiện; nhân viên tạo chuyến trên màn hình Chuyến đi."]
    rows = [["Trạng thái", b.status], ["Khởi hành", vn(b.departure_time)], ["Về", booking_end(b)],
            ["Khách / chỗ", f"{b.passenger_count} / {b.requested_seat_capacity}"], ["Hành trình", f"{_short(b.pickup_address, 60)} → {_short(b.destination, 60)}"],
            ["Số chuyến đã xếp", str(len(trips))]]
    if "kiem_tra_san_sang" in data:
        k = data["kiem_tra_san_sang"]
        rows += [["Xe đạt điều kiện", str(k["so_xe_dat_dieu_kien"])], ["Tài xế đạt điều kiện", str(k["so_tai_xe_dat_dieu_kien"])]]
    return ToolOutput(title=f"Chi tiết đơn {code}", summary=f"Đơn {code}: {b.status}, {len(trips)} chuyến", data=data,
                      table=ToolTable(["Mục", "Giá trị"], rows), notes=notes, link="/admin/bookings")


class TripRefIn(_Input):
    trip_ref: str = Field(..., pattern=r"^(?i:CH)-\d{2,3}$")


def trip_detail(ctx: ToolContext, args: TripRefIn) -> ToolOutput:
    trip_id = ctx.refs.resolve_uuid(args.trip_ref, "trip")
    if trip_id is None:
        raise ToolError(f"Không có chuyến {args.trip_ref.upper()} trong cuộc trò chuyện này. Hãy tìm chuyến trước.", 404)
    try:
        t = trip_service.get(ctx.db, trip_id, ctx.user)
    except HTTPException as exc:
        raise _from_http(exc) from exc
    vehicle = ctx.db.get(Vehicle, t.vehicle_id)
    plate = vehicle.license_plate if vehicle else "?"
    is_driver = (ctx.user.role or "").upper() == "DRIVER"
    data: dict[str, Any] = {"trang_thai": t.status, "xe": plate, "bat_dau_thuc_te": vn(t.actual_start), "ket_thuc_thuc_te": vn(t.actual_end)}
    rows = [["Trạng thái", t.status], ["Xe", plate], ["Bắt đầu thực tế", vn(t.actual_start)], ["Kết thúc thực tế", vn(t.actual_end)]]
    departure = None
    if not is_driver:
        # DRIVER cannot read bookings (P-08 pending): booking times only for staff.
        b = ctx.db.get(Booking, t.booking_id)
        if b is not None:
            departure = b.departure_time
            data.update({"don": _booking_code(ctx, b), "khoi_hanh": vn(b.departure_time), "ve": booking_end(b)})
            rows += [["Khởi hành (theo đơn)", vn(b.departure_time)], ["Về (theo đơn)", booking_end(b)]]
        driver = ctx.db.get(Driver, t.driver_id)
        name = driver.user.full_name if driver and getattr(driver, "user", None) else None
        data["tai_xe"] = _driver_code(ctx, t.driver_id, name)
        rows.append(["Tài xế", name or "—"])
    code = _trip_code(ctx, t.id, departure, plate)
    data["ma"] = code
    return ToolOutput(title=f"Chi tiết chuyến {code}", summary=f"Chuyến {code}: {t.status}", data=data,
                      table=ToolTable(["Mục", "Giá trị"], rows), link="/driver/trips" if is_driver else "/admin/trips")


class SearchDocumentsIn(_Input):
    query: str = Field(..., min_length=2, max_length=200)


def search_documents(ctx: ToolContext, args: SearchDocumentsIn) -> ToolOutput:
    """Local keyword search in the user's open documents. Snippets go to the
    screen only: document text reaches the AI provider only through the
    document panel, with consent."""
    from app.services.ai.documents.assistant import search
    from app.services.ai.documents.store import document_store

    rows, found = [], []
    for stored in document_store.list(ctx.doc_owner):
        code = ctx.refs.code("document", stored.id, label=stored.doc.name, hint=f"tài liệu loại {stored.doc.kind}")
        hits = search(stored, args.query, limit=5)
        found.append({"tai_lieu": code, "so_ket_qua": len(hits), "vi_tri": [h.label for h in hits]})
        rows += [[code, stored.doc.name, h.label, h.snippet] for h in hits]
    if not found:
        raise ToolError("Bạn chưa mở tài liệu nào. Tải tài liệu lên ở mục Tài liệu trước.", 404)
    return ToolOutput(
        title="Tìm trong tài liệu", summary=f"{len(rows)} vị trí khớp với “{args.query}”",
        data={"truy_van": args.query, "ket_qua": found,
              "luu_y": "Nội dung đoạn khớp chỉ hiển thị cho người dùng; muốn AI phân tích nội dung, dùng mục Tài liệu."},
        table=ToolTable(["Mã", "Tài liệu", "Vị trí", "Đoạn khớp"], rows),
    )


# --- READ: customer ------------------------------------------------------------

class MyBookingsIn(_Input):
    status: Optional[str] = Field(None, pattern=r"^[A-Za-z_]{2,20}$")
    limit: int = Field(10, ge=1, le=ROW_LIMIT)


def my_bookings(ctx: ToolContext, args: MyBookingsIn) -> ToolOutput:
    result = booking_service.get_multi(ctx.db, ctx.user, limit=args.limit, status=args.status.upper() if args.status else None)
    items = result["items"]
    trips = _trip_counts(ctx.db, [b.id for b in items])
    rows, data_rows = [], []
    for b in items:
        code = _booking_code(ctx, b)
        data_rows.append({"ma": code, "trang_thai": b.status, "khoi_hanh": vn(b.departure_time), "ve": booking_end(b),
                          "so_khach": b.passenger_count, "diem_don": _short(b.pickup_address, 60), "diem_den": _short(b.destination, 60),
                          "da_xep_xe": trips.get(b.id, 0) > 0})
        rows.append([code, b.status, vn(b.departure_time), f"{_short(b.pickup_address)} → {_short(b.destination)}",
                     "Đã xếp xe" if trips.get(b.id, 0) else "Chưa xếp xe"])
    return ToolOutput(
        title="Đơn của tôi", summary=f"{result['total']} đơn" + (f", hiển thị {len(items)}" if result["total"] > len(items) else ""),
        data={"tong_so": result["total"], "don": data_rows},
        table=ToolTable(["Mã", "Trạng thái", "Khởi hành", "Hành trình", "Xe"], rows), link="/my-bookings",
    )


def my_booking_detail(ctx: ToolContext, args: BookingRefIn) -> ToolOutput:
    booking_id = ctx.refs.resolve_uuid(args.booking_ref, "booking")
    if booking_id is None:
        raise ToolError(f"Không có đơn {args.booking_ref.upper()} trong cuộc trò chuyện này.", 404)
    try:
        b = booking_service.get(ctx.db, booking_id, ctx.user)  # CUSTOMER: own booking only
    except HTTPException as exc:
        raise _from_http(exc) from exc
    code = _booking_code(ctx, b)
    assigned = _trip_counts(ctx.db, [b.id]).get(b.id, 0) > 0
    data = {"ma": code, "trang_thai": b.status, "khoi_hanh": vn(b.departure_time), "ve": booking_end(b),
            "so_khach": b.passenger_count, "diem_don": _short(b.pickup_address, 80), "diem_den": _short(b.destination, 80),
            "da_xep_xe": assigned}
    rows = [["Trạng thái", b.status], ["Khởi hành", vn(b.departure_time)], ["Về", booking_end(b)],
            ["Số khách", str(b.passenger_count)], ["Hành trình", f"{_short(b.pickup_address, 80)} → {_short(b.destination, 80)}"],
            ["Xếp xe", "Đã xếp" if assigned else "Chưa xếp"]]
    return ToolOutput(title=f"Đơn {code}", summary=f"Đơn {code}: {b.status}", data=data,
                      table=ToolTable(["Mục", "Giá trị"], rows), link=f"/my-bookings/{b.id}")


# --- READ: driver ---------------------------------------------------------------

class MyTripsIn(_Input):
    status: Optional[str] = Field(None, pattern=r"^[A-Za-z_]{2,20}$")
    limit: int = Field(10, ge=1, le=ROW_LIMIT)


def my_trips(ctx: ToolContext, args: MyTripsIn) -> ToolOutput:
    result = trip_service.get_multi(ctx.db, ctx.user, limit=args.limit, status=args.status.upper() if args.status else None)
    rows, data_rows = [], []
    for t in result["items"]:
        vehicle = ctx.db.get(Vehicle, t.vehicle_id)
        plate = vehicle.license_plate if vehicle else "?"
        code = _trip_code(ctx, t.id, None, plate)
        data_rows.append({"ma": code, "trang_thai": t.status, "xe": plate, "bat_dau_thuc_te": vn(t.actual_start)})
        rows.append([code, t.status, plate, vn(t.actual_start), vn(t.actual_end)])
    return ToolOutput(
        title="Chuyến của tôi", summary=f"{result['total']} chuyến được phân công",
        data={"tong_so": result["total"], "chuyen": data_rows},
        table=ToolTable(["Mã", "Trạng thái", "Xe", "Bắt đầu", "Kết thúc"], rows), link="/driver/trips",
    )


# --- PREPARE ----------------------------------------------------------------------

PAGES: dict[str, tuple[str, str, frozenset[str]]] = {
    "bookings": ("/admin/bookings", "Quản lý đơn đặt xe", STAFF),
    "trips": ("/admin/trips", "Chuyến đi", STAFF),
    "schedule": ("/admin/schedule", "Lịch xe", STAFF),
    "vehicles": ("/admin/vehicles", "Xe và bảo dưỡng", STAFF),
    "drivers": ("/admin/drivers", "Tài xế", STAFF),
    "operations": ("/admin/operations", "Vận hành và sự cố", STAFF),
    "ai_operations": ("/admin/ai-operations", "Copilot vận hành", STAFF),
    "booking_analytics": ("/admin/booking-analytics", "Phân tích đơn", STAFF),
    "smart_booking": ("/admin/ai-assistant", "Trợ lý đặt chuyến", STAFF),
    "book": ("/book", "Đặt xe", CUSTOMER),
    "my_bookings": ("/my-bookings", "Đơn của tôi", CUSTOMER),
    "driver_trips": ("/driver/trips", "Chuyến của tôi", DRIVER),
    "profile": ("/profile", "Tài khoản", STAFF | CUSTOMER | DRIVER),
}


class SuggestPageIn(_Input):
    page: Literal[tuple(PAGES)]  # type: ignore[valid-type]
    reason: Optional[str] = Field(None, max_length=200)


def suggest_page(ctx: ToolContext, args: SuggestPageIn) -> ToolOutput:
    path, title, roles = PAGES[args.page]
    if (ctx.user.role or "").upper() not in roles:
        raise ToolError("Trang này không dành cho vai trò của bạn.", 403)
    return ToolOutput(title=f"Mở trang: {title}", summary=args.reason or f"Thực hiện trên trang {title}.",
                      data={"trang": title}, link=path)


class DraftTextIn(_Input):
    task: Literal["email", "report", "notice", "customer_message", "summarize", "translate", "proofread", "rewrite_professional"]
    brief: str = Field(..., min_length=3, max_length=2000)
    target_language: Literal["vi", "en", "ko"] = "vi"
    tone: Literal["formal", "friendly", "neutral"] = "formal"

    @field_validator("brief")
    @classmethod
    def strip(cls, value: str) -> str:
        return value.strip()


def draft_text(ctx: ToolContext, args: DraftTextIn) -> ToolOutput:
    from app.schemas.ai_copilot import WritingRequest

    if ctx.writer is None:
        raise ToolError("Soạn thảo không khả dụng.", 503)
    draft = ctx.writer(WritingRequest(task=args.task, text=args.brief, target_language=args.target_language, tone=args.tone))
    return ToolOutput(title="Bản nháp", summary=draft.title or "Bản nháp văn bản", data={}, draft=draft.model_dump(),
                      notes=["Bản nháp chưa được gửi cho ai. Xem lại, sửa và sao chép khi dùng."])


# --- registry --------------------------------------------------------------------

READ_CONFIRM = "Không cần xác nhận: chỉ đọc, sau khi kiểm tra quyền."
PREPARE_CONFIRM = "Không cần xác nhận: chỉ tạo bản nháp hoặc gợi ý, không ghi dữ liệu."
WRITE_CONFIRM = "Bắt buộc: người dùng xem trước và bấm Xác nhận; backend kiểm tra lại quyền và dữ liệu trước khi ghi."

_TOOLS: list[Tool] = [
    Tool("search_bookings", "Tìm đơn đặt xe theo trạng thái (PENDING, QUOTED, CONFIRMED, COMPLETED, REJECTED, CANCELLED) "
         "và/hoặc khoảng ngày khởi hành/tạo. 'Đơn chưa xử lý' = status PENDING.", SearchBookingsIn, STAFF, "READ",
         "GET /api/v1/bookings", READ_CONFIRM, "Danh sách đơn (mã DH-xx, trạng thái, giờ, số khách, số chuyến đã xếp).", run=search_bookings),
    Tool("booking_statistics", "Thống kê đơn trong một khoảng ngày (số đơn theo trạng thái, đơn chờ xử lý, đơn sắp đi chưa có chuyến). "
         "Dùng cho 'tổng hợp hoạt động tuần này'. Không có doanh thu.", StatisticsIn, STAFF, "READ",
         "GET /api/v1/bookings/analytics", READ_CONFIRM, "Số liệu tổng hợp đã tính trên dữ liệu thật.", run=booking_statistics),
    Tool("operations_overview", "Tổng quan vận hành N ngày tới: xe, tài xế, chuyến cần kiểm tra, số cặp trùng lịch, sự cố gần đây.",
         HorizonIn, STAFF, "READ", "GET /api/v1/ai/operations/snapshot", READ_CONFIRM, "Ảnh chụp vận hành có mã XE/TX/CH.",
         run=operations_overview),
    Tool("maintenance_overview", "Xe đang bảo dưỡng, sắp bảo dưỡng, sắp đến hạn hoặc quá hạn trong N ngày tới.", HorizonIn, STAFF, "READ",
         "GET /api/v1/ai/operations/snapshot", READ_CONFIRM, "Danh sách bảo dưỡng theo xe.", run=maintenance_overview),
    Tool("scheduling_conflicts", "Các chuyến trùng xe/tài xế hoặc dùng xe/tài xế không hoạt động trong N ngày tới, kèm phương án thay thế "
         "theo quy tắc (không áp dụng).", HorizonIn, STAFF, "READ", "GET /api/v1/ai/scheduling/report", READ_CONFIRM,
         "Danh sách chuyến cần xem lại và phương án.", run=scheduling_conflicts),
    Tool("booking_detail", "Chi tiết một đơn đã có mã DH-xx trong cuộc trò chuyện; giải thích vì sao đơn chưa có chuyến/xe/tài xế "
         "(kiểm tra sẵn sàng, không phân công).", BookingRefIn, STAFF, "READ", "GET /api/v1/bookings/{id}", READ_CONFIRM,
         "Trạng thái đơn, chuyến đã xếp, kết quả kiểm tra sẵn sàng.", run=booking_detail),
    Tool("trip_detail", "Chi tiết một chuyến đã có mã CH-xx trong cuộc trò chuyện.", TripRefIn, STAFF | DRIVER, "READ",
         "GET /api/v1/trips/{id}", READ_CONFIRM, "Trạng thái chuyến, xe, (nhân viên: giờ theo đơn, tài xế).", run=trip_detail),
    Tool("search_documents", "Tìm từ khoá trong các tài liệu người dùng đã tải lên (chỉ hiển thị vị trí, không đọc nội dung).",
         SearchDocumentsIn, STAFF, "READ", "GET /api/v1/ai/documents/{id}/search", READ_CONFIRM, "Vị trí khớp trong tài liệu.",
         run=search_documents),
    Tool("my_bookings", "Đơn đặt xe của chính khách hàng đang đăng nhập (có thể lọc theo trạng thái).", MyBookingsIn, CUSTOMER, "READ",
         "GET /api/v1/bookings", READ_CONFIRM, "Đơn của chính khách hàng.", run=my_bookings),
    Tool("my_booking_detail", "Chi tiết một đơn của chính khách hàng (mã DH-xx trong cuộc trò chuyện).", BookingRefIn, CUSTOMER, "READ",
         "GET /api/v1/bookings/{id}", READ_CONFIRM, "Trạng thái và lịch trình đơn.", run=my_booking_detail),
    Tool("my_trips", "Chuyến được phân công cho chính tài xế đang đăng nhập.", MyTripsIn, DRIVER, "READ", "GET /api/v1/trips",
         READ_CONFIRM, "Chuyến của chính tài xế.", run=my_trips),
    Tool("suggest_page", "Gợi ý mở trang phù hợp để người dùng tự thao tác (ví dụ đặt xe, tạo chuyến, sửa lịch).", SuggestPageIn,
         STAFF | CUSTOMER | DRIVER, "PREPARE", "—", PREPARE_CONFIRM, "Đường dẫn trang.", run=suggest_page),
    Tool("draft_text", "Soạn bản nháp email, báo cáo, thông báo, tin nhắn khách hàng, tóm tắt, dịch, sửa lỗi hoặc viết lại.",
         DraftTextIn, STAFF, "PREPARE", "POST /api/v1/ai/writing", PREPARE_CONFIRM, "Bản nháp để xem, sửa, sao chép.", run=draft_text),
]

REGISTRY: dict[str, Tool] = {t.name: t for t in _TOOLS}


def register(tool: Tool) -> None:
    REGISTRY[tool.name] = tool


def tools_for(role: str) -> list[Tool]:
    role = (role or "").upper()
    return [t for t in REGISTRY.values() if role in t.roles]


def _type_text(annotation: Any) -> str:
    origin, args = get_origin(annotation), get_args(annotation)
    if origin is Literal:
        return " | ".join(repr(a) for a in args)
    if origin in (Union, UnionType):
        inner = [a for a in args if a is not type(None)]
        return " | ".join(_type_text(a) for a in inner)
    if annotation is date:
        return "ngày YYYY-MM-DD"
    if annotation is datetime:
        return "thời điểm ISO 8601"
    return getattr(annotation, "__name__", str(annotation))


def catalogue(role: str) -> str:
    """Prompt text describing the tools of one role (names, kind, arguments)."""
    lines = []
    for tool in tools_for(role):
        fields = []
        for name, info in tool.input_model.model_fields.items():
            required = "bắt buộc" if info.is_required() else f"mặc định {info.default!r}"
            kind = _type_text(info.annotation)
            if tool.name == "suggest_page" and name == "page":
                kind = " | ".join(repr(k) for k, (_, _, roles) in PAGES.items() if (role or "").upper() in roles)
            fields.append(f"{name}: {kind} ({required})")
        lines.append(f"- {tool.name} [{tool.kind}]: {tool.description} Tham số: {', '.join(fields) or 'không có'}.")
    return "\n".join(lines)


# WRITE tools register themselves (they need the helpers above).
from app.services.ai.copilot import write_tools  # noqa: E402,F401
