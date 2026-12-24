"""Import fleet and Shared Ride data from CSV files (SM-K).

    python -m app.cli.import_data --as ADMIN_EMAIL [--organization CODE] [--dry-run] KIND FILE.csv

KIND is one of: vehicles, stops, routes, fares, trips. Import in that order.
Run on the server, like the other CLIs (it connects using backend/.env).
CSV: UTF-8 (with or without BOM), comma separated, header row as in
docs/enterprise/import-templates/.

Rules (SM-K):
- Every row goes through the same service as the admin screens, so validation,
  branch checks, conflict checks and the audit trail apply.
- Nothing is approved or opened by the import: stops start PENDING_APPROVAL,
  vehicle profiles start DRAFT, trips start SCHEDULED (not bookable). An ADMIN
  approves stops and profiles, and opens trips, in the admin screens.
- Idempotent and never overwrites: a row whose key already exists is skipped
  (vehicle: license plate; stop/route: code; fares: a route that already has
  fares; trip: same route, vehicle and departure time).
- The whole file is checked first; if any row is invalid nothing is written.
  Rows are then written one by one; on a refusal the import stops and can be
  run again after the fix (rows already written are skipped).
- No photos (file storage is not approved, Q-04) and no driver accounts
  (drivers go through the driver application and document verification).
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Optional

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.cli.seed_journal import SeedError, resolve_actor
from app.models.driver import Driver
from app.models.mobility import RideTrip, Route, RouteFare, Stop
from app.models.organization import Branch
from app.models.profile import VehicleProfile
from app.models.vehicle import Vehicle
from app.schemas.mobility import FareIn, RideTripCreate, RouteCreate, RouteStopIn, StopCreate
from app.schemas.profile import VehicleProfileIn
from app.schemas.vehicle import VehicleCreate
from app.services import audit, profiles
from app.services.mobility import routes as route_service
from app.services.mobility import stops as stop_service
from app.services.mobility import trips as trip_service
from app.services.vehicle import vehicle_service

COLUMNS: dict[str, tuple[str, ...]] = {
    "vehicles": ("license_plate", "vehicle_type", "seat_capacity", "brand", "model", "manufacture_year",
                 "fuel_consumption", "registration_expiry", "insurance_expiry", "current_odometer",
                 "headline", "description", "amenities"),
    "stops": ("branch_code", "code", "name", "address", "lat", "lng"),
    "routes": ("route_code", "route_name", "branch_code", "stop_code", "minutes_from_start",
               "allow_pickup", "allow_dropoff"),
    "fares": ("route_code", "from_stop_code", "to_stop_code", "amount_per_seat"),
    "trips": ("route_code", "license_plate", "driver_license_number", "departure_time", "seat_capacity"),
}
REQUIRED: dict[str, tuple[str, ...]] = {
    "vehicles": ("license_plate", "vehicle_type", "seat_capacity"),
    "stops": ("branch_code", "code", "name", "address"),
    "routes": ("route_code", "route_name", "branch_code", "stop_code", "minutes_from_start"),
    "fares": ("route_code", "from_stop_code", "to_stop_code", "amount_per_seat"),
    "trips": ("route_code", "license_plate", "driver_license_number", "departure_time"),
}
VEHICLE_FIELDS = ("license_plate", "vehicle_type", "seat_capacity", "brand", "model", "manufacture_year")


class ImportFileError(ValueError):
    """The file cannot be imported; nothing was written."""


@dataclass
class Report:
    created: list[str] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


Row = dict[str, Optional[str]]


def read_rows(path: Path, kind: str) -> list[tuple[int, Row]]:
    """Rows as (line number, values); blank cells become None."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            header = [h.strip() for h in (reader.fieldnames or [])]
            missing = [c for c in REQUIRED[kind] if c not in header]
            if missing:
                raise ImportFileError(f"Thiếu cột: {', '.join(missing)}")
            unknown = [h for h in header if h not in COLUMNS[kind]]
            if unknown:
                raise ImportFileError(f"Cột không được hỗ trợ: {', '.join(unknown)}")
            rows = []
            for n, raw in enumerate(reader, start=2):
                values = {k.strip(): ((v or "").strip() or None) for k, v in raw.items() if k}
                if any(values.values()):
                    rows.append((n, values))
            return rows
    except UnicodeDecodeError as exc:
        raise ImportFileError("Tệp phải được lưu ở mã hóa UTF-8") from exc
    except OSError as exc:
        raise ImportFileError(f"Không đọc được tệp: {exc.strerror}") from exc


