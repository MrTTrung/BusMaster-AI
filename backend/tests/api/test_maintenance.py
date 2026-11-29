import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.customer import Customer
from app.models.maintenance import Maintenance
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
BASE = "/api/v1/maintenance"
VEHICLES = "/api/v1/vehicles"


def _token() -> str:
    return uuid.uuid4().hex[:10].upper()


def _phone() -> str:
    return f"09{uuid.uuid4().int % 100_000_000:08d}"


def _headers(user: User) -> dict:
    token = create_access_token(user.id, user.role)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def factory(db: Session):
    created = {"users": [], "vehicles": [], "customers": []}

    def make_user(role: str = "ADMIN", is_active: bool = True) -> User:
        token = _token()
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Maintenance {role.title()} {token}",
            email=(
                f"pytest.maintenance.{token.lower()}.{role.lower()}"
                "@example.com"
            ),
            phone=_phone(),
            password_hash=hash_password("Pytest-Passw0rd-123", rounds=4),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created["users"].append(user.id)
        return user

    def make_customer(**overrides) -> Customer:
        token = _token()
        values = {
            "user_id": None,
            "full_name": f"Pytest Maintenance Customer {token}",
            "phone": _phone(),
            "email": (
                f"pytest.maintenance.guest.{token.lower()}@example.com"
            ),
            "loyalty_class": None,
            "notes": None,
        }
        values.update(overrides)
        customer = Customer(id=uuid.uuid4(), **values)
        db.add(customer)
        db.commit()
        db.refresh(customer)
        created["customers"].append(customer.id)
        return customer

    def make_vehicle(**overrides) -> Vehicle:
        token = _token()
        values = {
            "license_plate": f"PMT{token[:8]}",
            "vehicle_type": "Coach",
            "seat_capacity": 29,
            "brand": "Pytest",
            "model": "MaintenanceModel",
            "manufacture_year": 2024,
            "fuel_consumption": Decimal("25.00"),
            "status": "AVAILABLE",
            "registration_expiry": None,
            "insurance_expiry": None,
            "current_odometer": Decimal("1000.00"),
            "is_active": True,
        }
        values.update(overrides)
        vehicle = Vehicle(id=uuid.uuid4(), **values)
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)
        created["vehicles"].append(vehicle.id)
        return vehicle

    yield {
        "make_user": make_user,
        "make_customer": make_customer,
        "make_vehicle": make_vehicle,
    }

    db.rollback()
    if created["vehicles"]:
        db.query(Maintenance).filter(
            Maintenance.vehicle_id.in_(created["vehicles"])
        ).delete(synchronize_session=False)
    if created["customers"]:
        db.query(Customer).filter(
            Customer.id.in_(created["customers"])
        ).delete(synchronize_session=False)
    if created["vehicles"]:
        db.query(Vehicle).filter(
            Vehicle.id.in_(created["vehicles"])
        ).delete(synchronize_session=False)
    if created["users"]:
        db.query(User).filter(User.id.in_(created["users"])).delete(
            synchronize_session=False
        )
    db.commit()


def _payload(**overrides) -> dict:
    values = {
        "maintenance_type": "Scheduled service",
        "start_date": "2026-01-10",
        "end_date": "2026-01-12",
        "odometer": "15000.00",
        "cost": "1500000.00",
        "description": f"Pytest Maintenance {_token()}",
        "next_due_date": "2026-07-10",
    }
    values.update(overrides)
    return values


