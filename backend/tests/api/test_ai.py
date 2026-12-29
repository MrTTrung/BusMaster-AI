"""API tests for the TASK 17 AI assistant against the real development database.

MOCK NOTICE: the LLM is replaced by an in-test fake (FakeLLM / failing LLM)
through FastAPI dependency overrides. These tests check the backend rules
(validation, availability, guard on model output, permissions, read-only
parsing, confirmation, anti-duplicate) against the REAL development database.
They do NOT prove the real Gemini API works; that needs a real AI_API_KEY call.
/ai/confirm uses no LLM at all, so its tests are not mocked.
"""

import json
import re
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.ai import assistant as ai_assistant
from app.services.ai.availability import VN_TZ
from app.services.ai.llm import AIProviderError, LLMResult, get_llm_client

client = TestClient(app)
BASE = "/api/v1/ai"
PLATE_PREFIX = "PYTAI"


def _token() -> str:
    return uuid.uuid4().hex[:8].upper()


def _phone() -> str:
    return f"09{uuid.uuid4().int % 100_000_000:08d}"


def _headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}



def _test_driver_ids(prefix: str) -> set[str]:
    """Ids of drivers created by these tests. The provider no longer receives
    driver names (TASK 23 data minimisation), so the fake finds them by id."""
    with SessionLocal() as s:
        rows = s.query(Driver.id).join(User, Driver.user_id == User.id).filter(User.full_name.like(f"{prefix}%"))
        return {str(i) for (i,) in rows}

UUID_IN_TEXT = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
_OFFERED_REFS: list = []


@pytest.fixture(autouse=True)
def _spy_candidate_refs(monkeypatch):
    """NEW-01: the provider only sees call-local codes (XE-01, TX-01). The fake
    model must still pick this test's own driver, which the data the provider
    sees (licence class and expiry) cannot tell apart from other drivers, so it
    reads the codes the backend produced for the call. Observation only: the
    production mapping and validation run unchanged."""
    real = ai_assistant._candidate_refs

    def spy(result):
        refs = real(result)
        _OFFERED_REFS.append(refs)
        return refs

    _OFFERED_REFS.clear()
    monkeypatch.setattr(ai_assistant, "_candidate_refs", spy)


class FakeLLM:
    """Plays both LLM roles. Picks the first test vehicle/driver it is offered."""

    model = "fake-llm"

    def __init__(self, extraction: dict):
        self.extraction = extraction
        self.calls: list[str] = []

    def generate_json(self, system, prompt, schema):
        if "vehicle_id" in schema["properties"]:
            self.calls.append("recommend")
            assert not UUID_IN_TEXT.search(prompt), "NEW-01: a UUID reached the recommendation prompt"
            offered = json.loads(prompt)
            vehicle = next((v["ma"] for v in offered["xe_hop_le"] if v["bien_so"].startswith(PLATE_PREFIX)), None)
            test_drivers = _test_driver_ids("Pytest AI")
            driver = next((code for code, d in _OFFERED_REFS[-1].drivers.items() if str(d.id) in test_drivers), None)
            # Never stand in a pre-existing dev-DB vehicle/driver for a test-created one.
            # A test that reaches this point without its own candidates is set up wrongly:
            # fail loudly instead of leaking StopIteration through the endpoint.
            assert vehicle is not None, "FakeLLM: no test-created (PYTAI) vehicle among the offered candidates"
            assert driver is not None, "FakeLLM: no test-created (Pytest AI) driver among the offered candidates"
            return LLMResult({"vehicle_id": vehicle, "driver_id": driver, "reasoning": "Xe vừa đủ chỗ."}, self.model)
        self.calls.append("extract")
        return LLMResult(self.extraction, self.model)