def _missing(row: Row, kind: str) -> Optional[str]:
    absent = [c for c in REQUIRED[kind] if not row.get(c)]
    return f"thiếu giá trị: {', '.join(absent)}" if absent else None


def _bool(value: Optional[str], default: bool = True) -> bool:
    if value is None:
        return default
    v = value.strip().lower()
    if v in ("1", "true", "yes", "có", "co", "x"):
        return True
    if v in ("0", "false", "no", "không", "khong"):
        return False
    raise ValueError(f"giá trị đúng/sai không hợp lệ: {value}")


def _decimal(value: Optional[str]) -> Optional[Decimal]:
    if value is None:
        return None
    try:
        return Decimal(value.replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"số không hợp lệ: {value}") from exc


def _validation(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())


def _branches(db: Session) -> dict[str, Branch]:
    return {b.code.upper(): b for b in db.query(Branch).all()}


def _stops(db: Session) -> dict[str, Stop]:
    return {s.code.upper(): s for s in db.query(Stop).all()}


def _routes(db: Session) -> dict[str, Route]:
    return {r.code.upper(): r for r in db.query(Route).all()}


def _active_branch(branches: dict[str, Branch], code: str) -> Branch:
    branch = branches.get(code.upper())
    if branch is None or not branch.is_active:
        raise ValueError(f"chi nhánh không tồn tại hoặc đã tắt: {code}")
    return branch


# --- planners: check every row and return the writes to make -------------------

Write = tuple[str, Callable[[], None]]


def _plan_vehicles(db: Session, admin, rows, report: Report) -> list[Write]:
    plates = {v.license_plate.upper(): v for v in db.query(Vehicle).all()}
    with_profile = {p.vehicle_id for p in db.query(VehicleProfile.vehicle_id).all()}
    seen, writes = set(), []
    for n, row in rows:
        try:
            if problem := _missing(row, "vehicles"):
                raise ValueError(problem)
            data = VehicleCreate(
                **{k: row.get(k) for k in VEHICLE_FIELDS},
                fuel_consumption=_decimal(row.get("fuel_consumption")),
                current_odometer=_decimal(row.get("current_odometer")),
                registration_expiry=date.fromisoformat(row["registration_expiry"]) if row.get("registration_expiry") else None,
                insurance_expiry=date.fromisoformat(row["insurance_expiry"]) if row.get("insurance_expiry") else None,
            )
            amenities = [a for a in (row.get("amenities") or "").split("|") if a.strip()]
            has_profile = bool(row.get("headline") or row.get("description") or amenities)
            profile = VehicleProfileIn(headline=row.get("headline"), description=row.get("description"),
                                       amenities=amenities) if has_profile else None
        except (ValueError, ValidationError) as exc:
            msg = _validation(exc) if isinstance(exc, ValidationError) else str(exc)
            report.errors.append(f"dòng {n}: {msg}")
            continue
        plate = data.license_plate
        if plate in seen:
            report.errors.append(f"dòng {n}: biển số {plate} lặp lại trong tệp")
            continue
        seen.add(plate)
        vehicle = plates.get(plate)
        if vehicle is None:
            writes.append((plate, _create_vehicle(db, admin, data, profile)))
        elif profile is not None and vehicle.id not in with_profile:
            writes.append((f"{plate} (hồ sơ nháp)", _save_profile(db, admin, vehicle.id, profile)))
        else:
            report.existing.append(plate)
    return writes


def _create_vehicle(db: Session, admin, data: VehicleCreate, profile: Optional[VehicleProfileIn]):
    def run() -> None:
        audit.stage(db, admin, "vehicle.create", new_of=Vehicle, source="import",
                    after=lambda v: audit.snapshot(v, VEHICLE_FIELDS))
        vehicle = vehicle_service.create(db, data)
        if profile is not None:
            _save_profile(db, admin, vehicle.id, profile)()
    return run


def _save_profile(db: Session, admin, vehicle_id, profile: VehicleProfileIn):
    return lambda: profiles.save(db, admin, "vehicle", vehicle_id, profile.model_dump())


