import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.user import User
from app.models.vehicle import Vehicle

client = TestClient(app)
BASE = "/api/v1/vehicles"


def _token() -> str:
    return uuid.uuid4().hex[:10].upper()


def _new_user(db: Session, role: str) -> User:
    token = _token()
    user = User(
        id=uuid.uuid4(),
        full_name=f"Pytest Vehicle {token}",
        email=f"pytest.vehicle.{token.lower()}@example.com",
        phone=f"09{uuid.uuid4().int % 100_000_000:08d}",
        password_hash="pytest-not-used",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _auth(user: User) -> dict:
    return {
        "Authorization": f"Bearer {create_access_token(user.id, user.role)}"
    }


def _vehicle_payload(**overrides) -> dict:
    payload = {
        "license_plate": f"PY{_token()[:8]}",
        "vehicle_type": "Coach",
        "seat_capacity": 29,
        "brand": "Pytest",
        "model": "Bus",
        "manufacture_year": 2024,
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def actor(db):
    created_users: list[uuid.UUID] = []

    def make(role: str) -> tuple[User, dict]:
        user = _new_user(db, role)
        created_users.append(user.id)
        return user, _auth(user)

    yield make

    db.rollback()
    if created_users:
        db.query(User).filter(User.id.in_(created_users)).delete(
            synchronize_session=False
        )
        db.commit()


@pytest.fixture
def vehicle_factory(db, actor):
    created_ids: list[uuid.UUID] = []

    def make(**overrides) -> dict:
        _, headers = actor("STAFF")
        response = client.post(BASE + "/", json=_vehicle_payload(**overrides), headers=headers)
        assert response.status_code == 201, response.text
        body = response.json()
        created_ids.append(uuid.UUID(body["id"]))
        return body

    yield make

    db.rollback()
    if created_ids:
        db.query(Vehicle).filter(Vehicle.id.in_(created_ids)).delete(
            synchronize_session=False
        )
        db.commit()


def test_get_vehicles_requires_authentication():
    response = client.get(BASE + "/")
    assert response.status_code == 401, response.text
    assert response.headers.get("WWW-Authenticate") == "Bearer"

    invalid = client.get(
        BASE + "/", headers={"Authorization": "Bearer not-a-token"}
    )
    assert invalid.status_code == 401, invalid.text


def test_get_vehicles_allows_admin_and_staff(actor):
    _, staff_headers = actor("STAFF")
    _, admin_headers = actor("ADMIN")

    for headers in (staff_headers, admin_headers):
        response = client.get(BASE + "/", headers=headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert "items" in data
        assert "total" in data


def test_get_vehicles_forbidden_for_driver_and_customer(actor):
    _, driver_headers = actor("DRIVER")
    _, customer_headers = actor("CUSTOMER")

    for headers in (driver_headers, customer_headers):
        response = client.get(BASE + "/", headers=headers)
        assert response.status_code == 403, response.text
        assert response.json()["detail"] == "Insufficient permissions"


def test_vehicle_detail_and_write_role_enforcement(actor, vehicle_factory):
    created = vehicle_factory()
    vehicle_id = created["id"]
    _, staff_headers = actor("STAFF")
    _, admin_headers = actor("ADMIN")
    _, driver_headers = actor("DRIVER")
    _, customer_headers = actor("CUSTOMER")

    detail = client.get(f"{BASE}/{vehicle_id}", headers=staff_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == vehicle_id

    assert (
        client.get(f"{BASE}/{vehicle_id}", headers=customer_headers).status_code
        == 403
    )

    for headers in (driver_headers, customer_headers):
        denied = client.post(
            BASE + "/", json=_vehicle_payload(), headers=headers
        )
        assert denied.status_code == 403, denied.text

    assert (
        client.post(BASE + "/", json=_vehicle_payload()).status_code == 401
    )

    update = {"seat_capacity": 45, "brand": "Updated"}
    denied_update = client.put(
        f"{BASE}/{vehicle_id}", json=update, headers=customer_headers
    )
    assert denied_update.status_code == 403, denied_update.text

    allowed_update = client.put(
        f"{BASE}/{vehicle_id}", json=update, headers=admin_headers
    )
    assert allowed_update.status_code == 200, allowed_update.text
    assert allowed_update.json()["seat_capacity"] == 45
    assert allowed_update.json()["brand"] == "Updated"

    denied_status = client.patch(
        f"{BASE}/{vehicle_id}/status",
        json={"status": "MAINTENANCE"},
        headers=driver_headers,
    )
    assert denied_status.status_code == 403, denied_status.text

    allowed_status = client.patch(
        f"{BASE}/{vehicle_id}/status",
        json={"status": "MAINTENANCE"},
        headers=staff_headers,
    )
    assert allowed_status.status_code == 200, allowed_status.text
    assert allowed_status.json()["status"] == "MAINTENANCE"

    invalid_status = client.patch(
        f"{BASE}/{vehicle_id}/status",
        json={"status": "FLYING"},
        headers=staff_headers,
    )
    assert invalid_status.status_code == 400, invalid_status.text


def test_invalid_and_missing_vehicle_ids_require_auth_first(actor):
    _, staff_headers = actor("STAFF")
    missing = uuid.uuid4()

    invalid = client.get(f"{BASE}/not-a-uuid", headers=staff_headers)
    assert invalid.status_code == 422, invalid.text

    assert (
        client.get(f"{BASE}/{missing}", headers=staff_headers).status_code == 404
    )
    assert client.get(f"{BASE}/{missing}").status_code == 401


def test_forged_role_claim_cannot_grant_vehicle_access(actor):
    customer, _ = actor("CUSTOMER")
    now = datetime.now(timezone.utc)
    forged = jwt.encode(
        {
            "sub": str(customer.id),
            "role": "ADMIN",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )

    response = client.get(
        BASE + "/", headers={"Authorization": f"Bearer {forged}"}
    )
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Insufficient permissions"


# ---------------------------------------------------------------------------
# TASK 18 BUG-04: duplicate license plate is a 409 conflict, never a 400/500.
# ---------------------------------------------------------------------------


def _cleanup_plate(db: Session, plate: str) -> None:
    db.rollback()
    db.query(Vehicle).filter(Vehicle.license_plate == plate.upper()).delete(
        synchronize_session=False
    )
    db.commit()


def test_duplicate_license_plate_returns_409(db, actor, vehicle_factory):
    _, headers = actor("STAFF")
    first = vehicle_factory()
    plate = first["license_plate"]

    for variant in (plate, plate.lower(), f"  {plate}  "):
        duplicate = client.post(
            BASE + "/", json=_vehicle_payload(license_plate=variant), headers=headers
        )
        assert duplicate.status_code == 409, (variant, duplicate.text)
        assert duplicate.json()["detail"] == "License plate already exists"
    assert db.query(Vehicle).filter(Vehicle.license_plate == plate).count() == 1

    # Updating a vehicle while keeping its own plate is not a conflict.
    same = client.put(
        f"{BASE}/{first['id']}", json={"license_plate": plate, "brand": "Kept"}, headers=headers
    )
    assert same.status_code == 200, same.text
    assert same.json()["brand"] == "Kept"

    # Moving another vehicle onto that plate is.
    second = vehicle_factory()
    taken = client.put(
        f"{BASE}/{second['id']}", json={"license_plate": plate}, headers=headers
    )
    assert taken.status_code == 409, taken.text
    db.expire_all()
    assert db.get(Vehicle, uuid.UUID(second["id"])).license_plate == second["license_plate"]


def test_unique_index_is_the_final_guard(db, actor, vehicle_factory, monkeypatch):
    """If the pre-check is bypassed (as in a race), the database unique index
    still rejects the row and the API answers 409 instead of 500."""
    from app.services import vehicle as vehicle_module

    _, headers = actor("ADMIN")
    first = vehicle_factory()
    monkeypatch.setattr(vehicle_module.vehicle_repo, "get_by_plate", lambda db, plate: None)

    created = client.post(
        BASE + "/", json=_vehicle_payload(license_plate=first["license_plate"]), headers=headers
    )
    assert created.status_code == 409, created.text

    second = vehicle_factory()
    updated = client.put(
        f"{BASE}/{second['id']}", json={"license_plate": first["license_plate"]}, headers=headers
    )
    assert updated.status_code == 409, updated.text
    assert (
        db.query(Vehicle).filter(Vehicle.license_plate == first["license_plate"]).count() == 1
    )


def test_concurrent_creation_with_the_same_plate(db, actor):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    _, headers = actor("STAFF")
    plate = f"PYC{_token()[:7]}"
    barrier = Barrier(2)

    def create():
        barrier.wait()
        return client.post(BASE + "/", json=_vehicle_payload(license_plate=plate), headers=headers)

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: create(), range(2)))
        assert sorted(r.status_code for r in responses) == [201, 409], [r.text for r in responses]
        db.expire_all()
        assert db.query(Vehicle).filter(Vehicle.license_plate == plate).count() == 1
    finally:
        _cleanup_plate(db, plate)
