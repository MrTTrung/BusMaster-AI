"""Cross-module integration tests for the AI Smart Bus backend.

These tests deliberately run against the real PostgreSQL database configured
for the application (``ai_smart_bus``). They exercise the HTTP surface end to
end and verify that the SQLAlchemy models, migrations, constraints, auth
dependencies and services work together.

The suite only creates and removes data that it owns. Every entity created
through the API or directly in the database is tracked by the ``world``
fixture and deleted in foreign-key-safe order, even when a test fails. A final
test compares row counts with the counts captured before the module ran.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import or_, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.incident import Incident
from app.models.maintenance import Maintenance
from app.models.payment import Payment
from app.models.price_rule import PriceRule
from app.models.refund import Refund
from app.models.schedule import Schedule
from app.models.trip import Trip
from app.models.trip_stop import TripStop
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
API = "/api/v1"
PASSWORD = "Integration-Passw0rd-1"

# Fixed table list for the before/after row-count guard.
COUNTED_TABLES = (
    "alembic_version",
    "users",
    "customers",
    "drivers",
    "vehicles",
    "bookings",
    "trips",
    "trip_stops",
    "schedules",
    "price_rules",
    "payments",
    "refunds",
    "incidents",
    "maintenance",
)

BASELINE_COUNTS: dict[str, int] = {}


def _counts(db) -> dict[str, int]:
    # Counted as the owner role: every organization's rows, and alembic_version,
    # which the runtime role cannot read (RLS grants).
    return {
        table: int(
            db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
        )
        for table in COUNTED_TABLES
    }


def _token() -> str:
    return uuid.uuid4().hex[:10].upper()


def _phone() -> str:
    return f"09{uuid.uuid4().int % 100_000_000:08d}"


def _dec(value) -> Decimal:
    return Decimal(str(value))


def _iso(value: datetime) -> str:
    return value.isoformat()


class World:
    """Per-test object factory and cleanup tracker."""

    def __init__(self, db: Session):
        self.db = db
        self.registry: dict[str, list[str]] = {
            "users": [],
            "customers": [],
            "drivers": [],
            "vehicles": [],
            "bookings": [],
            "trips": [],
            "schedules": [],
            "price_rules": [],
            "payments": [],
            "refunds": [],
            "incidents": [],
            "maintenance": [],
        }
        self._users: dict[tuple, dict] = {}
        self._customers: dict[str, dict] = {}
        self._drivers: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # Tracking
    # ------------------------------------------------------------------
    def track(self, kind: str, entity_id) -> None:
        self.registry[kind].append(str(entity_id))

    # ------------------------------------------------------------------
    # Users and tokens
    # ------------------------------------------------------------------
    def user(
        self,
        role: str = "STAFF",
        key: str | None = None,
        is_active: bool = True,
        login: bool = True,
    ) -> dict:
        cache_key = (role, key or role)
        if cache_key in self._users:
            return self._users[cache_key]

        token = _token()
        email = f"integration.{token.lower()}.{role.lower()}@example.com"
        user = User(
            id=uuid.uuid4(),
            full_name=f"Integration {role.title()} {token}",
            email=email,
            phone=_phone(),
            password_hash=hash_password(PASSWORD, rounds=4),
            role=role,
            is_active=is_active,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        self.track("users", user.id)

        record = {
            "id": user.id,
            "email": email,
            "role": role,
            "model": user,
            "password": PASSWORD,
        }
        if login:
            response = client.post(
                f"{API}/auth/login",
                json={"email": email, "password": PASSWORD},
            )
            assert response.status_code == 200, response.text
            body = response.json()
            record["token"] = body["access_token"]
            record["headers"] = {
                "Authorization": f"Bearer {body['access_token']}"
            }
        self._users[cache_key] = record
        return record

    # ------------------------------------------------------------------
    # Payload builders
    # ------------------------------------------------------------------
    @staticmethod
    def booking_payload(customer_id=None, **overrides) -> dict:
        now = datetime.now(timezone.utc)
        payload = {
            "pickup_address": "Ha Noi",
            "destination": "Thai Nguyen",
            "departure_time": _iso(now + timedelta(days=2)),
            "return_time": _iso(now + timedelta(days=3)),
            "passenger_count": 20,
            "requested_seat_capacity": 29,
            "notes": f"Integration booking {_token()}",
        }
        if customer_id is not None:
            payload["customer_id"] = str(customer_id)
        payload.update(overrides)
        return payload

    @staticmethod
    def trip_payload(booking_id, vehicle_id, driver_id, **overrides) -> dict:
        payload = {
            "booking_id": str(booking_id),
            "vehicle_id": str(vehicle_id),
            "driver_id": str(driver_id),
            "status": "PLANNED",
        }
        payload.update(overrides)
        return payload

    # ------------------------------------------------------------------
    # API-created entities (all tracked)
    # ------------------------------------------------------------------
    def create_vehicle(self, headers=None, **overrides) -> dict:
        headers = headers or self.user("STAFF")["headers"]
        payload = {
            "license_plate": f"INT{_token()[:8]}",
            "vehicle_type": "Coach",
            "seat_capacity": 29,
            "brand": "Integration",
            "model": "Bus",
            "manufacture_year": 2024,
            "fuel_consumption": 25.0,
            "current_odometer": 1000.0,
        }
        payload.update(overrides)
        response = client.post(
            f"{API}/vehicles",
            json=payload,
            headers=headers or {},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("vehicles", body["id"])
        return body

    def create_customer(self, user=None, headers=None, **overrides) -> dict:
        headers = headers or self.user("STAFF")["headers"]
        token = _token()
        payload = {
            "full_name": f"Integration Customer {token}",
            "phone": _phone(),
            "email": f"integration.guest.{token.lower()}@example.com",
        }
        if user is not None:
            payload.update(
                {
                    "user_id": str(user["id"]),
                    "full_name": user["model"].full_name,
                    "phone": user["model"].phone,
                    "email": user["email"],
                }
            )
        payload.update(overrides)
        response = client.post(
            f"{API}/customers",
            json=payload,
            headers=headers or {},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("customers", body["id"])
        return body

    def customer_for(self, user) -> dict:
        key = str(user["id"])
        if key not in self._customers:
            self._customers[key] = self.create_customer(user=user)
        return self._customers[key]

    def create_driver(self, user, headers=None, **overrides) -> dict:
        headers = headers or self.user("ADMIN")["headers"]
        payload = {
            "user_id": str(user["id"]),
            "license_number": f"INT-{_token()}",
            "license_class": "D",
            "license_expiry": (
                datetime.now(timezone.utc).date() + timedelta(days=365)
            ).isoformat(),
            "phone": user["model"].phone,
        }
        payload.update(overrides)
        response = client.post(
            f"{API}/drivers",
            json=payload,
            headers=headers or {},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("drivers", body["id"])
        return body

    def driver_for(self, user) -> dict:
        key = str(user["id"])
        if key not in self._drivers:
            self._drivers[key] = self.create_driver(user)
        return self._drivers[key]

    def create_booking(
        self, customer_id, actor, **overrides
    ) -> dict:
        payload = self.booking_payload(customer_id, **overrides)
        response = client.post(
            f"{API}/bookings",
            json=payload,
            headers=actor["headers"],
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("bookings", body["id"])
        return body

    def create_trip(
        self, booking, vehicle, driver, actor, **overrides
    ) -> dict:
        payload = self.trip_payload(
            booking["id"], vehicle["id"], driver["id"], **overrides
        )
        response = client.post(
            f"{API}/trips",
            json=payload,
            headers=actor["headers"],
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("trips", body["id"])
        return body

    def create_schedule(
        self,
        vehicle,
        driver,
        actor,
        trip_id=None,
        booking_id=None,
        **overrides,
    ) -> dict:
        now = datetime.now(timezone.utc)
        payload = {
            "vehicle_id": str(vehicle["id"]),
            "driver_id": str(driver["id"]),
            "start_time": _iso(now + timedelta(days=1)),
            "end_time": _iso(now + timedelta(days=1, hours=4)),
            "status": "DRAFT",
            "include_deadhead": True,
        }
        if trip_id is not None:
            payload["trip_id"] = str(trip_id)
        if booking_id is not None:
            payload["booking_id"] = str(booking_id)
        payload.update(overrides)
        response = client.post(
            f"{API}/schedules",
            json=payload,
            headers=actor["headers"],
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("schedules", body["id"])
        return body

    def create_price_rule(self, actor, **overrides) -> dict:
        payload = {
            "vehicle_type": "Coach",
            "rule_payload": {"base": 1000},
            "is_active": True,
        }
        payload.update(overrides)
        response = client.post(
            f"{API}/price-rules",
            json=payload,
            headers=actor["headers"],
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("price_rules", body["id"])
        return body

    def create_payment(self, booking, actor, **overrides) -> dict:
        now = datetime.now(timezone.utc)
        payload = {
            "booking_id": str(booking["id"]),
            "amount": "100.00",
            "payment_method": "CASH",
            "payment_type": "FULL",
            "payment_date": _iso(now),
            "status": "PAID",
        }
        payload.update(overrides)
        response = client.post(
            f"{API}/payments",
            json=payload,
            headers=actor["headers"],
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("payments", body["id"])
        return body

    def create_refund(self, payment, actor, amount) -> dict:
        response = client.post(
            f"{API}/refunds",
            json={
                "payment_id": str(payment["id"]),
                "amount": amount,
            },
            headers=actor["headers"],
        )
        assert response.status_code == 201, response.text
        body = response.json()
        self.track("refunds", body["id"])
        return body

    def stack(self, with_trip: bool = False):
        staff = self.user("STAFF")
        admin = self.user("ADMIN")
        driver_user = self.user("DRIVER", key="driver1")
        driver = self.driver_for(driver_user)
        vehicle = self.create_vehicle()
        customer_user = self.user("CUSTOMER", key="customer1")
        customer = self.customer_for(customer_user)
        booking = self.create_booking(customer["id"], staff)
        trip = None
        if with_trip:
            trip = self.create_trip(booking, vehicle, driver, staff)
        return SimpleNamespace(
            staff=staff,
            admin=admin,
            driver_user=driver_user,
            driver=driver,
            vehicle=vehicle,
            customer_user=customer_user,
            customer=customer,
            booking=booking,
            trip=trip,
        )

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------
    def cleanup(self) -> None:
        db = self.db
        db.rollback()
        ids = {
            kind: [uuid.UUID(value) for value in sorted(set(values))]
            for kind, values in self.registry.items()
        }

        def delete(model, filters) -> None:
            active = [item for item in filters if item is not None]
            if active:
                db.query(model).filter(or_(*active)).delete(
                    synchronize_session=False
                )

        delete(
            Refund,
            [
                Refund.id.in_(ids["refunds"]) if ids["refunds"] else None,
                Refund.payment_id.in_(ids["payments"])
                if ids["payments"]
                else None,
            ],
        )
        delete(
            Payment,
            [
                Payment.id.in_(ids["payments"]) if ids["payments"] else None,
                Payment.booking_id.in_(ids["bookings"])
                if ids["bookings"]
                else None,
            ],
        )
        delete(
            Incident,
            [
                Incident.id.in_(ids["incidents"])
                if ids["incidents"]
                else None,
                Incident.vehicle_id.in_(ids["vehicles"])
                if ids["vehicles"]
                else None,
                Incident.driver_id.in_(ids["drivers"])
                if ids["drivers"]
                else None,
                Incident.trip_id.in_(ids["trips"]) if ids["trips"] else None,
                Incident.schedule_id.in_(ids["schedules"])
                if ids["schedules"]
                else None,
            ],
        )
        delete(
            Maintenance,
            [
                Maintenance.id.in_(ids["maintenance"])
                if ids["maintenance"]
                else None,
                Maintenance.vehicle_id.in_(ids["vehicles"])
                if ids["vehicles"]
                else None,
            ],
        )
        delete(
            Schedule,
            [
                Schedule.id.in_(ids["schedules"])
                if ids["schedules"]
                else None,
                Schedule.vehicle_id.in_(ids["vehicles"])
                if ids["vehicles"]
                else None,
                Schedule.driver_id.in_(ids["drivers"])
                if ids["drivers"]
                else None,
                Schedule.trip_id.in_(ids["trips"]) if ids["trips"] else None,
                Schedule.booking_id.in_(ids["bookings"])
                if ids["bookings"]
                else None,
            ],
        )
        delete(
            TripStop,
            [
                TripStop.trip_id.in_(ids["trips"])
                if ids["trips"]
                else None
            ],
        )
        delete(
            Trip,
            [
                Trip.id.in_(ids["trips"]) if ids["trips"] else None,
                Trip.booking_id.in_(ids["bookings"])
                if ids["bookings"]
                else None,
                Trip.vehicle_id.in_(ids["vehicles"])
                if ids["vehicles"]
                else None,
                Trip.driver_id.in_(ids["drivers"])
                if ids["drivers"]
                else None,
            ],
        )
        delete(
            Booking,
            [
                Booking.id.in_(ids["bookings"]) if ids["bookings"] else None,
                Booking.customer_id.in_(ids["customers"])
                if ids["customers"]
                else None,
            ],
        )
        delete(
            Customer,
            [
                Customer.id.in_(ids["customers"])
                if ids["customers"]
                else None
            ],
        )
        delete(
            Driver,
            [Driver.id.in_(ids["drivers"]) if ids["drivers"] else None],
        )
        delete(
            Vehicle,
            [Vehicle.id.in_(ids["vehicles"]) if ids["vehicles"] else None],
        )
        delete(
            PriceRule,
            [
                PriceRule.id.in_(ids["price_rules"])
                if ids["price_rules"]
                else None
            ],
        )
        delete(
            User,
            [User.id.in_(ids["users"]) if ids["users"] else None],
        )
        db.commit()


@pytest.fixture(scope="module", autouse=True)
def capture_baseline_row_counts(owner_db):
    with owner_db.connect() as db:
        BASELINE_COUNTS.update(_counts(db))


@pytest.fixture
def world():
    db = SessionLocal()
    instance = World(db)
    try:
        yield instance
    finally:
        instance.cleanup()
        db.close()


# ----------------------------------------------------------------------
# Platform and authentication
# ----------------------------------------------------------------------
def test_health_and_openapi_are_available():
    health = client.get("/health")
    assert health.status_code == 200, health.text
    assert health.json()["status"] == "ok"

    openapi = client.get(f"{API}/openapi.json")
    assert openapi.status_code == 200, openapi.text
    paths = openapi.json()["paths"]
    for path in (
        "/api/v1/auth/login",
        "/api/v1/vehicles",
        "/api/v1/drivers",
        "/api/v1/bookings",
        "/api/v1/trips",
        "/api/v1/schedules",
        "/api/v1/payments",
        "/api/v1/refunds",
        "/api/v1/incidents",
        "/api/v1/maintenance",
    ):
        assert path in paths or f"{path}/" in paths, (
            f"missing OpenAPI path: {path}"
        )


def test_login_and_current_user_round_trip(world):
    staff = world.user("STAFF", key="login")

    me = client.get(f"{API}/auth/me", headers=staff["headers"])
    assert me.status_code == 200, me.text
    body = me.json()
    assert body["id"] == str(staff["id"])
    assert body["role"] == "STAFF"
    assert body["email"] == staff["email"]

    wrong_password = client.post(
        f"{API}/auth/login",
        json={"email": staff["email"], "password": "not-the-password"},
    )
    assert wrong_password.status_code == 401

    unknown_email = client.post(
        f"{API}/auth/login",
        json={
            "email": "integration.unknown@example.com",
            "password": PASSWORD,
        },
    )
    assert unknown_email.status_code == 401

    inactive = world.user(
        "STAFF", key="inactive", is_active=False, login=False
    )
    inactive_login = client.post(
        f"{API}/auth/login",
        json={"email": inactive["email"], "password": PASSWORD},
    )
    assert inactive_login.status_code == 403

    tampered = client.get(
        f"{API}/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert tampered.status_code == 401


PROTECTED_GET_ENDPOINTS = (
    "/bookings",
    "/trips",
    "/schedules",
    "/price-rules",
    "/payments",
    "/refunds",
    "/incidents",
    "/maintenance",
    "/auth/me",
)


@pytest.mark.parametrize("endpoint", PROTECTED_GET_ENDPOINTS)
def test_protected_endpoints_require_authentication(endpoint):
    response = client.get(f"{API}{endpoint}")
    assert response.status_code == 401, f"{endpoint}: {response.text}"


def test_role_permissions_are_enforced(world):
    customer = world.user("CUSTOMER", key="role-customer")
    driver_user = world.user("DRIVER", key="role-driver")
    staff = world.user("STAFF", key="role-staff")

    # Customers may list bookings, but only their own (API_SPEC §3.4).
    customer_bookings = client.get(
        f"{API}/bookings", headers=customer["headers"]
    )
    assert customer_bookings.status_code == 200
    assert customer_bookings.json()["total"] == 0

    for endpoint in (
        "/schedules",
        "/price-rules",
        "/payments",
        "/refunds",
        "/incidents",
        "/maintenance",
    ):
        response = client.get(
            f"{API}{endpoint}", headers=customer["headers"]
        )
        assert response.status_code == 403, (
            f"customer should not read {endpoint}: {response.text}"
        )

    driver_schedules = client.get(
        f"{API}/schedules", headers=driver_user["headers"]
    )
    assert driver_schedules.status_code == 403

    driver_trip_create = client.post(
        f"{API}/trips",
        json={
            "booking_id": str(uuid.uuid4()),
            "vehicle_id": str(uuid.uuid4()),
            "driver_id": str(uuid.uuid4()),
            "status": "SHOULD_NOT_EXIST",
        },
        headers=driver_user["headers"],
    )
    assert driver_trip_create.status_code == 403

    staff_price_rule = client.post(
        f"{API}/price-rules",
        json={
            "vehicle_type": "Coach",
            "rule_payload": {"base": 1},
            "is_active": True,
        },
        headers=staff["headers"],
    )
    assert staff_price_rule.status_code == 403

    staff_price_rules = client.get(
        f"{API}/price-rules", headers=staff["headers"]
    )
    assert staff_price_rules.status_code == 200


UUID_DETAIL_ENDPOINTS = (
    "/vehicles",
    "/drivers",
    "/customers",
    "/bookings",
    "/trips",
    "/schedules",
    "/price-rules",
    "/payments",
    "/refunds",
    "/incidents",
    "/maintenance",
)


@pytest.mark.parametrize("endpoint", UUID_DETAIL_ENDPOINTS)
def test_malformed_uuid_paths_return_422_not_500(world, endpoint):
    admin = world.user("ADMIN", key="uuid-admin")
    response = client.get(
        f"{API}{endpoint}/not-a-uuid", headers=admin["headers"]
    )
    assert response.status_code == 422, (
        f"{endpoint}: expected 422, got {response.status_code}: "
        f"{response.text}"
    )


@pytest.mark.parametrize("endpoint", UUID_DETAIL_ENDPOINTS)
def test_unknown_valid_uuid_returns_404(world, endpoint):
    admin = world.user("ADMIN", key="uuid-admin-404")
    response = client.get(
        f"{API}{endpoint}/{uuid.uuid4()}", headers=admin["headers"]
    )
    assert response.status_code == 404, (
        f"{endpoint}: expected 404, got {response.status_code}: "
        f"{response.text}"
    )


# ----------------------------------------------------------------------
# Vehicles, drivers and customers
# ----------------------------------------------------------------------
def test_vehicle_lifecycle_and_duplicate_plate(world):
    staff = world.user("STAFF", key="vehicle-staff")
    plate = f"INT{_token()[:8]}"
    created = world.create_vehicle(
        headers=staff["headers"], license_plate=plate.lower()
    )
    assert created["license_plate"] == plate.upper()
    vehicle_id = created["id"]

    fetched = client.get(
        f"{API}/vehicles/{vehicle_id}", headers=staff["headers"]
    )
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["license_plate"] == plate

    updated = client.put(
        f"{API}/vehicles/{vehicle_id}",
        json={"seat_capacity": 45, "brand": "Updated"},
        headers=staff["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["seat_capacity"] == 45
    assert updated.json()["brand"] == "Updated"

    status_update = client.patch(
        f"{API}/vehicles/{vehicle_id}/status",
        json={"status": "MAINTENANCE"},
        headers=staff["headers"],
    )
    assert status_update.status_code == 200, status_update.text
    assert status_update.json()["status"] == "MAINTENANCE"

    invalid_status = client.patch(
        f"{API}/vehicles/{vehicle_id}/status",
        json={"status": "FLYING"},
        headers=staff["headers"],
    )
    assert invalid_status.status_code == 400

    duplicate = client.post(
        f"{API}/vehicles",
        json={
            "license_plate": plate,
            "vehicle_type": "Coach",
            "seat_capacity": 29,
        },
        headers=staff["headers"],
    )
    assert duplicate.status_code == 409, duplicate.text  # TASK 18 BUG-04


def test_internal_endpoints_enforce_documented_roles(world):
    """Vehicle, driver and customer internals are no longer public.

    docs/API_SPEC.md 3.2, 3.3 and 3.11 allow Admin/Staff for these reads;
    driver creation is Admin-only and customer PII must not be public
    (section 1.5). This replaces the Task 11 deviation test that documented
    the previous public behaviour.
    """
    staff = world.user("STAFF", key="hardening-staff")
    driver = world.user("DRIVER", key="hardening-driver")
    customer = world.user("CUSTOMER", key="hardening-customer")

    for path in ("/vehicles", "/drivers", "/customers"):
        missing = client.get(f"{API}{path}")
        assert missing.status_code == 401, (path, missing.text)

        invalid = client.get(
            f"{API}{path}", headers={"Authorization": "Bearer not-a-token"}
        )
        assert invalid.status_code == 401, (path, invalid.text)

        for actor in (driver, customer):
            denied = client.get(f"{API}{path}", headers=actor["headers"])
            assert denied.status_code == 403, (path, actor["role"], denied.text)

        allowed = client.get(f"{API}{path}", headers=staff["headers"])
        assert allowed.status_code == 200, (path, allowed.text)

    # Unauthenticated writes must not create PII or fleet records.
    anonymous_vehicle = client.post(
        f"{API}/vehicles",
        json={
            "license_plate": f"PUB{_token()[:8]}",
            "vehicle_type": "Coach",
            "seat_capacity": 29,
        },
    )
    assert anonymous_vehicle.status_code == 401, anonymous_vehicle.text

    anonymous_customer = client.post(
        f"{API}/customers",
        json={
            "full_name": f"Public Customer {_token()}",
            "phone": _phone(),
        },
    )
    assert anonymous_customer.status_code == 401, anonymous_customer.text

    anonymous_driver = client.post(
        f"{API}/drivers",
        json={
            "user_id": str(driver["id"]),
            "license_number": f"INT-{_token()}",
            "license_class": "D",
            "license_expiry": (
                datetime.now(timezone.utc).date() + timedelta(days=365)
            ).isoformat(),
        },
    )
    assert anonymous_driver.status_code == 401, anonymous_driver.text

    # Staff may read and write vehicles/customers, but driver creation is
    # Admin-only per API_SPEC 3.3.
    staff_driver = client.post(
        f"{API}/drivers",
        json={
            "user_id": str(driver["id"]),
            "license_number": f"INT-{_token()}",
            "license_class": "D",
            "license_expiry": (
                datetime.now(timezone.utc).date() + timedelta(days=365)
            ).isoformat(),
        },
        headers=staff["headers"],
    )
    assert staff_driver.status_code == 403, staff_driver.text


def test_driver_profile_lifecycle_and_uniqueness(world):
    staff = world.user("STAFF", key="driver-staff")
    admin = world.user("ADMIN", key="driver-admin")
    driver_user = world.user("DRIVER", key="driver-life")
    driver = world.driver_for(driver_user)
    assert driver["user_id"] == str(driver_user["id"])

    fetched = client.get(
        f"{API}/drivers/{driver['id']}", headers=staff["headers"]
    )
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["license_number"] == driver["license_number"]

    duplicate_user = client.post(
        f"{API}/drivers",
        json={
            "user_id": str(driver_user["id"]),
            "license_number": f"INT-{_token()}",
            "license_class": "D",
            "license_expiry": (
                datetime.now(timezone.utc).date() + timedelta(days=365)
            ).isoformat(),
        },
        headers=admin["headers"],
    )
    assert duplicate_user.status_code == 409, duplicate_user.text

    other_driver_user = world.user("DRIVER", key="driver-life-2")
    duplicate_license = client.post(
        f"{API}/drivers",
        json={
            "user_id": str(other_driver_user["id"]),
            "license_number": driver["license_number"],
            "license_class": "D",
            "license_expiry": (
                datetime.now(timezone.utc).date() + timedelta(days=365)
            ).isoformat(),
        },
        headers=admin["headers"],
    )
    assert duplicate_license.status_code == 409, duplicate_license.text

    updated = client.put(
        f"{API}/drivers/{driver['id']}",
        json={"license_class": "E", "phone": "0912345678"},
        headers=staff["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["license_class"] == "E"
    assert updated.json()["phone"] == "0912345678"

    status_update = client.patch(
        f"{API}/drivers/{driver['id']}/status",
        json={"status": "ON_LEAVE"},
        headers=staff["headers"],
    )
    assert status_update.status_code == 200, status_update.text
    assert status_update.json()["status"] == "ON_LEAVE"


def test_customer_profile_lifecycle_and_uniqueness(world):
    staff = world.user("STAFF", key="customer-staff")
    customer_user = world.user("CUSTOMER", key="customer-life")
    customer = world.customer_for(customer_user)
    assert customer["user_id"] == str(customer_user["id"])

    duplicate_user = client.post(
        f"{API}/customers",
        json={
            "user_id": str(customer_user["id"]),
            "full_name": "Duplicate Link",
            "phone": _phone(),
        },
        headers=staff["headers"],
    )
    assert duplicate_user.status_code == 409, duplicate_user.text

    updated = client.put(
        f"{API}/customers/{customer['id']}",
        json={"full_name": "Updated Customer", "notes": "integration"},
        headers=staff["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Updated Customer"
    assert updated.json()["notes"] == "integration"

    fetched = client.get(
        f"{API}/customers/{customer['id']}", headers=staff["headers"]
    )
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["full_name"] == "Updated Customer"


# ----------------------------------------------------------------------
# Bookings
# ----------------------------------------------------------------------
def test_customer_booking_scoping_and_price_rejection(world):
    staff = world.user("STAFF", key="booking-staff")
    customer_user = world.user("CUSTOMER", key="booking-customer")
    customer = world.customer_for(customer_user)

    own = world.create_booking(None, customer_user, notes="own-booking")
    assert own["customer_id"] == customer["id"]
    assert own["status"] == "PENDING"

    other_user = world.user("CUSTOMER", key="booking-customer-2")
    other_customer = world.customer_for(other_user)
    other = world.create_booking(
        other_customer["id"], staff, notes="other-booking"
    )

    own_detail = client.get(
        f"{API}/bookings/{own['id']}", headers=customer_user["headers"]
    )
    assert own_detail.status_code == 200, own_detail.text

    other_detail = client.get(
        f"{API}/bookings/{other['id']}", headers=customer_user["headers"]
    )
    assert other_detail.status_code == 403, other_detail.text

    listed = client.get(
        f"{API}/bookings?limit=1000", headers=customer_user["headers"]
    )
    assert listed.status_code == 200, listed.text
    ids = {item["id"] for item in listed.json()["items"]}
    assert own["id"] in ids
    assert other["id"] not in ids

    price_attempt = client.post(
        f"{API}/bookings",
        json=world.booking_payload(None, quoted_price="100.00"),
        headers=customer_user["headers"],
    )
    assert price_attempt.status_code == 403, price_attempt.text

    foreign_attempt = client.post(
        f"{API}/bookings",
        json=world.booking_payload(other_customer["id"]),
        headers=customer_user["headers"],
    )
    assert foreign_attempt.status_code == 403, foreign_attempt.text


def test_staff_booking_requires_known_customer_and_persists_pricing(world):
    staff = world.user("STAFF", key="booking-staff-2")
    customer_user = world.user("CUSTOMER", key="booking-customer-3")
    customer = world.customer_for(customer_user)
    marker = f"INTEGRATION-{_token()}"

    missing_customer = client.post(
        f"{API}/bookings",
        json=world.booking_payload(None, notes=marker),
        headers=staff["headers"],
    )
    assert missing_customer.status_code == 422, missing_customer.text

    unknown_customer = client.post(
        f"{API}/bookings",
        json=world.booking_payload(uuid.uuid4(), notes=marker),
        headers=staff["headers"],
    )
    assert unknown_customer.status_code == 404, unknown_customer.text

    leaked = (
        world.db.query(Booking)
        .filter(Booking.notes == marker)
        .count()
    )
    assert leaked == 0

    booking = world.create_booking(customer["id"], staff, notes=marker)

    priced = client.put(
        f"{API}/bookings/{booking['id']}",
        json={"quoted_price": "250000.50", "confirmed_price": "240000.00"},
        headers=staff["headers"],
    )
    assert priced.status_code == 200, priced.text
    assert _dec(priced.json()["quoted_price"]) == Decimal("250000.50")
    assert _dec(priced.json()["confirmed_price"]) == Decimal("240000.00")

    customer_update = client.put(
        f"{API}/bookings/{booking['id']}",
        json={"notes": "customer cannot update"},
        headers=customer_user["headers"],
    )
    assert customer_update.status_code == 403

    confirmed = client.patch(
        f"{API}/bookings/{booking['id']}/status",
        json={"status": "CONFIRMED", "customer_agreed": True},
        headers=staff["headers"],
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "CONFIRMED"

    blank_status = client.patch(
        f"{API}/bookings/{booking['id']}/status",
        json={"status": "   "},
        headers=staff["headers"],
    )
    assert blank_status.status_code == 422, blank_status.text


# ----------------------------------------------------------------------
# Trips
# ----------------------------------------------------------------------
def test_trip_creation_and_driver_scoping(world):
    stack = world.stack(with_trip=False)
    trip = world.create_trip(
        stack.booking,
        stack.vehicle,
        stack.driver,
        stack.staff,
        distance_km=120.5,
    )
    assert trip["booking_id"] == stack.booking["id"]
    assert trip["vehicle_id"] == stack.vehicle["id"]
    assert trip["driver_id"] == stack.driver["id"]
    assert trip["vehicle_license_plate"] == stack.vehicle["license_plate"]
    assert trip["driver_name"] == stack.driver_user["model"].full_name
    assert trip["distance_km"] == 120.5

    own_trip = client.get(
        f"{API}/trips/{trip['id']}",
        headers=stack.driver_user["headers"],
    )
    assert own_trip.status_code == 200, own_trip.text

    driver_list = client.get(
        f"{API}/trips?limit=1000",
        headers=stack.driver_user["headers"],
    )
    assert driver_list.status_code == 200, driver_list.text
    assert {item["id"] for item in driver_list.json()["items"]} == {
        trip["id"]
    }

    other_driver_user = world.user("DRIVER", key="trip-driver-2")
    world.driver_for(other_driver_user)
    other_trip = client.get(
        f"{API}/trips/{trip['id']}",
        headers=other_driver_user["headers"],
    )
    assert other_trip.status_code == 403, other_trip.text

    other_list = client.get(
        f"{API}/trips?limit=1000&driver_id={trip['driver_id']}",
        headers=other_driver_user["headers"],
    )
    assert other_list.status_code == 200, other_list.text
    assert other_list.json()["total"] == 0

    customer_trip = client.get(
        f"{API}/trips/{trip['id']}",
        headers=stack.customer_user["headers"],
    )
    assert customer_trip.status_code == 403, customer_trip.text

    stops = client.get(
        f"{API}/trips/{trip['id']}/stops",
        headers=stack.staff["headers"],
    )
    assert stops.status_code == 200, stops.text
    assert stops.json() == []


def test_trip_creation_rejects_unknown_links_without_partial_rows(world):
    stack = world.stack(with_trip=False)
    # TASK 17 restricted trip status to trip_guard.TRIP_STATUSES, so a random
    # marker status is now rejected (422) before the links are checked. Leaks
    # are detected by counting the booking's trips instead.
    def trips_of_booking():
        return (
            world.db.query(Trip)
            .filter(Trip.booking_id == uuid.UUID(stack.booking["id"]))
            .count()
        )

    before = trips_of_booking()
    unknown_status = client.post(
        f"{API}/trips",
        json=world.trip_payload(
            stack.booking["id"],
            stack.vehicle["id"],
            stack.driver["id"],
            status=f"T{_token()[:8]}",
        ),
        headers=stack.staff["headers"],
    )
    assert unknown_status.status_code == 422, unknown_status.text

    for field in ("booking_id", "vehicle_id", "driver_id"):
        payload = world.trip_payload(
            stack.booking["id"],
            stack.vehicle["id"],
            stack.driver["id"],
        )
        payload[field] = str(uuid.uuid4())
        response = client.post(
            f"{API}/trips",
            json=payload,
            headers=stack.staff["headers"],
        )
        assert response.status_code == 404, (
            f"{field}: {response.text}"
        )

    world.db.expire_all()
    assert trips_of_booking() == before

    missing_status = client.post(
        f"{API}/trips",
        json={
            "booking_id": stack.booking["id"],
            "vehicle_id": stack.vehicle["id"],
            "driver_id": stack.driver["id"],
        },
        headers=stack.staff["headers"],
    )
    assert missing_status.status_code == 422

    invalid_times = client.post(
        f"{API}/trips",
        json=world.trip_payload(
            stack.booking["id"],
            stack.vehicle["id"],
            stack.driver["id"],
            actual_start=_iso(
                datetime.now(timezone.utc) + timedelta(hours=5)
            ),
            actual_end=_iso(
                datetime.now(timezone.utc) + timedelta(hours=1)
            ),
        ),
        headers=stack.staff["headers"],
    )
    assert invalid_times.status_code == 422, invalid_times.text


def test_trip_update_and_status_validation(world):
    stack = world.stack(with_trip=True)
    trip = stack.trip

    updated = client.put(
        f"{API}/trips/{trip['id']}",
        json={"distance_km": 321.75},
        headers=stack.staff["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["distance_km"] == 321.75

    invalid_window = client.put(
        f"{API}/trips/{trip['id']}",
        json={
            "actual_start": _iso(
                datetime.now(timezone.utc) + timedelta(hours=5)
            ),
            "actual_end": _iso(
                datetime.now(timezone.utc) + timedelta(hours=1)
            ),
        },
        headers=stack.staff["headers"],
    )
    assert invalid_window.status_code == 422, invalid_window.text

    # TASK 17: status must be one of trip_guard.TRIP_STATUSES; the former
    # free-form value IN_PROGRESS is now rejected and STARTED is used.
    legacy = client.patch(
        f"{API}/trips/{trip['id']}/status",
        json={"status": "IN_PROGRESS"},
        headers=stack.staff["headers"],
    )
    assert legacy.status_code == 422, legacy.text

    in_progress = client.patch(
        f"{API}/trips/{trip['id']}/status",
        json={"status": "STARTED"},
        headers=stack.staff["headers"],
    )
    assert in_progress.status_code == 200, in_progress.text
    assert in_progress.json()["status"] == "STARTED"

    blank = client.patch(
        f"{API}/trips/{trip['id']}/status",
        json={"status": "  "},
        headers=stack.staff["headers"],
    )
    assert blank.status_code == 422, blank.text


# ----------------------------------------------------------------------
# Schedules
# ----------------------------------------------------------------------
def test_schedule_linking_validation_and_visibility(world):
    stack = world.stack(with_trip=True)
    schedule = world.create_schedule(
        stack.vehicle,
        stack.driver,
        stack.staff,
        trip_id=stack.trip["id"],
        booking_id=stack.booking["id"],
    )
    assert schedule["trip_id"] == stack.trip["id"]
    assert schedule["booking_id"] == stack.booking["id"]
    assert schedule["include_deadhead"] is True

    fetched = client.get(
        f"{API}/schedules/{schedule['id']}",
        headers=stack.staff["headers"],
    )
    assert fetched.status_code == 200, fetched.text

    filtered = client.get(
        f"{API}/schedules?vehicle_id={stack.vehicle['id']}",
        headers=stack.admin["headers"],
    )
    assert filtered.status_code == 200, filtered.text
    assert schedule["id"] in {
        item["id"] for item in filtered.json()["items"]
    }

    for actor in (stack.driver_user, stack.customer_user):
        denied = client.get(
            f"{API}/schedules/{schedule['id']}",
            headers=actor["headers"],
        )
        assert denied.status_code == 403, denied.text

    unknown_trip = client.post(
        f"{API}/schedules",
        json={
            "vehicle_id": stack.vehicle["id"],
            "driver_id": stack.driver["id"],
            "trip_id": str(uuid.uuid4()),
            "start_time": _iso(
                datetime.now(timezone.utc) + timedelta(days=1)
            ),
            "end_time": _iso(
                datetime.now(timezone.utc) + timedelta(days=1, hours=2)
            ),
            "status": "DRAFT",
        },
        headers=stack.staff["headers"],
    )
    assert unknown_trip.status_code == 404, unknown_trip.text

    reversed_window = client.put(
        f"{API}/schedules/{schedule['id']}",
        json={
            "end_time": _iso(
                datetime.now(timezone.utc) - timedelta(days=1)
            )
        },
        headers=stack.staff["headers"],
    )
    assert reversed_window.status_code == 422, reversed_window.text

    rescheduled = client.put(
        f"{API}/schedules/{schedule['id']}",
        json={
            "start_time": _iso(
                datetime.now(timezone.utc) + timedelta(days=4)
            ),
            "end_time": _iso(
                datetime.now(timezone.utc) + timedelta(days=4, hours=5)
            ),
        },
        headers=stack.staff["headers"],
    )
    assert rescheduled.status_code == 200, rescheduled.text

    confirmed = client.patch(
        f"{API}/schedules/{schedule['id']}/status",
        json={"status": "CONFIRMED"},
        headers=stack.staff["headers"],
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "CONFIRMED"


# ----------------------------------------------------------------------
# Price rules
# ----------------------------------------------------------------------
def test_price_rule_xor_jsonb_roundtrip_and_permissions(world):
    admin = world.user("ADMIN", key="price-admin")
    staff = world.user("STAFF", key="price-staff")
    customer = world.user("CUSTOMER", key="price-customer")
    payload = {
        "base": 1000,
        "tiers": [{"min_km": 0, "price": 1500}, {"min_km": 100, "price": 1200}],
        "flags": {"peak": True, "holiday": False},
    }

    rule = world.create_price_rule(
        admin,
        vehicle_type="Coach",
        rule_payload=payload,
        effective_from=date.today().isoformat(),
        effective_to=(date.today() + timedelta(days=30)).isoformat(),
    )
    assert rule["rule_payload"] == payload
    assert rule["vehicle_type"] == "Coach"

    fetched = client.get(
        f"{API}/price-rules/{rule['id']}", headers=staff["headers"]
    )
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["rule_payload"] == payload

    seat_rule = world.create_price_rule(
        admin, vehicle_type=None, seat_capacity=29
    )
    assert seat_rule["seat_capacity"] == 29

    both = client.post(
        f"{API}/price-rules",
        json={
            "vehicle_type": "Coach",
            "seat_capacity": 29,
            "rule_payload": {"base": 1},
            "is_active": True,
        },
        headers=admin["headers"],
    )
    assert both.status_code == 422, both.text

    neither = client.post(
        f"{API}/price-rules",
        json={
            "rule_payload": {"base": 1},
            "is_active": True,
        },
        headers=admin["headers"],
    )
    assert neither.status_code == 422, neither.text

    bad_window = client.post(
        f"{API}/price-rules",
        json={
            "vehicle_type": "Coach",
            "rule_payload": {"base": 1},
            "is_active": True,
            "effective_from": date.today().isoformat(),
            "effective_to": (date.today() - timedelta(days=1)).isoformat(),
        },
        headers=admin["headers"],
    )
    assert bad_window.status_code == 422, bad_window.text

    staff_create = client.post(
        f"{API}/price-rules",
        json={
            "vehicle_type": "Coach",
            "rule_payload": {"base": 1},
            "is_active": True,
        },
        headers=staff["headers"],
    )
    assert staff_create.status_code == 403

    customer_list = client.get(
        f"{API}/price-rules", headers=customer["headers"]
    )
    assert customer_list.status_code == 403

    merged_selector = client.put(
        f"{API}/price-rules/{rule['id']}",
        json={"seat_capacity": 29},
        headers=admin["headers"],
    )
    assert merged_selector.status_code == 422, merged_selector.text

    deactivated = client.patch(
        f"{API}/price-rules/{rule['id']}/status",
        json={"is_active": False},
        headers=admin["headers"],
    )
    assert deactivated.status_code == 200, deactivated.text
    assert deactivated.json()["is_active"] is False


# ----------------------------------------------------------------------
# Payments and refunds
# ----------------------------------------------------------------------
def test_payment_and_refund_full_workflow(world):
    stack = world.stack(with_trip=False)
    payment = world.create_payment(stack.booking, stack.staff)
    payment_id = payment["id"]

    assert _dec(payment["amount"]) == Decimal("100.00")
    assert _dec(payment["refunded_amount"]) == Decimal("0.00")
    assert _dec(payment["committed_refund_amount"]) == Decimal("0.00")
    assert _dec(payment["remaining_refundable_amount"]) == Decimal("100.00")

    customer_create = client.post(
        f"{API}/payments",
        json={
            "booking_id": stack.booking["id"],
            "amount": "10.00",
            "payment_method": "CASH",
            "payment_type": "FULL",
            "payment_date": _iso(datetime.now(timezone.utc)),
            "status": "PAID",
        },
        headers=stack.customer_user["headers"],
    )
    assert customer_create.status_code == 403

    first_refund = world.create_refund(payment, stack.staff, "60.00")
    assert first_refund["status"] == "PENDING"
    assert first_refund["booking_id"] == stack.booking["id"]

    after_request = client.get(
        f"{API}/payments/{payment_id}", headers=stack.staff["headers"]
    )
    assert after_request.status_code == 200, after_request.text
    body = after_request.json()
    assert body["status"] == "PAID"
    assert _dec(body["refunded_amount"]) == Decimal("0.00")
    assert _dec(body["committed_refund_amount"]) == Decimal("60.00")
    assert _dec(body["remaining_refundable_amount"]) == Decimal("40.00")

    approved = client.patch(
        f"{API}/refunds/{first_refund['id']}/status",
        json={"status": "APPROVED"},
        headers=stack.admin["headers"],
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"

    succeeded = client.patch(
        f"{API}/refunds/{first_refund['id']}/status",
        json={"status": "SUCCEEDED"},
        headers=stack.admin["headers"],
    )
    assert succeeded.status_code == 200, succeeded.text
    assert succeeded.json()["status"] == "SUCCEEDED"

    after_success = client.get(
        f"{API}/payments/{payment_id}", headers=stack.staff["headers"]
    ).json()
    assert after_success["status"] == "PARTIALLY_REFUNDED"
    assert _dec(after_success["refunded_amount"]) == Decimal("60.00")
    assert _dec(after_success["committed_refund_amount"]) == Decimal("60.00")
    assert _dec(after_success["remaining_refundable_amount"]) == Decimal(
        "40.00"
    )

    repeat = client.patch(
        f"{API}/refunds/{first_refund['id']}/status",
        json={"status": "SUCCEEDED"},
        headers=stack.admin["headers"],
    )
    assert repeat.status_code == 409, repeat.text

    over_limit = client.post(
        f"{API}/refunds",
        json={"payment_id": payment_id, "amount": "50.00"},
        headers=stack.staff["headers"],
    )
    assert over_limit.status_code == 409, over_limit.text

    second_refund = world.create_refund(payment, stack.staff, "40.00")
    client.patch(
        f"{API}/refunds/{second_refund['id']}/status",
        json={"status": "APPROVED"},
        headers=stack.admin["headers"],
    )
    final = client.patch(
        f"{API}/refunds/{second_refund['id']}/status",
        json={"status": "SUCCEEDED"},
        headers=stack.admin["headers"],
    )
    assert final.status_code == 200, final.text

    fully_refunded = client.get(
        f"{API}/payments/{payment_id}", headers=stack.staff["headers"]
    ).json()
    assert fully_refunded["status"] == "REFUNDED"
    assert _dec(fully_refunded["refunded_amount"]) == Decimal("100.00")
    assert _dec(fully_refunded["remaining_refundable_amount"]) == Decimal(
        "0.00"
    )

    exhausted = client.post(
        f"{API}/refunds",
        json={"payment_id": payment_id, "amount": "0.01"},
        headers=stack.staff["headers"],
    )
    assert exhausted.status_code == 409, exhausted.text

    refunds = client.get(
        f"{API}/refunds?payment_id={payment_id}",
        headers=stack.staff["headers"],
    )
    assert refunds.status_code == 200, refunds.text
    assert refunds.json()["total"] == 2

    bad_target = client.patch(
        f"{API}/refunds/{second_refund['id']}/status",
        json={"status": "PENDING"},
        headers=stack.admin["headers"],
    )
    assert bad_target.status_code == 422, bad_target.text

    zero_refund = client.post(
        f"{API}/refunds",
        json={"payment_id": payment_id, "amount": "0.00"},
        headers=stack.staff["headers"],
    )
    assert zero_refund.status_code == 422, zero_refund.text

    customer_refunds = client.get(
        f"{API}/refunds", headers=stack.customer_user["headers"]
    )
    assert customer_refunds.status_code == 403


def test_refund_state_machine_rejects_skipped_transitions(world):
    stack = world.stack(with_trip=False)
    payment = world.create_payment(stack.booking, stack.staff, amount="100.00")
    refund = world.create_refund(payment, stack.staff, "10.00")

    skip_to_success = client.patch(
        f"{API}/refunds/{refund['id']}/status",
        json={"status": "SUCCEEDED"},
        headers=stack.admin["headers"],
    )
    assert skip_to_success.status_code == 409, skip_to_success.text

    skip_to_failed = client.patch(
        f"{API}/refunds/{refund['id']}/status",
        json={"status": "FAILED"},
        headers=stack.admin["headers"],
    )
    assert skip_to_failed.status_code == 409, skip_to_failed.text

    rejected = client.patch(
        f"{API}/refunds/{refund['id']}/status",
        json={"status": "REJECTED"},
        headers=stack.admin["headers"],
    )
    assert rejected.status_code == 200, rejected.text

    terminal = client.patch(
        f"{API}/refunds/{refund['id']}/status",
        json={"status": "APPROVED"},
        headers=stack.admin["headers"],
    )
    assert terminal.status_code == 409, terminal.text

    payment_after = client.get(
        f"{API}/payments/{payment['id']}", headers=stack.staff["headers"]
    ).json()
    assert payment_after["status"] == "PAID"
    assert _dec(payment_after["refunded_amount"]) == Decimal("0.00")
    assert _dec(payment_after["committed_refund_amount"]) == Decimal("0.00")


def test_payment_validation_and_operator_status_update(world):
    stack = world.stack(with_trip=False)

    zero = client.post(
        f"{API}/payments",
        json={
            "booking_id": stack.booking["id"],
            "amount": "0.00",
            "payment_method": "CASH",
            "payment_type": "FULL",
            "payment_date": _iso(datetime.now(timezone.utc)),
            "status": "PAID",
        },
        headers=stack.staff["headers"],
    )
    assert zero.status_code == 422, zero.text

    unknown_booking = client.post(
        f"{API}/payments",
        json={
            "booking_id": str(uuid.uuid4()),
            "amount": "10.00",
            "payment_method": "CASH",
            "payment_type": "FULL",
            "payment_date": _iso(datetime.now(timezone.utc)),
            "status": "PAID",
        },
        headers=stack.staff["headers"],
    )
    assert unknown_booking.status_code == 404, unknown_booking.text

    payment = world.create_payment(stack.booking, stack.staff)
    changed = client.patch(
        f"{API}/payments/{payment['id']}/status",
        json={"status": "SETTLED"},
        headers=stack.staff["headers"],
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["status"] == "SETTLED"

    listed = client.get(
        f"{API}/payments?booking_id={stack.booking['id']}",
        headers=stack.admin["headers"],
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 1


# ----------------------------------------------------------------------
# Incidents and maintenance
# ----------------------------------------------------------------------
def test_incident_links_and_driver_trip_scoping(world):
    stack = world.stack(with_trip=True)
    schedule = world.create_schedule(
        stack.vehicle,
        stack.driver,
        stack.staff,
        trip_id=stack.trip["id"],
        booking_id=stack.booking["id"],
    )

    general = client.post(
        f"{API}/incidents",
        json={
            "incident_type": "VEHICLE",
            "category": "BREAKDOWN",
            "description": "Engine warning during integration test",
            "vehicle_id": stack.vehicle["id"],
            "driver_id": stack.driver["id"],
            "trip_id": stack.trip["id"],
            "schedule_id": schedule["id"],
        },
        headers=stack.staff["headers"],
    )
    assert general.status_code == 201, general.text
    incident = general.json()
    world.track("incidents", incident["id"])
    assert incident["vehicle_id"] == stack.vehicle["id"]
    assert incident["driver_id"] == stack.driver["id"]
    assert incident["trip_id"] == stack.trip["id"]
    assert incident["schedule_id"] == schedule["id"]

    reported = client.post(
        f"{API}/trips/{stack.trip['id']}/incidents",
        json={
            "incident_type": "ROUTE",
            "category": "SEVERE_TRAFFIC",
            "description": "Heavy traffic reported by driver",
        },
        headers=stack.driver_user["headers"],
    )
    assert reported.status_code == 201, reported.text
    reported_body = reported.json()
    world.track("incidents", reported_body["id"])
    assert reported_body["trip_id"] == stack.trip["id"]
    assert reported_body["vehicle_id"] == stack.vehicle["id"]
    assert reported_body["driver_id"] == stack.driver["id"]

    other_driver_user = world.user("DRIVER", key="incident-driver-2")
    other_driver = world.driver_for(other_driver_user)
    # A different vehicle: since TASK 17 the trip guard rejects a second trip
    # on the same vehicle in the same window, which is not what this test is
    # about (a driver reporting on someone else's trip).
    other_trip = world.create_trip(
        stack.booking, world.create_vehicle(), other_driver, stack.staff
    )

    denied_report = client.post(
        f"{API}/trips/{other_trip['id']}/incidents",
        json={
            "incident_type": "DRIVER",
            "category": "OTHER",
            "description": "Wrong driver should be rejected",
        },
        headers=stack.driver_user["headers"],
    )
    assert denied_report.status_code == 403, denied_report.text

    customer_report = client.post(
        f"{API}/trips/{stack.trip['id']}/incidents",
        json={
            "incident_type": "PASSENGER",
            "category": "CUSTOMER_LATE",
            "description": "Customer should be rejected",
        },
        headers=stack.customer_user["headers"],
    )
    assert customer_report.status_code == 403, customer_report.text

    invalid_category = client.post(
        f"{API}/incidents",
        json={
            "incident_type": "VEHICLE",
            "category": "NOT_A_CATEGORY",
            "description": "Invalid category",
        },
        headers=stack.staff["headers"],
    )
    assert invalid_category.status_code == 422, invalid_category.text

    unknown_vehicle = client.post(
        f"{API}/incidents",
        json={
            "incident_type": "VEHICLE",
            "category": "OTHER",
            "description": "Unknown vehicle",
            "vehicle_id": str(uuid.uuid4()),
        },
        headers=stack.staff["headers"],
    )
    assert unknown_vehicle.status_code == 404, unknown_vehicle.text

    filtered = client.get(
        f"{API}/incidents?trip_id={stack.trip['id']}",
        headers=stack.staff["headers"],
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["total"] >= 2

    invalid_filter = client.get(
        f"{API}/incidents?incident_type=BOGUS",
        headers=stack.staff["headers"],
    )
    assert invalid_filter.status_code == 400, invalid_filter.text


def test_maintenance_lifecycle_and_date_validation(world):
    stack = world.stack(with_trip=False)
    vehicle_id = stack.vehicle["id"]
    today = date.today()

    created = client.post(
        f"{API}/vehicles/{vehicle_id}/maintenance",
        json={
            "maintenance_type": "Scheduled service",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=1)).isoformat(),
            "odometer": 1000.0,
            "cost": "500000.00",
            "description": "Integration maintenance",
        },
        headers=stack.staff["headers"],
    )
    assert created.status_code == 201, created.text
    record = created.json()
    world.track("maintenance", record["id"])
    assert record["vehicle_id"] == vehicle_id

    listed = client.get(
        f"{API}/vehicles/{vehicle_id}/maintenance",
        headers=stack.admin["headers"],
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["total"] == 1

    all_records = client.get(
        f"{API}/maintenance?vehicle_id={vehicle_id}",
        headers=stack.staff["headers"],
    )
    assert all_records.status_code == 200, all_records.text
    assert all_records.json()["total"] == 1

    fetched = client.get(
        f"{API}/maintenance/{record['id']}", headers=stack.staff["headers"]
    )
    assert fetched.status_code == 200, fetched.text

    updated = client.put(
        f"{API}/maintenance/{record['id']}",
        json={"cost": "650000.00", "description": "Updated maintenance"},
        headers=stack.staff["headers"],
    )
    assert updated.status_code == 200, updated.text
    assert _dec(updated.json()["cost"]) == Decimal("650000.00")

    reversed_create = client.post(
        f"{API}/vehicles/{vehicle_id}/maintenance",
        json={
            "maintenance_type": "Repair",
            "start_date": today.isoformat(),
            "end_date": (today - timedelta(days=1)).isoformat(),
        },
        headers=stack.staff["headers"],
    )
    assert reversed_create.status_code == 422, reversed_create.text

    reversed_update = client.put(
        f"{API}/maintenance/{record['id']}",
        json={"end_date": (today - timedelta(days=2)).isoformat()},
        headers=stack.staff["headers"],
    )
    assert reversed_update.status_code == 422, reversed_update.text

    unknown_vehicle = client.post(
        f"{API}/vehicles/{uuid.uuid4()}/maintenance",
        json={
            "maintenance_type": "Repair",
            "start_date": today.isoformat(),
            "end_date": today.isoformat(),
        },
        headers=stack.staff["headers"],
    )
    assert unknown_vehicle.status_code == 404, unknown_vehicle.text

    negative_cost = client.post(
        f"{API}/vehicles/{vehicle_id}/maintenance",
        json={
            "maintenance_type": "Repair",
            "start_date": today.isoformat(),
            "end_date": today.isoformat(),
            "cost": "-1.00",
        },
        headers=stack.staff["headers"],
    )
    assert negative_cost.status_code == 422, negative_cost.text

    for actor in (stack.driver_user, stack.customer_user):
        denied = client.get(
            f"{API}/maintenance", headers=actor["headers"]
        )
        assert denied.status_code == 403, denied.text


# ----------------------------------------------------------------------
# Database constraints
# ----------------------------------------------------------------------
def test_database_constraints_are_enforced(world):
    stack = world.stack(with_trip=False)
    payment = world.create_payment(stack.booking, stack.staff)
    today = date.today()

    both_selectors = PriceRule(
        vehicle_type="Coach",
        seat_capacity=29,
        rule_payload={"base": 1},
        is_active=True,
    )
    world.db.add(both_selectors)
    with pytest.raises(IntegrityError) as price_error:
        world.db.commit()
    assert "ck_price_rules_single_selector" in str(
        price_error.value.orig
    ).lower()
    world.db.rollback()

    reversed_dates = Maintenance(
        vehicle_id=uuid.UUID(stack.vehicle["id"]),
        maintenance_type="Repair",
        start_date=today,
        end_date=today - timedelta(days=1),
    )
    world.db.add(reversed_dates)
    with pytest.raises(IntegrityError) as maintenance_error:
        world.db.commit()
    assert "ck_maintenance_dates_ordered" in str(
        maintenance_error.value.orig
    ).lower()
    world.db.rollback()

    invalid_refund = Refund(
        payment_id=uuid.UUID(payment["id"]),
        amount=Decimal("1.00"),
        status="BOGUS",
    )
    world.db.add(invalid_refund)
    with pytest.raises(IntegrityError) as refund_error:
        world.db.commit()
    assert "ck_refunds_status_allowed" in str(
        refund_error.value.orig
    ).lower()
    world.db.rollback()

    zero_payment = Payment(
        booking_id=uuid.UUID(stack.booking["id"]),
        amount=Decimal("0.00"),
        payment_method="CASH",
        payment_type="FULL",
        payment_date=datetime.now(timezone.utc),
        status="PAID",
    )
    world.db.add(zero_payment)
    with pytest.raises(IntegrityError) as payment_error:
        world.db.commit()
    assert "ck_payments_amount_positive" in str(
        payment_error.value.orig
    ).lower()
    world.db.rollback()

    # The session remains usable after each rejected transaction.
    assert world.db.execute(text("SELECT 1")).scalar_one() == 1
    assert (
        world.db.query(Refund)
        .filter(Refund.payment_id == uuid.UUID(payment["id"]))
        .count()
        == 0
    )


# ----------------------------------------------------------------------
# Cleanup guard (must stay last in the file)
# ----------------------------------------------------------------------
def test_zz_row_counts_return_to_baseline(owner_db):
    with owner_db.connect() as db:
        after = _counts(db)

    print(f"\nBaseline row counts: {BASELINE_COUNTS}")
    print(f"Final row counts:    {after}")
    assert after == BASELINE_COUNTS, (
        "Integration tests leaked or removed database rows: "
        f"baseline={BASELINE_COUNTS} final={after}"
    )
