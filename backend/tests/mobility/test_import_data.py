"""SM-K CSV import: services enforce the rules, nothing is approved or opened, idempotent. Runtime role.

Runs in organization B of the fixture, whose rows are all removed at cleanup.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cli import import_data
from app.cli.seed_journal import resolve_actor
from app.db.session import SessionLocal
from tests.mobility.conftest import tok

ICT = timezone(timedelta(hours=7))


def _session():
    """A session with no organization, as the CLI gets it (test SessionLocal is pre-bound to org A)."""
    return Session(bind=SessionLocal.kw["bind"], autoflush=False)


def _csv(tmp_path, kind, header, *rows):
    path = tmp_path / f"{kind}-{tok()}.csv"
    path.write_text("\ufeff" + "\n".join([header, *rows]) + "\n", encoding="utf-8")  # Excel-style BOM
    return path


def _import(admin, kind, path, **kw):
    with _session() as db:
        actor = resolve_actor(db, admin.email, None, ("ADMIN",))
        return import_data.run_import(db, actor, kind, import_data.read_rows(path, kind), **kw)


def _one(world, sql, **params):
    with world.owner.begin() as o:
        return o.execute(text(sql), {"o": world.org_b, **params}).all()


def test_full_import_creates_unapproved_unopened_data_once(world, tmp_path):
    admin = world.user("ADMIN", org="b")
    world.branch("Import", org="b")
    branch = _one(world, "SELECT code FROM branches WHERE organization_id = :o")[0].code
    _, driver_id = world.driver(org="b")
    licence = _one(world, "SELECT license_number FROM drivers WHERE id = :d", d=driver_id)[0].license_number
    p1, p2 = f"PYM{tok().upper()}", f"PYM{tok().upper()}"

    vehicles = _csv(tmp_path, "vehicles", "license_plate,vehicle_type,seat_capacity,headline,amenities",
                    f"{p1.lower()},Limousine,16,Xe 16 chỗ,Wifi|Cổng sạc", f"{p2},Xe khách,45,,")
    report = _import(admin, "vehicles", vehicles, dry_run=True)
    assert len(report.created) == 2 and _one(world, "SELECT id FROM vehicles WHERE organization_id = :o") == []
    assert len(_import(admin, "vehicles", vehicles).created) == 2
    profile = _one(world, "SELECT p.status, p.amenities FROM vehicle_profiles p JOIN vehicles v ON v.id = p.vehicle_id "
                          "WHERE v.license_plate = :p", p=p1)
    assert [(r.status, r.amenities) for r in profile] == [("DRAFT", ["Wifi", "Cổng sạc"])]  # never auto-approved
    assert len(_one(world, "SELECT id FROM audit_logs WHERE organization_id = :o AND action = 'vehicle.create' "
                           "AND changes->>'source' = 'import'")) == 2
    again = _import(admin, "vehicles", vehicles)
    assert again.created == [] and sorted(again.existing) == sorted([p1, p2])

    s = [f"PYM{tok().upper()}" for _ in range(3)]
    stops = _csv(tmp_path, "stops", "branch_code,code,name,address,lat,lng",
                 *[f"{branch},{c},Điểm {c},Địa chỉ {c},10.77,106.70" for c in s])
    assert len(_import(admin, "stops", stops).created) == 3
    assert sorted(_import(admin, "stops", stops).existing) == sorted(s)  # rerun: skipped, not refused
    assert {r.status for r in _one(world, "SELECT status FROM stops WHERE organization_id = :o")} == {"PENDING_APPROVAL"}
    route = f"PYM{tok().upper()}"
    routes = _csv(tmp_path, "routes", "route_code,route_name,branch_code,stop_code,minutes_from_start,allow_pickup,allow_dropoff",
                  f"{route},Tuyến thử,{branch},{s[0]},0,có,không", f"{route},Tuyến thử,{branch},{s[1]},45,1,1",
                  f"{route},Tuyến thử,{branch},{s[2]},90,0,1")
    refused = _import(admin, "routes", routes)
    assert refused.errors and "chưa được duyệt" in refused.errors[0] and refused.created == []
    with world.owner.begin() as o:  # stands for the ADMIN approval in the admin screen
        o.execute(text("UPDATE stops SET status = 'APPROVED' WHERE organization_id = :o"), {"o": world.org_b})
    assert _import(admin, "routes", routes).created == [route]
    assert _import(admin, "routes", routes).existing == [route]

    fares = _csv(tmp_path, "fares", "route_code,from_stop_code,to_stop_code,amount_per_seat",
                 f"{route},{s[0]},{s[1]},\"120,000\"", f"{route},{s[0]},{s[2]},200000", f"{route},{s[1]},{s[2]},100000")
    assert len(_import(admin, "fares", fares).created) == 1
    cheaper = _csv(tmp_path, "fares", "route_code,from_stop_code,to_stop_code,amount_per_seat", f"{route},{s[0]},{s[1]},1")
    assert _import(admin, "fares", cheaper).existing == [route]  # a re-import never changes prices
    assert sorted(float(r.amount_per_seat) for r in _one(world, "SELECT amount_per_seat FROM route_fares "
                                                                "WHERE organization_id = :o")) == [100000, 120000, 200000]

    departure = (datetime.now(ICT) + timedelta(days=3)).replace(microsecond=0).isoformat()
    trips = _csv(tmp_path, "trips", "route_code,license_plate,driver_license_number,departure_time,seat_capacity",
                 f"{route},{p1},{licence},{departure},12")
    assert len(_import(admin, "trips", trips).created) == 1
    assert [(r.status, r.seat_capacity) for r in _one(world, "SELECT status, seat_capacity FROM ride_trips "
                                                             "WHERE organization_id = :o")] == [("SCHEDULED", 12)]
    assert len(_import(admin, "trips", trips).existing) == 1


def test_one_invalid_row_writes_nothing(world, tmp_path):
    admin = world.user("ADMIN", org="b")
    good, dup = f"PYM{tok().upper()}", f"PYM{tok().upper()}"
    path = _csv(tmp_path, "vehicles", "license_plate,vehicle_type,seat_capacity",
                f"{good},Xe khách,29", f"PYM{tok().upper()},Xe khách,0", f"{dup},Xe khách,16", f"{dup},Xe khách,16")
    report = _import(admin, "vehicles", path)
    assert len(report.errors) == 2 and report.created == []
    assert _one(world, "SELECT id FROM vehicles WHERE organization_id = :o") == []


def test_service_refusal_stops_the_import(world, tmp_path):
    admin = world.user("ADMIN", org="b")
    world.branch("Import", org="b")
    branch = _one(world, "SELECT code FROM branches WHERE organization_id = :o")[0].code
    path = _csv(tmp_path, "stops", "branch_code,code,name,address,lat", f"{branch},PYM{tok().upper()},A,B,10.7")
    report = _import(admin, "stops", path)  # lat without lng: refused by the stop service
    assert report.errors and "409" in report.errors[0] and report.created == []


def test_file_checks(world, tmp_path):
    with pytest.raises(import_data.ImportFileError):
        import_data.read_rows(_csv(tmp_path, "stops", "code,name"), "stops")  # missing columns
    with pytest.raises(import_data.ImportFileError):
        import_data.read_rows(_csv(tmp_path, "stops", "branch_code,code,name,address,photo_url"), "stops")
    bad = tmp_path / "latin1.csv"
    bad.write_bytes("branch_code,code,name,address\nB,C,\xd0i\xea\xbam,X\n".encode("latin-1"))
    with pytest.raises(import_data.ImportFileError):
        import_data.read_rows(bad, "stops")


def test_import_refuses_unknown_references(world, tmp_path):
    admin = world.user("ADMIN", org="b")
    path = _csv(tmp_path, "trips", "route_code,license_plate,driver_license_number,departure_time",
                "KHONG-CO,PYMX,PYMY,2030-01-01T08:00:00")
    report = _import(admin, "trips", path)
    assert len(report.errors) == 1 and report.created == []


def test_cli_dry_run(world, tmp_path, capsys):
    admin = world.user("ADMIN")
    plate = f"PYM{tok().upper()}"
    path = _csv(tmp_path, "vehicles", "license_plate,vehicle_type,seat_capacity", f"{plate},Xe khách,29")
    assert import_data.main(["--as", admin.email, "--dry-run", "vehicles", str(path)]) == 0
    assert "sẽ tạo 1" in capsys.readouterr().out
    assert _one(world, "SELECT id FROM vehicles WHERE license_plate = :p", p=plate) == []
    bad = _csv(tmp_path, "vehicles", "license_plate,vehicle_type,seat_capacity", "PYMZ,Xe,0")
    assert import_data.main(["--as", admin.email, "vehicles", str(bad)]) == 1


def test_templates_match_the_importer():
    from pathlib import Path
    folder = Path(__file__).resolve().parents[3] / "docs" / "enterprise" / "import-templates"
    for kind, columns in import_data.COLUMNS.items():
        lines = (folder / f"{kind}.csv").read_text(encoding="utf-8").splitlines()
        assert lines == [",".join(columns)]  # header only: no sample data that could pass for real