@pytest.fixture
def env():
    db = SessionLocal()
    created: dict[str, list] = {k: [] for k in ("users", "customers", "vehicles", "drivers", "bookings", "trips", "schedules")}
    departure = (datetime.now(VN_TZ) + timedelta(days=30)).replace(hour=7, minute=0, second=0, microsecond=0)

    def add(kind, obj):
        db.add(obj)
        db.commit()
        db.refresh(obj)
        created[kind].append(obj.id)
        return obj

    def user(role="STAFF", name=None):
        t = _token()
        return add("users", User(id=uuid.uuid4(), full_name=name or f"Pytest AI {role} {t}", email=f"pytest.ai.{t.lower()}@example.com",
                                 phone=_phone(), password_hash=hash_password("Pytest-Passw0rd-123", rounds=4), role=role, is_active=True))

    def vehicle(seats=29, status="AVAILABLE", **kw):
        return add("vehicles", Vehicle(id=uuid.uuid4(), license_plate=f"{PLATE_PREFIX}{_token()}", vehicle_type="Coach", seat_capacity=seats,
                                       brand="Pytest", model=None, manufacture_year=2024, fuel_consumption=Decimal("20"), status=status,
                                       registration_expiry=kw.get("registration_expiry"), insurance_expiry=None,
                                       current_odometer=Decimal("1"), is_active=True))

    def driver(status="ACTIVE", license_days=365):
        u = user("DRIVER", name=f"Pytest AI Driver {_token()}")
        return add("drivers", Driver(id=uuid.uuid4(), user_id=u.id, license_number=f"PYTAI-{_token()}", license_class="E",
                                     license_expiry=(departure + timedelta(days=license_days)).date(), status=status))

    def customer(phone=None):
        return add("customers", Customer(id=uuid.uuid4(), user_id=None, full_name=f"Pytest AI Customer {_token()}", phone=phone or _phone(),
                                         email=None, loyalty_class=None, notes=None))

    def trip(v, d, start, end, status="PLANNED"):
        b = add("bookings", Booking(id=uuid.uuid4(), customer_id=customer().id, pickup_address="A", destination="B", departure_time=start,
                                    return_time=end, passenger_count=10, requested_seat_capacity=29, status="PENDING"))
        return add("trips", Trip(id=uuid.uuid4(), booking_id=b.id, vehicle_id=v.id, driver_id=d.id, status=status))

    def schedule(v, d, start, end, status="DRAFT"):
        return add("schedules", Schedule(id=uuid.uuid4(), vehicle_id=v.id, driver_id=d.id, start_time=start, end_time=end,
                                         status=status, include_deadhead=False))

    yield {"db": db, "departure": departure, "user": user, "vehicle": vehicle, "driver": driver,
           "customer": customer, "trip": trip, "schedule": schedule}

    app.dependency_overrides.pop(get_llm_client, None)
    db.rollback()
    # Rows written by /ai/confirm are found through the test vehicles/customers.
    if created["vehicles"]:
        db.query(Trip).filter(Trip.vehicle_id.in_(created["vehicles"])).delete(synchronize_session=False)
    if created["customers"]:
        booking_ids = [b for (b,) in db.query(Booking.id).filter(Booking.customer_id.in_(created["customers"]))]
        if booking_ids:
            db.query(Trip).filter(Trip.booking_id.in_(booking_ids)).delete(synchronize_session=False)
            db.query(Booking).filter(Booking.id.in_(booking_ids)).delete(synchronize_session=False)
    for model, key in ((Schedule, "schedules"), (Trip, "trips"), (Booking, "bookings"), (Customer, "customers"),
                       (Driver, "drivers"), (Vehicle, "vehicles"), (User, "users")):
        if created[key]:
            db.query(model).filter(model.id.in_(created[key])).delete(synchronize_session=False)
    db.commit()
    db.close()


def _extraction(departure: datetime, **overrides) -> dict:
    """What the extraction model returns (Phase 2 format, Asia/Ho_Chi_Minh)."""
    ret = departure + timedelta(hours=10)
    data = {
        "is_booking_request": True,
        "clarification": None,
        "clarification_questions": [],
        "origin": "Thái Nguyên",
        "destination": "Hà Nội",
        "departure_date": departure.date().isoformat(),
        "departure_time": departure.strftime("%H:%M"),
        "return_date": ret.date().isoformat(),
        "return_time": ret.strftime("%H:%M"),
        "passenger_count": 25,
        "vehicle_capacity": None,
        "vehicle_class": None,
        "customer_name": None,
        "customer_phone": None,
        "notes": None,
    }
    data.update(overrides)
    return data


def _ids(items):
    return {str(i["id"]) for i in items}


