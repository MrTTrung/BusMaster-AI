"""The only two WRITE tools (owner decision 2026-12-23).

- report_incident: record an incident on a trip. DRIVER only for a trip
  assigned to them, ADMIN/STAFF for any trip (same rule as
  POST /trips/{id}/incidents).
- create_maintenance: record a maintenance period for a vehicle, ADMIN/STAFF
  (same as POST /vehicles/{id}/maintenance). It does not change the vehicle
  status or touch trips: maintenance blocking is not approved (D-08/Q6).

``prepare`` validates and builds the preview the user sees; nothing is
written. ``execute`` runs only after the user confirms: it repeats the
checks through the existing service, stages an ``ai_action.*`` audit event
and commits in the same transaction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Literal, Optional
from uuid import UUID

from fastapi import HTTPException
from pydantic import Field, field_validator, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.incident import Incident
from app.models.maintenance import Maintenance
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.incident import TripIncidentCreate
from app.schemas.maintenance import MaintenanceCreate
from app.services import audit
from app.services.ai.copilot.tools import (
    DRIVER,
    STAFF,
    WRITE_CONFIRM,
    Tool,
    ToolContext,
    ToolError,
    _from_http,
    _Input,
    _trip_code,
    _vehicle_code,
    register,
    vn,
)
from app.services.incident import incident_service
from app.services.maintenance import maintenance_service
from app.services.trip import trip_service

INCIDENT_TYPE_LABEL = {"VEHICLE": "Xe", "DRIVER": "Tài xế", "PASSENGER": "Hành khách", "ROUTE": "Lộ trình", "OTHER": "Khác"}
CATEGORY_LABEL = {"COLLISION": "Va chạm", "BREAKDOWN": "Hỏng xe", "SEVERE_TRAFFIC": "Kẹt xe nghiêm trọng",
                  "CUSTOMER_LATE": "Khách đến muộn", "OTHER": "Khác"}


@dataclass
class ActionPreview:
    title: str
    impact: list[str]
    fields: list[list[str]]
    args: dict[str, Any]  # normalised, ids resolved; kept on the server only
    warnings: list[str] = field(default_factory=list)


@dataclass
class ActionOutcome:
    message: str
    record: list[list[str]]
    link: Optional[str] = None
    record_id: Optional[str] = None


# --- report_incident -------------------------------------------------------------

class ReportIncidentIn(_Input):
    trip_ref: str = Field(..., pattern=r"^(?i:CH)-\d{2,3}$")
    incident_type: Literal["VEHICLE", "DRIVER", "PASSENGER", "ROUTE", "OTHER"]
    category: Literal["COLLISION", "BREAKDOWN", "SEVERE_TRAFFIC", "CUSTOMER_LATE", "OTHER"]
    description: str = Field(..., min_length=5, max_length=2000)
    occurred_at: Optional[datetime] = None

    @field_validator("incident_type", "category", mode="before")
    @classmethod
    def upper(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("occurred_at")
    @classmethod
    def not_future(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is not None:
            aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
            if aware > datetime.now(timezone.utc):
                raise ValueError("thời điểm xảy ra không được ở tương lai")
        return value


def _trip_for(ctx_db: Session, user: User, trip_id: UUID) -> Trip:
    try:
        return trip_service.get(ctx_db, trip_id, user)  # DRIVER: own trip only
    except HTTPException as exc:
        raise _from_http(exc) from exc


def prepare_incident(ctx: ToolContext, args: ReportIncidentIn) -> ActionPreview:
    trip_id = ctx.refs.resolve_uuid(args.trip_ref, "trip")
    if trip_id is None:
        raise ToolError(f"Không có chuyến {args.trip_ref.upper()} trong cuộc trò chuyện này. Hãy xem danh sách chuyến trước.", 404)
    trip = _trip_for(ctx.db, ctx.user, trip_id)
    vehicle = ctx.db.get(Vehicle, trip.vehicle_id)
    plate = vehicle.license_plate if vehicle else "?"
    code = _trip_code(ctx, trip.id, None, plate)
    when = vn(args.occurred_at) if args.occurred_at else "lúc bạn xác nhận"
    return ActionPreview(
        title=f"Báo sự cố cho chuyến {code}",
        impact=[
            f"Tạo 1 bản ghi sự cố gắn với chuyến {code} (xe {plate}).",
            "Không thay đổi trạng thái chuyến, đơn, xe hay thanh toán.",
            "Thao tác được ghi vào nhật ký kiểm toán.",
        ],
        fields=[["Chuyến", f"{code} · xe {plate}"], ["Loại", INCIDENT_TYPE_LABEL[args.incident_type]],
                ["Nhóm", CATEGORY_LABEL[args.category]], ["Mô tả", args.description], ["Thời điểm", when]],
        args={"trip_id": str(trip.id), "trip_code": code, "incident_type": args.incident_type, "category": args.category,
              "description": args.description, "occurred_at": args.occurred_at.isoformat() if args.occurred_at else None},
    )


def execute_incident(db: Session, user: User, args: dict, action_id: str) -> ActionOutcome:
    trip_id = UUID(args["trip_id"])
    body = TripIncidentCreate(incident_type=args["incident_type"], category=args["category"], description=args["description"],
                              occurred_at=datetime.fromisoformat(args["occurred_at"]) if args.get("occurred_at") else None)
    _trip_for(db, user, trip_id)  # re-check access with fresh data
    audit.stage(db, user, "ai_action.incident_report", new_of=Incident,
                after=lambda inc: audit.snapshot(inc, ("trip_id", "incident_type", "category", "occurred_at")),
                source="ai_copilot", action_id=action_id)
    try:
        incident = incident_service.create_for_trip(db, trip_id, body, user)
    except HTTPException:
        db.info.pop("audit_pending", None)
        raise
    return ActionOutcome(
        message=f"Đã ghi nhận sự cố cho chuyến {args['trip_code']}.",
        record=[["Chuyến", args["trip_code"]], ["Loại", INCIDENT_TYPE_LABEL.get(incident.incident_type, incident.incident_type)],
                ["Nhóm", CATEGORY_LABEL.get(incident.category, incident.category)], ["Thời điểm", vn(incident.occurred_at)],
                ["Trạng thái", "Đã lưu vào hệ thống"]],
        link="/driver/trips" if (user.role or "").upper() == "DRIVER" else "/admin/operations",
        record_id=str(incident.id),
    )


# --- create_maintenance -------------------------------------------------------------

_PLATE_CHARS = re.compile(r"[^A-Z0-9]")


def _plate_key(value: str) -> str:
    return _PLATE_CHARS.sub("", value.upper())


class CreateMaintenanceIn(_Input):
    vehicle_ref: Optional[str] = Field(None, pattern=r"^(?i:XE)-\d{2,3}$")
    license_plate: Optional[str] = Field(None, min_length=3, max_length=20)
    maintenance_type: str = Field(..., min_length=1, max_length=50)
    start_date: date
    end_date: date
    next_due_date: Optional[date] = None
    description: Optional[str] = Field(None, max_length=2000)

    @model_validator(mode="after")
    def check(self):
        if bool(self.vehicle_ref) == bool(self.license_plate):
            raise ValueError("cần đúng một trong vehicle_ref hoặc license_plate")
        if self.end_date < self.start_date:
            raise ValueError("end_date phải từ start_date trở đi")
        return self


def _find_vehicle(ctx: ToolContext, args: CreateMaintenanceIn) -> Vehicle:
    if args.vehicle_ref:
        vehicle_id = ctx.refs.resolve_uuid(args.vehicle_ref, "vehicle")
        vehicle = ctx.db.get(Vehicle, vehicle_id) if vehicle_id else None
        if vehicle is None:
            raise ToolError(f"Không có xe {args.vehicle_ref.upper()} trong cuộc trò chuyện này.", 404)
        return vehicle
    key = _plate_key(args.license_plate or "")
    matches = [v for v in ctx.db.query(Vehicle).filter(func.length(Vehicle.license_plate) <= 20).all()
               if _plate_key(v.license_plate) == key] if key else []
    if not matches:
        raise ToolError(f"Không tìm thấy xe biển số {args.license_plate}. Vui lòng kiểm tra lại biển số.", 404)
    if len(matches) > 1:
        raise ToolError("Có nhiều xe trùng biển số này; vui lòng chọn xe trên màn hình Xe.", 409)
    return matches[0]


def _overlapping_trips(db: Session, vehicle_id, start: date, end: date) -> int:
    from app.services.ai.copilot.tools import _bounds

    lo, hi = _bounds(start, end)
    trip_end = func.coalesce(Booking.return_time, Booking.departure_time)
    return (
        db.query(func.count(Trip.id)).join(Booking, Booking.id == Trip.booking_id)
        .filter(Trip.vehicle_id == vehicle_id, func.upper(Trip.status) != "CANCELLED",
                Booking.departure_time < hi, trip_end >= lo)
        .scalar() or 0
    )


def prepare_maintenance(ctx: ToolContext, args: CreateMaintenanceIn) -> ActionPreview:
    vehicle = _find_vehicle(ctx, args)
    code = _vehicle_code(ctx, vehicle.id, vehicle.license_plate)
    warnings = []
    busy = _overlapping_trips(ctx.db, vehicle.id, args.start_date, args.end_date)
    if busy:
        warnings.append(f"Xe có {busy} chuyến trong thời gian này. Hệ thống không tự dời hay huỷ chuyến; "
                        "quy tắc chặn bảo dưỡng chưa được duyệt (D-08/Q6), vui lòng xử lý trên màn hình Chuyến đi.")
    if not vehicle.is_active:
        warnings.append("Xe đang ở trạng thái ngừng hoạt động.")
    return ActionPreview(
        title=f"Tạo lịch bảo dưỡng cho xe {vehicle.license_plate}",
        impact=[
            f"Tạo 1 bản ghi bảo dưỡng cho xe {vehicle.license_plate} ({code}).",
            "Không tự đổi trạng thái xe, không dời hay huỷ chuyến.",
            "Thao tác được ghi vào nhật ký kiểm toán.",
        ],
        fields=[["Xe", f"{vehicle.license_plate} · {vehicle.vehicle_type}"], ["Loại bảo dưỡng", args.maintenance_type],
                ["Thời gian", f"{args.start_date:%d/%m/%Y} – {args.end_date:%d/%m/%Y}"],
                ["Đến hạn tiếp theo", f"{args.next_due_date:%d/%m/%Y}" if args.next_due_date else "—"],
                ["Ghi chú", args.description or "—"]],
        args={"vehicle_id": str(vehicle.id), "license_plate": vehicle.license_plate, "maintenance_type": args.maintenance_type,
              "start_date": args.start_date.isoformat(), "end_date": args.end_date.isoformat(),
              "next_due_date": args.next_due_date.isoformat() if args.next_due_date else None, "description": args.description},
        warnings=warnings,
    )


def execute_maintenance(db: Session, user: User, args: dict, action_id: str) -> ActionOutcome:
    body = MaintenanceCreate(
        maintenance_type=args["maintenance_type"], start_date=date.fromisoformat(args["start_date"]),
        end_date=date.fromisoformat(args["end_date"]),
        next_due_date=date.fromisoformat(args["next_due_date"]) if args.get("next_due_date") else None,
        description=args.get("description"),
    )
    audit.stage(db, user, "ai_action.maintenance_create", new_of=Maintenance,
                after=lambda m: audit.snapshot(m, ("vehicle_id", "maintenance_type", "start_date", "end_date", "next_due_date")),
                source="ai_copilot", action_id=action_id)
    try:
        record = maintenance_service.create(db, UUID(args["vehicle_id"]), body)  # re-checks the vehicle exists
    except HTTPException:
        db.info.pop("audit_pending", None)
        raise
    return ActionOutcome(
        message=f"Đã tạo lịch bảo dưỡng cho xe {args['license_plate']}.",
        record=[["Xe", args["license_plate"]], ["Loại", record.maintenance_type],
                ["Thời gian", f"{record.start_date:%d/%m/%Y} – {record.end_date:%d/%m/%Y}"], ["Trạng thái", "Đã lưu vào hệ thống"]],
        link="/admin/vehicles", record_id=str(record.id),
    )


register(Tool(
    "report_incident", "Chuẩn bị báo sự cố cho một chuyến đã có mã CH-xx (xe hỏng, va chạm, kẹt xe, khách đến muộn…). "
    "Chỉ tạo bản xem trước; người dùng tự xác nhận.", ReportIncidentIn, DRIVER | STAFF, "WRITE",
    "POST /api/v1/trips/{trip_id}/incidents", WRITE_CONFIRM, "Bản ghi sự cố mới (sau khi xác nhận).",
    prepare=prepare_incident, execute=execute_incident,
))
register(Tool(
    "create_maintenance", "Chuẩn bị tạo lịch bảo dưỡng cho một xe (theo mã XE-xx hoặc biển số). Chỉ tạo bản xem trước; "
    "người dùng tự xác nhận. Không đổi trạng thái xe hay chuyến.", CreateMaintenanceIn, STAFF, "WRITE",
    "POST /api/v1/vehicles/{vehicle_id}/maintenance", WRITE_CONFIRM, "Bản ghi bảo dưỡng mới (sau khi xác nhận).",
    prepare=prepare_maintenance, execute=execute_maintenance,
))