def _create(vehicle: Vehicle, headers: dict, **overrides) -> dict:
    response = client.post(
        f"{VEHICLES}/{vehicle.id}/maintenance",
        json=_payload(**overrides),
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_create_maintenance_record(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    vehicle = factory["make_vehicle"]()

    body = _create(vehicle, _headers(admin))
    assert body["vehicle_id"] == str(vehicle.id)
    assert body["maintenance_type"] == "Scheduled service"
    assert body["start_date"] == "2026-01-10"
    assert body["end_date"] == "2026-01-12"
    assert Decimal(body["odometer"]) == Decimal("15000.00")
    assert Decimal(body["cost"]) == Decimal("1500000.00")
    assert body["next_due_date"] == "2026-07-10"
    assert body["description"].startswith("Pytest Maintenance")
    assert body["created_at"] is not None
    assert body["updated_at"] is not None

    detail = client.get(
        f"{BASE}/{body['id']}", headers=_headers(staff)
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == body["id"]

    # Recording maintenance must not change the vehicle status automatically.
    vehicle_response = client.get(
        f"{VEHICLES}/{vehicle.id}", headers=_headers(staff)
    )
    assert vehicle_response.status_code == 200, vehicle_response.text
    assert vehicle_response.json()["status"] == "AVAILABLE"


def test_maintenance_permissions(factory):
    driver = factory["make_user"]("DRIVER")
    customer = factory["make_user"]("CUSTOMER")
    factory["make_customer"]()
    vehicle = factory["make_vehicle"]()

    anonymous = client.get(f"{VEHICLES}/{vehicle.id}/maintenance")
    assert anonymous.status_code == 401, anonymous.text

    for user in (driver, customer):
        headers = _headers(user)
        listed = client.get(
            f"{VEHICLES}/{vehicle.id}/maintenance", headers=headers
        )
        assert listed.status_code == 403, listed.text
        created = client.post(
            f"{VEHICLES}/{vehicle.id}/maintenance",
            json=_payload(),
            headers=headers,
        )
        assert created.status_code == 403, created.text


def test_create_maintenance_validation(factory):
    admin = factory["make_user"]("ADMIN")
    vehicle = factory["make_vehicle"]()
    headers = _headers(admin)
    url = f"{VEHICLES}/{vehicle.id}/maintenance"

    invalid_dates = client.post(
        url,
        json=_payload(start_date="2026-01-12", end_date="2026-01-10"),
        headers=headers,
    )
    assert invalid_dates.status_code == 422, invalid_dates.text

    negative_cost = client.post(
        url, json=_payload(cost="-1.00"), headers=headers
    )
    assert negative_cost.status_code == 422, negative_cost.text

    negative_odometer = client.post(
        url, json=_payload(odometer="-1.00"), headers=headers
    )
    assert negative_odometer.status_code == 422, negative_odometer.text

    empty_type = client.post(
        url, json=_payload(maintenance_type="   "), headers=headers
    )
    assert empty_type.status_code == 422, empty_type.text

    unknown_field = client.post(
        url, json=_payload(status="DONE"), headers=headers
    )
    assert unknown_field.status_code == 422, unknown_field.text

    missing_vehicle = client.post(
        f"{VEHICLES}/{uuid.uuid4()}/maintenance",
        json=_payload(),
        headers=headers,
    )
    assert missing_vehicle.status_code == 404, missing_vehicle.text
    assert missing_vehicle.json()["detail"] == "Vehicle not found"

    missing_list = client.get(
        f"{VEHICLES}/{uuid.uuid4()}/maintenance", headers=headers
    )
    assert missing_list.status_code == 404, missing_list.text


def test_list_maintenance_history(factory):
    admin = factory["make_user"]("ADMIN")
    headers = _headers(admin)
    vehicle_one = factory["make_vehicle"]()
    vehicle_two = factory["make_vehicle"]()

    first = _create(
        vehicle_one,
        headers,
        maintenance_type="Repair",
        start_date="2026-02-01",
        end_date="2026-02-02",
    )
    second = _create(
        vehicle_one,
        headers,
        maintenance_type="Scheduled service",
        start_date="2026-03-01",
        end_date="2026-03-03",
    )
    _create(
        vehicle_two,
        headers,
        maintenance_type="Repair",
        start_date="2026-04-01",
        end_date="2026-04-02",
    )

    nested = client.get(
        f"{VEHICLES}/{vehicle_one.id}/maintenance", headers=headers
    )
    assert nested.status_code == 200, nested.text
    nested_body = nested.json()
    assert nested_body["total"] == 2
    assert {item["id"] for item in nested_body["items"]} == {
        first["id"],
        second["id"],
    }
    # Newest start_date first.
    assert nested_body["items"][0]["id"] == second["id"]

    page = client.get(
        f"{VEHICLES}/{vehicle_one.id}/maintenance",
        params={"skip": 1, "limit": 1},
        headers=headers,
    )
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 2
    assert page.json()["skip"] == 1
    assert page.json()["limit"] == 1
    assert len(page.json()["items"]) == 1
    assert page.json()["items"][0]["id"] == first["id"]

    filtered = client.get(
        BASE, params={"vehicle_id": str(vehicle_one.id)}, headers=headers
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["total"] == 2
    assert all(
        item["vehicle_id"] == str(vehicle_one.id)
        for item in filtered.json()["items"]
    )


def test_get_maintenance_not_found(factory):
    staff = factory["make_user"]("STAFF")
    response = client.get(
        f"{BASE}/{uuid.uuid4()}", headers=_headers(staff)
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Maintenance record not found"


def test_update_maintenance_record(factory):
    admin = factory["make_user"]("ADMIN")
    staff = factory["make_user"]("STAFF")
    driver = factory["make_user"]("DRIVER")
    factory["make_customer"]()
    vehicle = factory["make_vehicle"]()
    body = _create(vehicle, _headers(admin))
    headers = _headers(staff)

    updated = client.put(
        f"{BASE}/{body['id']}",
        json={
            "maintenance_type": "Repair",
            "start_date": "2026-01-11",
            "end_date": "2026-01-13",
            "cost": "2000000.00",
            "description": f"Pytest Maintenance updated {_token()}",
            "next_due_date": "2026-08-01",
        },
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    updated_body = updated.json()
    assert updated_body["maintenance_type"] == "Repair"
    assert updated_body["start_date"] == "2026-01-11"
    assert updated_body["end_date"] == "2026-01-13"
    assert Decimal(updated_body["cost"]) == Decimal("2000000.00")
    assert updated_body["description"].startswith("Pytest Maintenance updated")
    assert updated_body["next_due_date"] == "2026-08-01"

    invalid_end = client.put(
        f"{BASE}/{body['id']}",
        json={"end_date": "2026-01-01"},
        headers=headers,
    )
    assert invalid_end.status_code == 422, invalid_end.text

    invalid_start = client.put(
        f"{BASE}/{body['id']}",
        json={"start_date": "2026-02-01"},
        headers=headers,
    )
    assert invalid_start.status_code == 422, invalid_start.text

    null_start = client.put(
        f"{BASE}/{body['id']}",
        json={"start_date": None},
        headers=headers,
    )
    assert null_start.status_code == 422, null_start.text

    forbidden = client.put(
        f"{BASE}/{body['id']}",
        json={"description": "Pytest Maintenance driver edit"},
        headers=_headers(driver),
    )
    assert forbidden.status_code == 403, forbidden.text

    missing = client.put(
        f"{BASE}/{uuid.uuid4()}",
        json={"description": "Pytest Maintenance missing"},
        headers=headers,
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"] == "Maintenance record not found"