def test_parse_booking_applies_real_availability_and_writes_nothing(env):
    dep = env["departure"]
    staff = env["user"]("STAFF")
    free = env["vehicle"](seats=29)
    busy_trip = env["vehicle"](seats=45)
    busy_schedule = env["vehicle"](seats=35)
    small = env["vehicle"](seats=16)
    maintenance = env["vehicle"](seats=45, status="MAINTENANCE")
    cancelled_only = env["vehicle"](seats=45)
    ok_driver = env["driver"]()
    busy_driver = env["driver"]()
    expired_driver = env["driver"](license_days=-1)
    off_driver = env["driver"](status="OFF_DUTY")
    other_driver = env["driver"]()
    env["trip"](busy_trip, busy_driver, dep + timedelta(hours=2), dep + timedelta(hours=4))
    env["schedule"](busy_schedule, other_driver, dep - timedelta(hours=1), dep + timedelta(hours=1))
    env["trip"](cancelled_only, other_driver, dep, dep + timedelta(hours=3), status="CANCELLED")
    known = env["customer"](phone="0987654321")

    fake = FakeLLM(_extraction(dep, customer_phone="0987 654 321"))
    app.dependency_overrides[get_llm_client] = lambda: fake
    db = env["db"]
    before = (db.query(func.count(Booking.id)).scalar(), db.query(func.count(Trip.id)).scalar(), db.query(func.count(Schedule.id)).scalar())

    response = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến Thái Nguyên đi Hà Nội, 25 khách"}, headers=_headers(staff))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["requires_confirmation"] is True
    assert body["extracted"]["passenger_count"] == 25
    assert body["extracted"]["origin"] == body["extracted"]["pickup_address"] == "Thái Nguyên"
    assert body["extracted"]["departure_clock"] == "07:00"
    assert datetime.fromisoformat(body["extracted"]["departure_time"]) == dep
    assert body["extracted"]["customer_phone"] == "0987654321"
    avail = body["availability"]
    vehicle_ok = _ids(avail["vehicle_candidates"])
    excluded_v = {e["id"]: e["reasons"] for e in avail["excluded_vehicles"]}
    assert str(free.id) in vehicle_ok
    assert str(cancelled_only.id) in vehicle_ok  # CANCELLED trips do not occupy
    assert any("trùng giờ" in r for r in excluded_v[str(busy_trip.id)])
    assert any("trùng giờ" in r for r in excluded_v[str(busy_schedule.id)])
    assert any("16 chỗ" in r for r in excluded_v[str(small.id)])
    assert any("MAINTENANCE" in r for r in excluded_v[str(maintenance.id)])
    driver_ok = _ids(avail["driver_candidates"])
    excluded_d = {e["id"]: e["reasons"] for e in avail["excluded_drivers"]}
    assert str(ok_driver.id) in driver_ok
    assert str(busy_driver.id) in excluded_d
    assert any("Bằng lái hết hạn" in r for r in excluded_d[str(expired_driver.id)])
    assert any("OFF_DUTY" in r for r in excluded_d[str(off_driver.id)])
    rec = body["recommendation"]
    assert rec["source"] == "ai"
    assert rec["vehicle_id"] in vehicle_ok and rec["driver_id"] in driver_ok
    assert [m["id"] for m in body["customer_matches"]] == [str(known.id)]
    assert fake.calls == ["extract", "recommend"]

    db.expire_all()
    after = (db.query(func.count(Booking.id)).scalar(), db.query(func.count(Trip.id)).scalar(), db.query(func.count(Schedule.id)).scalar())
    assert after == before  # the AI endpoint never writes


def test_parse_booking_reports_missing_fields_without_availability(env):
    staff = env["user"]("ADMIN")
    fake = FakeLLM(_extraction(env["departure"], departure_date=None, departure_time=None, passenger_count=None,
                               clarification_questions=["Đi một chiều hay khứ hồi?"]))
    app.dependency_overrides[get_llm_client] = lambda: fake
    body = client.post(f"{BASE}/parse-booking", json={"text": "Có khách muốn đi Hà Nội"}, headers=_headers(staff)).json()
    assert body["availability"] is None and body["recommendation"] is None
    for label in ("Ngày khởi hành", "Giờ khởi hành", "Số khách"):
        assert label in body["missing_fields"]
    assert "Khởi hành ngày nào?" in body["clarification_questions"]
    assert "Đi một chiều hay khứ hồi?" in body["clarification_questions"]
    assert fake.calls == ["extract"]