def _plan_stops(db: Session, admin, rows, report: Report) -> list[Write]:
    branches, existing = _branches(db), _stops(db)
    seen, writes = set(), []
    for n, row in rows:
        try:
            if problem := _missing(row, "stops"):
                raise ValueError(problem)
            branch = _active_branch(branches, row["branch_code"])
            data = StopCreate(branch_id=branch.id, code=row["code"], name=row["name"], address=row["address"],
                              lat=_decimal(row.get("lat")), lng=_decimal(row.get("lng")))
        except (ValueError, ValidationError) as exc:
            report.errors.append(f"dòng {n}: {_validation(exc) if isinstance(exc, ValidationError) else exc}")
            continue
        if data.code in seen:
            report.errors.append(f"dòng {n}: mã điểm dừng {data.code} lặp lại trong tệp")
            continue
        seen.add(data.code)
        if data.code in existing:
            report.existing.append(data.code)
        else:
            writes.append((data.code, lambda data=data: stop_service.create_stop(db, admin, data)))
    return writes


def _plan_routes(db: Session, admin, rows, report: Report) -> list[Write]:
    branches, stops, existing = _branches(db), _stops(db), _routes(db)
    grouped: dict[str, dict] = {}
    for n, row in rows:
        try:
            if problem := _missing(row, "routes"):
                raise ValueError(problem)
            code = row["route_code"].strip().upper()
            entry = grouped.setdefault(code, {"name": row["route_name"], "branch": row["branch_code"], "stops": [], "line": n})
            if entry["name"] != row["route_name"] or entry["branch"] != row["branch_code"]:
                raise ValueError(f"tuyến {code}: tên hoặc chi nhánh khác với dòng {entry['line']}")
            stop = stops.get(row["stop_code"].strip().upper())
            if stop is None:
                raise ValueError(f"điểm dừng chưa có: {row['stop_code']}")
            if stop.status != "APPROVED":
                raise ValueError(f"điểm dừng {stop.code} chưa được duyệt")
            entry["stops"].append(RouteStopIn(stop_id=stop.id, minutes_from_start=int(row["minutes_from_start"]),
                                              allow_pickup=_bool(row.get("allow_pickup")),
                                              allow_dropoff=_bool(row.get("allow_dropoff"))))
        except (ValueError, ValidationError) as exc:
            report.errors.append(f"dòng {n}: {_validation(exc) if isinstance(exc, ValidationError) else exc}")
    writes = []
    for code, entry in grouped.items():
        if code in existing:
            report.existing.append(code)
            continue
        try:
            branch = _active_branch(branches, entry["branch"])
            data = RouteCreate(branch_id=branch.id, code=code, name=entry["name"], stops=entry["stops"])
        except (ValueError, ValidationError) as exc:
            report.errors.append(f"tuyến {code}: {_validation(exc) if isinstance(exc, ValidationError) else exc}")
            continue
        writes.append((code, lambda data=data: route_service.create_route(db, admin, data)))
    return writes


def _plan_fares(db: Session, admin, rows, report: Report) -> list[Write]:
    stops, routes = _stops(db), _routes(db)
    priced = {r for (r,) in db.query(RouteFare.route_id).distinct().all()}
    grouped: dict[str, list[FareIn]] = {}
    for n, row in rows:
        try:
            if problem := _missing(row, "fares"):
                raise ValueError(problem)
            code = row["route_code"].strip().upper()
            if code not in routes:
                raise ValueError(f"tuyến chưa có: {code}")
            pair = []
            for col in ("from_stop_code", "to_stop_code"):
                stop = stops.get(row[col].strip().upper())
                if stop is None:
                    raise ValueError(f"điểm dừng chưa có: {row[col]}")
                pair.append(stop.id)
            grouped.setdefault(code, []).append(
                FareIn(from_stop_id=pair[0], to_stop_id=pair[1], amount_per_seat=_decimal(row["amount_per_seat"])))
        except (ValueError, ValidationError) as exc:
            report.errors.append(f"dòng {n}: {_validation(exc) if isinstance(exc, ValidationError) else exc}")
    writes = []
    for code, fares in grouped.items():
        route = routes[code]
        if route.id in priced:  # prices are changed in the admin screen, never by a re-import
            report.existing.append(code)
            continue
        writes.append((f"{code} ({len(fares)} giá)",
                       lambda route=route, fares=fares: route_service.replace_fares(db, admin, route.id, fares)))
    return writes


