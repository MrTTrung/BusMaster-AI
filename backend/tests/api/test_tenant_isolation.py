"""Organization (tenant) isolation, enterprise decision Q-01.

A second organization ("B") is created next to the default one. Every check
below must hold in both directions; each test cleans up what it wrote.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, hash_password
from app.core.tenancy import ORG_KEY, TenantContextError, clear_organization
from app.db.session import SessionLocal
from app.main import app
from app.models.booking import Booking
from app.models.customer import Customer
from app.models.organization import Organization
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
PASSWORD = "Pytest-Tenant-Passw0rd"


def _tok() -> str:
    return uuid.uuid4().hex[:10]


def _phone() -> str:
    return f"09{uuid.uuid4().int % 10**8:08d}"


def _headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


class World:
    """Rows in the default organization and in organization B."""

    def __init__(self, owner):
        self.owner = owner  # organizations are created by the owner role only
        with SessionLocal() as db:
            self.org_a = db.info[ORG_KEY]
        self.org_b = uuid.uuid4()
        with owner.begin() as conn:
            conn.execute(text("INSERT INTO organizations (id, code, name) VALUES (:i, :c, 'Pytest Org B')"),
                         {"i": self.org_b, "c": f"pytest-{_tok()}"})

    def session(self, org):
        return SessionLocal(info={ORG_KEY: org})

    def user(self, org, role="ADMIN") -> User:
        with self.session(org) as db:
            user = User(
                full_name=f"Pytest Tenant {role}", email=f"tenant.{_tok()}@pytest-tenant.example.com",
                phone=_phone(), password_hash=hash_password(PASSWORD, rounds=4), role=role, is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            db.expunge(user)
            return user

    def vehicle(self, org, plate=None) -> Vehicle:
        with self.session(org) as db:
            vehicle = Vehicle(license_plate=plate or f"TN{_tok()[:8].upper()}", vehicle_type="Coach", seat_capacity=29)
            db.add(vehicle)
            db.commit()
            db.refresh(vehicle)
            db.expunge(vehicle)
            return vehicle

    def customer_and_booking(self, org):
        with self.session(org) as db:
            customer = Customer(full_name="Pytest Tenant Customer", phone=_phone())
            db.add(customer)
            db.flush()
            now = datetime.now(timezone.utc)
            booking = Booking(
                customer_id=customer.id, pickup_address="A", destination="B",
                departure_time=now + timedelta(days=3), return_time=now + timedelta(days=4),
                passenger_count=10, requested_seat_capacity=29, status="PENDING",
            )
            db.add(booking)
            db.commit()
            return customer.id, booking.id

    def cleanup(self):
        with self.owner.begin() as db:
            orgs = {"a": self.org_a, "b": self.org_b}
            db.execute(text("DELETE FROM audit_logs WHERE organization_id = :b"), orgs)
            for table in ("trips", "bookings", "customers", "vehicles", "branches"):
                db.execute(text(f"DELETE FROM {table} WHERE organization_id = :b"), orgs)
            db.execute(text("DELETE FROM bookings WHERE pickup_address = 'A' AND destination = 'B' AND notes IS NULL "
                            "AND organization_id = :a AND customer_id IN (SELECT id FROM customers "
                            "WHERE full_name = 'Pytest Tenant Customer')"), orgs)
            db.execute(text("DELETE FROM customers WHERE full_name = 'Pytest Tenant Customer'"))
            db.execute(text("DELETE FROM vehicles WHERE license_plate LIKE 'TN%' AND organization_id = :a"), orgs)
            db.execute(text("DELETE FROM users WHERE email LIKE '%@pytest-tenant.example.com'"))
            db.execute(text("DELETE FROM organizations WHERE id = :b"), orgs)


@pytest.fixture
def world(owner_db):
    w = World(owner_db)
    yield w
    w.cleanup()


def test_lists_and_reads_are_scoped_to_the_callers_organization(world):
    admin_a, admin_b = world.user(world.org_a), world.user(world.org_b)
    vehicle_a, vehicle_b = world.vehicle(world.org_a), world.vehicle(world.org_b)

    listed_b = {v["id"] for v in client.get("/api/v1/vehicles/?limit=100", headers=_headers(admin_b)).json()["items"]}
    assert str(vehicle_b.id) in listed_b
    assert str(vehicle_a.id) not in listed_b
    assert client.get(f"/api/v1/vehicles/{vehicle_a.id}", headers=_headers(admin_b)).status_code == 404
    assert client.get(f"/api/v1/vehicles/{vehicle_b.id}", headers=_headers(admin_a)).status_code == 404
    assert client.get(f"/api/v1/vehicles/{vehicle_a.id}", headers=_headers(admin_a)).status_code == 200


def test_users_of_another_organization_are_invisible(world):
    admin_a, admin_b = world.user(world.org_a), world.user(world.org_b)
    response = client.get("/api/v1/users/?limit=100", headers=_headers(admin_b))
    assert response.status_code == 200, response.text
    ids = {u["id"] for u in response.json()["items"]}
    assert str(admin_b.id) in ids and str(admin_a.id) not in ids
    assert client.get(f"/api/v1/users/{admin_a.id}", headers=_headers(admin_b)).status_code == 404


def test_cannot_book_for_a_customer_of_another_organization(world):
    admin_b = world.user(world.org_b)
    customer_a, _ = world.customer_and_booking(world.org_a)
    now = datetime.now(timezone.utc)
    response = client.post("/api/v1/bookings", headers=_headers(admin_b), json={
        "customer_id": str(customer_a), "pickup_address": "X", "destination": "Y",
        "departure_time": (now + timedelta(days=5)).isoformat(),
        "return_time": (now + timedelta(days=6)).isoformat(),
        "passenger_count": 5, "requested_seat_capacity": 29,
    })
    assert response.status_code in (404, 422), response.text


def test_licence_plate_is_unique_per_organization(world):
    admin_b = world.user(world.org_b)
    vehicle_a = world.vehicle(world.org_a)
    payload = {"license_plate": vehicle_a.license_plate, "vehicle_type": "Coach", "seat_capacity": 29}
    first = client.post("/api/v1/vehicles/", headers=_headers(admin_b), json=payload)
    assert first.status_code == 201, first.text
    second = client.post("/api/v1/vehicles/", headers=_headers(admin_b), json=payload)
    assert second.status_code == 409, second.text


def test_database_refuses_a_reference_to_another_organizations_row(world):
    _, booking_a = world.customer_and_booking(world.org_a)
    vehicle_b = world.vehicle(world.org_b)
    with world.session(world.org_b) as db:
        db.add(Trip(booking_id=booking_a, vehicle_id=vehicle_b.id, status="SCHEDULED"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_a_session_without_organization_fails_closed(world):
    with SessionLocal() as db:
        clear_organization(db)
        with pytest.raises(TenantContextError):
            db.query(Vehicle).first()
        with pytest.raises(TenantContextError):
            db.add(Vehicle(license_plate="TNNOORG", vehicle_type="Coach", seat_capacity=29))
            db.flush()


def test_a_row_cannot_move_to_another_organization(world):
    vehicle_b = world.vehicle(world.org_b)
    with world.session(world.org_b) as db:
        row = db.get(Vehicle, vehicle_b.id)
        row.organization_id = world.org_a
        with pytest.raises(TenantContextError):
            db.flush()


def test_a_new_row_cannot_name_another_organization(world):
    with world.session(world.org_b) as db:
        db.add(Vehicle(license_plate="TNOTHER1", vehicle_type="Coach", seat_capacity=29, organization_id=world.org_a))
        with pytest.raises(TenantContextError):
            db.flush()


def test_login_works_per_organization_and_audit_is_filed_under_it(world):
    admin_b = world.user(world.org_b)
    response = client.post("/api/v1/auth/login", json={"email": admin_b.email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    with world.owner.connect() as db:
        org = db.execute(text(
            "SELECT organization_id FROM audit_logs WHERE action = 'auth.login_success' "
            "AND target_id = :u ORDER BY occurred_at DESC LIMIT 1"), {"u": str(admin_b.id)}).scalar()
    assert org == world.org_b


def test_inactive_organization_is_refused(world):
    admin_b = world.user(world.org_b)
    with world.owner.begin() as db:  # only the owner can deactivate an organization
        db.execute(text("UPDATE organizations SET is_active = false WHERE id = :b"), {"b": world.org_b})
    assert client.get("/api/v1/auth/me", headers=_headers(admin_b)).status_code == 403
    login = client.post("/api/v1/auth/login", json={"email": admin_b.email, "password": PASSWORD})
    assert login.status_code == 403, login.text


def test_public_registration_goes_to_the_public_organization(world):
    email = f"tenant.reg.{_tok()}@pytest-tenant.example.com"
    response = client.post("/api/v1/auth/register", json={
        "full_name": "Pytest Tenant Register", "email": email, "phone": _phone(), "password": PASSWORD,
    })
    assert response.status_code == 201, response.text
    with world.owner.begin() as db:
        user = db.execute(text("SELECT id, role, organization_id FROM users WHERE email = :e"), {"e": email}).one()
        customer_org = db.execute(text("SELECT organization_id FROM customers WHERE user_id = :u"), {"u": user.id}).scalar()
        assert user.role == "CUSTOMER"
        assert user.organization_id == world.org_a == customer_org
        db.execute(text("DELETE FROM customers WHERE user_id = :u"), {"u": user.id})
        db.execute(text("DELETE FROM audit_logs WHERE actor_user_id = :u OR target_id = :s"), {"u": user.id, "s": str(user.id)})
        db.execute(text("DELETE FROM users WHERE id = :u"), {"u": user.id})