def test_availability_endpoint_rechecks_without_llm(env):
    dep = env["departure"]
    staff = env["user"]("STAFF")
    v = env["vehicle"](seats=45)
    d = env["driver"]()
    env["trip"](v, d, dep, dep + timedelta(hours=5))
    # No get_llm_client override: the endpoint must not need the AI provider.
    payload = {"departure_time": (dep + timedelta(hours=6)).isoformat(), "required_seats": 40}
    body = client.post(f"{BASE}/availability", json=payload, headers=_headers(staff)).json()
    assert str(v.id) in _ids(body["vehicle_candidates"])
    payload["departure_time"] = (dep + timedelta(hours=1)).isoformat()
    body = client.post(f"{BASE}/availability", json=payload, headers=_headers(staff)).json()
    assert str(v.id) in {e["id"] for e in body["excluded_vehicles"]}


def test_ai_endpoints_require_admin_or_staff(env):
    driver_user = env["user"]("DRIVER")
    app.dependency_overrides[get_llm_client] = lambda: FakeLLM(_extraction(env["departure"]))
    assert client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến đi Hà Nội"}).status_code == 401
    assert client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến đi Hà Nội"}, headers=_headers(driver_user)).status_code == 403
    assert client.post(f"{BASE}/availability", json={"departure_time": env["departure"].isoformat(), "required_seats": 5},
                       headers=_headers(driver_user)).status_code == 403


def test_parse_booking_without_api_key_returns_503(env, monkeypatch):
    staff = env["user"]("STAFF")
    monkeypatch.setattr(settings, "AI_API_KEY", None)
    response = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến đi Hà Nội"}, headers=_headers(staff))
    assert response.status_code == 503
    assert "AI_API_KEY" in response.json()["detail"]


def test_parse_booking_validates_input(env):
    staff = env["user"]("STAFF")
    app.dependency_overrides[get_llm_client] = lambda: FakeLLM(_extraction(env["departure"]))
    assert client.post(f"{BASE}/parse-booking", json={"text": "  "}, headers=_headers(staff)).status_code == 422
    assert client.post(f"{BASE}/parse-booking", json={"text": "x" * 2001}, headers=_headers(staff)).status_code == 422


# ---- Phase 2: draft edge cases (MOCK LLM, real DB) --------------------------

def _counts(db):
    db.expire_all()
    return (db.query(func.count(Booking.id)).scalar(), db.query(func.count(Trip.id)).scalar(),
            db.query(func.count(Schedule.id)).scalar())


def _ours(items, ids):
    return [i for i in items if i["id"] in {str(x) for x in ids}]


def test_mock_parse_insufficient_seats_and_no_vehicle(env):
    dep = env["departure"]
    staff = env["user"]("STAFF")
    small = env["vehicle"](seats=16)
    maintenance = env["vehicle"](seats=45, status="MAINTENANCE")
    env["driver"]()

    # Decide skip BEFORE the LLM is involved. /ai/availability is read-only and calls no LLM;
    # it uses the same window (departure .. +10h, see _extraction) and the same required
    # seats (max(25 passengers, 16 requested) = 25) that parse-booking will use.
    precheck = client.post(f"{BASE}/availability", headers=_headers(staff), json={
        "departure_time": dep.isoformat(), "return_time": (dep + timedelta(hours=10)).isoformat(), "required_seats": 25,
    })
    assert precheck.status_code == 200, precheck.text
    eligible = precheck.json()["vehicle_candidates"]
    if eligible:
        pytest.skip(f"Dev DB has {len(eligible)} pre-existing eligible vehicle(s) for this window; "
                    "'no vehicle' path not reachable without touching real data")

    fake = FakeLLM(_extraction(dep, passenger_count=25, vehicle_capacity=16))
    app.dependency_overrides[get_llm_client] = lambda: fake
    response = client.post(f"{BASE}/parse-booking", json={"text": "Xe 16 chỗ cho 25 khách đi Hà Nội"}, headers=_headers(staff))
    assert response.status_code == 200, response.text
    body = response.json()

    assert "Xe 16 chỗ không đủ cho 25 khách." in body["warnings"]
    excluded = {e["id"]: e["reasons"] for e in body["availability"]["excluded_vehicles"]}
    assert any("Chỉ có 16 chỗ, cần 25" in r for r in excluded[str(small.id)])
    assert any("MAINTENANCE" in r for r in excluded[str(maintenance.id)])
    assert body["availability"]["vehicle_candidates"] == []
    assert fake.calls == ["extract"]  # no candidate, so the recommendation model is never asked
    assert body["recommendation"] is None
    assert any(w.startswith("Không có xe phù hợp") for w in body["warnings"])