def _plan_trips(db: Session, admin, rows, report: Report) -> list[Write]:
    routes = _routes(db)
    plates = {v.license_plate.upper(): v for v in db.query(Vehicle).all()}
    drivers = {d.license_number.upper(): d for d in db.query(Driver).all()}
    existing = {(t.route_id, t.vehicle_id, t.departure_time) for t in
                db.query(RideTrip).filter(RideTrip.status != "CANCELLED").all()}
    writes = []
    for n, row in rows:
        try:
            if problem := _missing(row, "trips"):
                raise ValueError(problem)
            route = routes.get(row["route_code"].strip().upper())
            vehicle = plates.get(row["license_plate"].strip().upper())
            driver = drivers.get(row["driver_license_number"].strip().upper())
            if route is None or vehicle is None or driver is None:
                raise ValueError("tuyến, xe hoặc tài xế chưa có trong hệ thống")
            data = RideTripCreate(route_id=route.id, vehicle_id=vehicle.id, driver_id=driver.id,
                                  departure_time=datetime.fromisoformat(row["departure_time"]),
                                  seat_capacity=int(row["seat_capacity"]) if row.get("seat_capacity") else None)
        except (ValueError, ValidationError) as exc:
            report.errors.append(f"dòng {n}: {_validation(exc) if isinstance(exc, ValidationError) else exc}")
            continue
        key = (data.route_id, data.vehicle_id, data.departure_time)
        label = f"{route.code} {data.departure_time.isoformat()} {vehicle.license_plate}"
        if key in existing:
            report.existing.append(label)
            continue
        existing.add(key)
        writes.append((label, lambda data=data: trip_service.create_trip(db, admin, data)))
    return writes


PLANNERS = {"vehicles": _plan_vehicles, "stops": _plan_stops, "routes": _plan_routes,
            "fares": _plan_fares, "trips": _plan_trips}


def run_import(db: Session, admin, kind: str, rows: list[tuple[int, Row]], *, dry_run: bool = False) -> Report:
    report = Report()
    writes = PLANNERS[kind](db, admin, rows, report)
    db.rollback()  # end the read transaction; each write runs in its own
    if report.errors or dry_run:
        if not report.errors:
            report.created = [label for label, _ in writes]
        return report
    for label, write in writes:
        try:
            write()
        except HTTPException as exc:
            db.rollback()
            report.errors.append(f"{label}: bị từ chối ({exc.status_code}) {exc.detail}")
            break
        report.created.append(label)
    return report


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Nhập dữ liệu đội xe và Shared Ride từ tệp CSV.")
    parser.add_argument("--as", dest="actor", required=True, help="email tài khoản ADMIN thực hiện")
    parser.add_argument("--organization", help="mã tổ chức (kiểm tra tài khoản thuộc tổ chức này)")
    parser.add_argument("--dry-run", action="store_true", help="chỉ kiểm tra tệp, không ghi gì")
    parser.add_argument("kind", choices=tuple(COLUMNS))
    parser.add_argument("file", type=Path)
    args = parser.parse_args(argv)

    from app.core.config import settings
    from app.db.session import SessionLocal, engine  # connects using backend/.env

    try:
        rows = read_rows(args.file, args.kind)
        if not args.dry_run:
            audit.configure_audit(engine, settings.APP_ENV)
            if not audit.is_enabled():
                raise SeedError("Bảng audit_logs chưa có: hãy chạy migration trước")
        with SessionLocal() as db:
            admin = resolve_actor(db, args.actor, args.organization, ("ADMIN",))
            report = run_import(db, admin, args.kind, rows, dry_run=args.dry_run)
    except (ImportFileError, SeedError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 2
    print(f"{args.kind}: {'sẽ tạo' if args.dry_run else 'đã tạo'} {len(report.created)}, "
          f"đã có (bỏ qua) {len(report.existing)}, lỗi {len(report.errors)}")
    for label in report.created:
        print(f"  + {label}")
    for label in report.existing:
        print(f"  = {label}")
    for error in report.errors:
        print(f"  ! {error}", file=sys.stderr)
    if report.errors:
        print("Chưa ghi các dòng còn lại. Sửa tệp rồi chạy lại (các dòng đã ghi sẽ được bỏ qua).", file=sys.stderr)
        return 1
    if args.dry_run:
        print("Chạy thử: không ghi dữ liệu.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