def test_mock_parse_no_driver(env):
    # Ten years ahead: every pre-existing driver licence in the dev DB has expired by then.
    dep = env["departure"] + timedelta(days=3650)
    staff = env["user"]("STAFF")
    v = env["vehicle"](seats=45)
    busy = env["driver"](license_days=3650 + 365)
    off = env["driver"](status="OFF_DUTY", license_days=3650 + 365)
    env["trip"](v, busy, dep - timedelta(hours=1), dep + timedelta(hours=1))
    env["vehicle"](seats=29)
    app.dependency_overrides[get_llm_client] = lambda: FakeLLM(_extraction(dep))
    body = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến đi Hà Nội"}, headers=_headers(staff)).json()

    excluded = {e["id"]: e["reasons"] for e in body["availability"]["excluded_drivers"]}
    assert any("trùng giờ" in r for r in excluded[str(busy.id)])
    assert any("OFF_DUTY" in r for r in excluded[str(off.id)])
    if body["availability"]["driver_candidates"]:
        pytest.skip("Dev DB has another eligible driver; 'no driver' path not reachable without touching real data")
    assert body["recommendation"] is None
    assert any(w.startswith("Không có tài xế phù hợp") for w in body["warnings"])


@pytest.mark.parametrize("date_value,time_value", [("2026-02-30", "07:00"), (None, "25:00"), ("mai", "7h")])
def test_mock_parse_invalid_date_or_time_skips_availability(env, date_value, time_value):
    staff = env["user"]("STAFF")
    raw = _extraction(env["departure"], departure_time=time_value)
    if date_value:
        raw["departure_date"] = date_value
    app.dependency_overrides[get_llm_client] = lambda: FakeLLM(raw)
    body = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến đi Hà Nội"}, headers=_headers(staff)).json()
    assert body["extracted"]["departure_time"] is None
    assert body["availability"] is None and body["recommendation"] is None
    assert any("không hợp lệ" in w for w in body["warnings"])


class FailingLLM:
    """MOCK provider failure, raised the way GeminiClient raises it."""

    model = "fake-failing"

    def __init__(self, code: int, detail: str):
        self.error = AIProviderError(detail, status_code=code)

    def generate_json(self, system, prompt, schema):
        raise self.error


@pytest.mark.parametrize("code,detail", [
    (504, "Gemini không phản hồi kịp (timeout)."),
    (502, "AI_API_KEY không hợp lệ hoặc không có quyền dùng model."),
    (429, "Đã vượt giới hạn request của Gemini."),
    (503, "Gemini tạm thời không khả dụng."),
])
def test_mock_parse_gemini_errors_pass_through_and_write_nothing(env, code, detail):
    staff = env["user"]("STAFF")
    before = _counts(env["db"])
    app.dependency_overrides[get_llm_client] = lambda: FailingLLM(code, detail)
    response = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến đi Hà Nội"}, headers=_headers(staff))
    assert response.status_code == code
    assert response.json()["detail"] == detail
    assert _counts(env["db"]) == before


# ---- Phase 2: human confirmation (no LLM involved, real DB) -----------------

def _confirm_payload(dep, customer, vehicle, driver, **overrides):
    data = {
        "customer_id": str(customer.id), "pickup_address": "Thái Nguyên", "destination": "Hà Nội",
        "departure_time": dep.isoformat(), "return_time": (dep + timedelta(hours=10)).isoformat(),
        "passenger_count": 25, "requested_seat_capacity": 25, "notes": "Pytest AI confirm",
        "vehicle_id": str(vehicle.id), "driver_id": str(driver.id), "trip_status": "PLANNED",
    }
    data.update(overrides)
    return data


def test_confirm_creates_booking_and_trip_and_blocks_duplicates(env):
    dep = env["departure"]
    staff = env["user"]("STAFF")
    v, d, c = env["vehicle"](seats=29), env["driver"](), env["customer"]()
    payload = _confirm_payload(dep, c, v, d)
    before = _counts(env["db"])

    response = client.post(f"{BASE}/confirm", json=payload, headers=_headers(staff))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["booking_status"] == "PENDING" and body["trip_status"] == "PLANNED"

    db = env["db"]
    db.expire_all()
    booking = db.get(Booking, uuid.UUID(body["booking_id"]))
    trip = db.get(Trip, uuid.UUID(body["trip_id"]))
    assert booking is not None and trip is not None
    assert booking.customer_id == c.id and booking.status == "PENDING"
    assert booking.departure_time == dep and booking.return_time == dep + timedelta(hours=10)
    assert booking.passenger_count == 25 and booking.pickup_address == "Thái Nguyên"
    assert trip.booking_id == booking.id and trip.vehicle_id == v.id and trip.driver_id == d.id and trip.status == "PLANNED"
    assert _counts(db) == (before[0] + 1, before[1] + 1, before[2])  # no Schedule is created

    # Same request again (double click / resend): refused, nothing more written.
    again = client.post(f"{BASE}/confirm", json=payload, headers=_headers(staff))
    assert again.status_code == 409
    assert "Đơn trùng" in again.json()["detail"]
    # Same customer/route/time with different casing and other resources: still a duplicate.
    v2, d2 = env["vehicle"](seats=29), env["driver"]()
    variant = _confirm_payload(dep, c, v2, d2, pickup_address="  thái nguyên ", destination="HÀ NỘI")
    assert client.post(f"{BASE}/confirm", json=variant, headers=_headers(staff)).status_code == 409
    assert _counts(db) == (before[0] + 1, before[1] + 1, before[2])

    # The vehicle and driver are now busy for another customer at an overlapping time.
    other = _confirm_payload(dep + timedelta(hours=2), env["customer"](), v, d2)
    response = client.post(f"{BASE}/confirm", json=other, headers=_headers(staff))
    assert response.status_code == 409 and "trùng giờ" in response.json()["detail"]
    assert _counts(db) == (before[0] + 1, before[1] + 1, before[2])


def test_confirm_rechecks_and_writes_nothing_when_not_allowed(env):
    dep = env["departure"]
    staff = env["user"]("ADMIN")
    v, d, c = env["vehicle"](seats=29), env["driver"](), env["customer"]()
    small = env["vehicle"](seats=16)
    maintenance = env["vehicle"](seats=45, status="MAINTENANCE")
    off = env["driver"](status="OFF_DUTY")
    expired = env["driver"](license_days=-1)
    db = env["db"]
    before = _counts(db)

    cases = [
        (_confirm_payload(dep, c, small, d), 409, "16 chỗ"),
        (_confirm_payload(dep, c, maintenance, d), 409, "MAINTENANCE"),
        (_confirm_payload(dep, c, v, off), 409, "OFF_DUTY"),
        (_confirm_payload(dep, c, v, expired), 409, "Bằng lái hết hạn"),
        (_confirm_payload(dep, c, v, d, customer_id=str(uuid.uuid4())), 404, "Customer"),
        (_confirm_payload(dep, c, v, d, vehicle_id=str(uuid.uuid4())), 404, "Vehicle"),
        (_confirm_payload(dep, c, v, d, driver_id=str(uuid.uuid4())), 404, "Driver"),
    ]
    for payload, code, text in cases:
        response = client.post(f"{BASE}/confirm", json=payload, headers=_headers(staff))
        assert response.status_code == code, (text, response.text)
        assert text in str(response.json()["detail"])

    invalid = [
        _confirm_payload(dep, c, v, d, return_time=(dep - timedelta(hours=1)).isoformat()),
        _confirm_payload(dep, c, v, d, passenger_count=0),
        _confirm_payload(dep, c, v, d, trip_status=""),
        _confirm_payload(dep, c, v, d, price="1000"),  # unknown fields are refused
    ]
    for payload in invalid:
        assert client.post(f"{BASE}/confirm", json=payload, headers=_headers(staff)).status_code == 422
    assert _counts(db) == before


def test_confirm_requires_admin_or_staff(env):
    dep = env["departure"]
    v, d, c = env["vehicle"](seats=29), env["driver"](), env["customer"]()
    payload = _confirm_payload(dep, c, v, d)
    before = _counts(env["db"])
    assert client.post(f"{BASE}/confirm", json=payload).status_code == 401
    assert client.post(f"{BASE}/confirm", json=payload, headers=_headers(env["user"]("DRIVER"))).status_code == 403
    assert client.post(f"{BASE}/confirm", json=payload, headers=_headers(env["user"]("CUSTOMER"))).status_code in (403, 422)
    assert _counts(env["db"]) == before


def test_ai_auth_is_checked_before_provider_configuration(env, monkeypatch):
    """TASK 18 BUG-03: without AI_API_KEY the provider is unusable, but callers
    must still be authenticated and authorised first. get_llm_client is NOT
    overridden here, so the real provider dependency runs (no network call:
    the missing key stops it before any request)."""
    monkeypatch.setattr(settings, "AI_API_KEY", None)
    app.dependency_overrides.pop(get_llm_client, None)
    url = f"{BASE}/parse-booking"
    body = {"text": "Tạo chuyến đi Hà Nội"}

    no_token = client.post(url, json=body)
    assert no_token.status_code == 401, no_token.text
    assert "AI_API_KEY" not in no_token.text

    bad_token = client.post(url, json=body, headers={"Authorization": "Bearer not-a-jwt"})
    assert bad_token.status_code == 401, bad_token.text
    assert "AI_API_KEY" not in bad_token.text

    invalid_body_no_token = client.post(url, json={})
    assert invalid_body_no_token.status_code == 401, invalid_body_no_token.text

    for role in ("DRIVER", "CUSTOMER"):
        forbidden = client.post(url, json=body, headers=_headers(env["user"](role)))
        assert forbidden.status_code == 403, (role, forbidden.text)
        assert "AI_API_KEY" not in forbidden.text

    for role in ("STAFF", "ADMIN"):
        unconfigured = client.post(url, json=body, headers=_headers(env["user"](role)))
        assert unconfigured.status_code == 503, (role, unconfigured.text)
        assert "AI_API_KEY" in unconfigured.json()["detail"]


def test_confirm_needs_a_return_time(env):
    """P1: an AI draft becomes a trip under the same rule as a manual one."""
    dep, staff = env["departure"], env["user"]("STAFF")
    v, d, c = env["vehicle"](seats=29), env["driver"](), env["customer"]()
    before = _counts(env["db"])
    for value, code in ((None, "TRIP_END_REQUIRED"), (dep.isoformat(), None)):
        r = client.post(f"{BASE}/confirm", json=_confirm_payload(dep, c, v, d, return_time=value), headers=_headers(staff))
        assert r.status_code == 422 and (code is None or r.json()["code"] == code), r.text
    assert _counts(env["db"]) == before  # neither the booking nor the trip


def test_confirm_allows_touching_and_names_an_old_trip_without_end(env):
    dep, staff = env["departure"], env["user"]("STAFF")
    h = timedelta(hours=1)
    v, d = env["vehicle"](seats=29), env["driver"]()
    env["trip"](v, d, dep - 5 * h, dep)
    payload = _confirm_payload(dep, env["customer"](), v, d)
    assert client.post(f"{BASE}/confirm", json=payload, headers=_headers(staff)).status_code == 201

    v2, d2 = env["vehicle"](seats=29), env["driver"]()
    old = env["trip"](v2, d2, dep - 48 * h, None)
    r = client.post(f"{BASE}/confirm", json=_confirm_payload(dep, env["customer"](), v2, d2), headers=_headers(staff))
    assert r.status_code == 409 and "bổ sung giờ về" in r.json()["detail"] and str(old.booking_id)[:8] in r.json()["detail"]


def test_writes_advice_and_reports_agree(env):
    """One set of trips, four readers: guard, AI candidates, operations snapshot, analytics."""
    from app.services.ai.availability import check_availability
    from app.services.ai.operations import find_trip_conflicts
    from app.services.booking_analytics import _trip_conflicts
    from app.services.trip_guard import find_conflicts

    db, dep, h = env["db"], env["departure"], timedelta(hours=1)
    for start, end, status, busy in (
        (-4, 0, "PLANNED", False), (4, 8, "PLANNED", False), (-4, 1, "PLANNED", True), (3, 8, "STARTED", True),
        (1, 2, "CANCELLED", False), (-90, None, "PLANNED", True), (2, None, "INCIDENT", True), (4, None, "PLANNED", False),
        (1, None, "COMPLETED", False),
    ):
        v, d = env["vehicle"](seats=29), env["driver"]()
        env["trip"](v, d, dep + start * h, dep + end * h if end is not None else None, status)
        case = (start, end, status)
        assert bool(find_conflicts(db, vehicle_id=v.id, driver_id=None, start=dep, end=dep + 4 * h)) is busy, case
        advice = check_availability(db, dep, dep + 4 * h, 10)
        assert (v.id not in {x.id for x in advice.vehicles}) is busy, case
        assert (d.id not in {x.id for x in advice.drivers}) is busy, case
        # written behind the guard's back, so that the reports have something to find
        mine = env["trip"](v, d, dep, dep + 4 * h)
        ops = [c for c in find_trip_conflicts(db, dep, dep + 4 * h, 500) if mine.id in (c.trip_id, c.other_trip_id)]
        assert bool(ops) is busy, case
        lo, hi = dep - 100 * h, dep + 100 * h
        assert any(mine.id in (p.trip_id, p.other_trip_id) for p in _trip_conflicts(db, lo, hi)) is busy, case
        for row in db.query(Trip).filter(Trip.vehicle_id == v.id):  # keep the LIMITed report short
            row.status = "CANCELLED"
        db.commit()


# ---- Phase 2.7: a request without a return time ---------------------------------------

@pytest.mark.parametrize("given,clock", [({"return_date": None, "return_time": None}, None), ({"return_date": None, "return_time": "18:00"}, "18:00")])
def test_parse_without_a_full_return_time_asks_for_it_and_invents_nothing(env, given, clock):
    class Recording(FakeLLM):
        def generate_json(self, system, prompt, schema):
            if "vehicle_id" in schema["properties"]:
                self.offered = json.loads(prompt)
            return super().generate_json(system, prompt, schema)

    dep, staff = env["departure"], env["user"]("STAFF")
    env["vehicle"](seats=29), env["driver"]()
    fake = Recording(_extraction(dep, **given))
    app.dependency_overrides[get_llm_client] = lambda: fake
    before = _counts(env["db"])
    body = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến Thái Nguyên đi Hà Nội, 25 khách"}, headers=_headers(staff)).json()
    assert body["extracted"]["return_time"] is None and body["extracted"]["return_clock"] == clock
    assert "Giờ về (giờ kết thúc dự kiến)" in body["missing_fields"] and body["missing_fields"][-1].startswith("Khách hàng")
    assert any(q.startswith("Chuyến về ngày nào") for q in body["clarification_questions"])
    assert body["availability"]["window_end"] is None
    assert any("Chưa có giờ về" in n for n in body["availability"]["notes"])
    assert fake.offered["yeu_cau"]["gio_ve"] == "chưa xác định"
    assert _counts(env["db"]) == before


def test_parse_with_a_return_time_is_unchanged(env):
    dep, staff = env["departure"], env["user"]("STAFF")
    env["vehicle"](seats=29), env["driver"]()
    ret = dep + timedelta(hours=9)
    app.dependency_overrides[get_llm_client] = lambda: FakeLLM(
        _extraction(dep, return_date=ret.date().isoformat(), return_time=ret.strftime("%H:%M")))
    body = client.post(f"{BASE}/parse-booking", json={"text": "Tạo chuyến Thái Nguyên đi Hà Nội, 25 khách"}, headers=_headers(staff)).json()
    assert datetime.fromisoformat(body["availability"]["window_end"]) == ret
    assert not any("Giờ về" in f for f in body["missing_fields"])


def test_confirm_does_not_accept_a_stand_in_end(env):
    """The departure (or an earlier time) sent as the end does not get past the P1 rule."""
    dep, staff = env["departure"], env["user"]("STAFF")
    v, d, c = env["vehicle"](seats=29), env["driver"](), env["customer"]()
    before = _counts(env["db"])
    for value in (None, "", dep.isoformat(), (dep - timedelta(minutes=1)).isoformat(), "Chưa xác định giờ kết thúc"):
        r = client.post(f"{BASE}/confirm", json=_confirm_payload(dep, c, v, d, return_time=value), headers=_headers(staff))
        assert r.status_code == 422, (value, r.text)
    assert _counts(env["db"]) == before
