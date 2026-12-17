import uuid
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models.driver import Driver
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/drivers"


def _token() -> str:
    return uuid.uuid4().hex[:10].upper()


def _new_user(
    db: Session, full_name: str | None = None, role: str = "DRIVER"
) -> User:
    token = _token()
    phone = f"09{uuid.uuid4().int % 100_000_000:08d}"
    user = User(
        id=uuid.uuid4(),
        full_name=full_name or f"Pytest Driver {token}",
        email=f"pytest.{token.lower()}@example.com",
        phone=phone,
        password_hash="pytest-not-used",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _cleanup_user(db: Session, user_id: uuid.UUID) -> None:
    db.rollback()
    db.query(Driver).filter(Driver.user_id == user_id).delete(synchronize_session=False)
    db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
    db.commit()


def _auth(user: User) -> dict:
    return {
        "Authorization": f"Bearer {create_access_token(user.id, user.role)}"
    }


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def driver_user(db):
    user = _new_user(db)
    try:
        yield user
    finally:
        _cleanup_user(db, user.id)


@pytest.fixture
def auth(db):
    created_ids: list[uuid.UUID] = []

    def make(role: str) -> tuple[User, dict]:
        user = _new_user(db, role=role)
        created_ids.append(user.id)
        return user, _auth(user)

    yield make

    for user_id in created_ids:
        _cleanup_user(db, user_id)


def _driver_payload(user: User, **overrides) -> dict:
    payload = {
        "user_id": str(user.id),
        "license_number": f"PY{uuid.uuid4().hex[:10].upper()}",
        "license_class": "D",
        "license_expiry": str(date.today() + timedelta(days=365)),
        "status": "ACTIVE",
        "phone": user.phone,
    }
    payload.update(overrides)
    return payload


def _driver_payload_for_user_id(user_id: uuid.UUID) -> dict:
    return {
        "user_id": str(user_id),
        "license_number": f"PY{uuid.uuid4().hex[:10].upper()}",
        "license_class": "D",
        "license_expiry": str(date.today() + timedelta(days=365)),
    }


def _create_driver(user: User, headers: dict, **overrides):
    response = client.post(
        BASE, json=_driver_payload(user, **overrides), headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_get_drivers_requires_auth_and_internal_role(auth):
    for path in (BASE, BASE + "/"):
        missing = client.get(path)
        assert missing.status_code == 401, missing.text
        assert missing.headers.get("WWW-Authenticate") == "Bearer"

    invalid = client.get(
        BASE, headers={"Authorization": "Bearer not-a-token"}
    )
    assert invalid.status_code == 401, invalid.text

    _, staff_headers = auth("STAFF")
    _, admin_headers = auth("ADMIN")
    for headers in (staff_headers, admin_headers):
        response = client.get(BASE, headers=headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "skip" in data
        assert "limit" in data

    _, driver_headers = auth("DRIVER")
    _, customer_headers = auth("CUSTOMER")
    for headers in (driver_headers, customer_headers):
        denied = client.get(BASE, headers=headers)
        assert denied.status_code == 403, denied.text
        assert denied.json()["detail"] == "Insufficient permissions"


def test_create_driver_requires_admin(driver_user, auth):
    _, admin_headers = auth("ADMIN")
    _, staff_headers = auth("STAFF")
    _, driver_headers = auth("DRIVER")
    _, customer_headers = auth("CUSTOMER")

    payload = _driver_payload(driver_user)
    assert client.post(BASE, json=payload).status_code == 401

    for headers in (staff_headers, driver_headers, customer_headers):
        denied = client.post(BASE, json=payload, headers=headers)
        assert denied.status_code == 403, denied.text

    created = client.post(BASE, json=payload, headers=admin_headers)
    assert created.status_code == 201, created.text
    assert created.json()["user_id"] == str(driver_user.id)


def test_create_get_update_and_status(driver_user, db, auth):
    _, admin_headers = auth("ADMIN")
    _, staff_headers = auth("STAFF")

    license_number = f"PY{uuid.uuid4().hex[:10].upper()}"
    created = _create_driver(
        driver_user,
        admin_headers,
        license_number=license_number,
        phone="0912 345 678",
    )

    assert created["user_id"] == str(driver_user.id)
    assert created["full_name"] == driver_user.full_name
    assert created["phone"] == "0912345678"
    assert created["license_number"] == license_number
    assert created["status"] == "ACTIVE"

    driver_id = created["id"]

    db.expire_all()
    stored = db.query(Driver).filter(Driver.id == uuid.UUID(driver_id)).one()
    assert stored.license_number == license_number
    stored_user = db.get(User, driver_user.id)
    assert stored_user.phone == "0912345678"

    detail = client.get(f"{BASE}/{driver_id}", headers=staff_headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == driver_id

    update = {
        "license_class": "E",
        "license_expiry": str(date.today() + timedelta(days=730)),
        "phone": "+84 988 765 432",
    }
    updated = client.put(
        f"{BASE}/{driver_id}", json=update, headers=staff_headers
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["license_class"] == "E"
    assert body["phone"] == "+84988765432"

    db.expire_all()
    assert db.get(User, driver_user.id).phone == "+84988765432"

    # Arbitrary status is accepted because the business has not finalized
    # driver status values or transitions (DATABASE.md A9).
    status_response = client.patch(
        f"{BASE}/{driver_id}/status",
        json={"status": "CUSTOM_STATUS"},
        headers=staff_headers,
    )
    assert status_response.status_code == 200, status_response.text
    assert status_response.json()["status"] == "CUSTOM_STATUS"


def test_driver_and_customer_cannot_manage_driver_profiles(driver_user, auth):
    _, admin_headers = auth("ADMIN")
    _, driver_headers = auth("DRIVER")
    _, customer_headers = auth("CUSTOMER")
    created = _create_driver(driver_user, admin_headers)

    for headers in (driver_headers, customer_headers):
        assert (
            client.get(f"{BASE}/{created['id']}", headers=headers).status_code
            == 403
        )
        assert (
            client.put(
                f"{BASE}/{created['id']}",
                json={"license_class": "E"},
                headers=headers,
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"{BASE}/{created['id']}/status",
                json={"status": "ACTIVE"},
                headers=headers,
            ).status_code
            == 403
        )


def test_forged_role_claim_cannot_access_driver_admin_functions(auth):
    driver, _ = auth("DRIVER")
    now = datetime.now(timezone.utc)
    forged = jwt.encode(
        {
            "sub": str(driver.id),
            "role": "ADMIN",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    headers = {"Authorization": f"Bearer {forged}"}

    assert client.get(BASE, headers=headers).status_code == 403
    assert (
        client.post(
            BASE, json=_driver_payload_for_user_id(uuid.uuid4()), headers=headers
        ).status_code
        == 403
    )


def test_duplicate_license_conflict(driver_user, db, auth):
    _, admin_headers = auth("ADMIN")
    first = _create_driver(driver_user, admin_headers)
    other_user = _new_user(db)
    try:
        response = client.post(
            BASE,
            json=_driver_payload(
                other_user, license_number=first["license_number"]
            ),
            headers=admin_headers,
        )
        assert response.status_code == 409, response.text
        assert "License number" in response.json()["detail"]
    finally:
        _cleanup_user(db, other_user.id)


def test_duplicate_user_conflict(driver_user, auth):
    _, admin_headers = auth("ADMIN")
    _create_driver(driver_user, admin_headers)
    response = client.post(
        BASE, json=_driver_payload(driver_user), headers=admin_headers
    )
    assert response.status_code == 409, response.text
    assert "already exists for this user" in response.json()["detail"]


def test_create_with_unknown_user_returns_404(auth):
    _, admin_headers = auth("ADMIN")
    response = client.post(
        BASE,
        json=_driver_payload_for_user_id(uuid.uuid4()),
        headers=admin_headers,
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "User not found"


@pytest.mark.parametrize(
    "phone",
    ["12345", "090123456", "090123456789", "abc", "+8412345678"],
)
def test_invalid_phone_rejected(driver_user, auth, phone):
    _, admin_headers = auth("ADMIN")
    response = client.post(
        BASE,
        json=_driver_payload(driver_user, phone=phone),
        headers=admin_headers,
    )
    assert response.status_code == 422, response.text


def test_required_fields_and_status_validation(driver_user, auth):
    _, admin_headers = auth("ADMIN")

    missing_license = _driver_payload(driver_user)
    missing_license.pop("license_number")
    assert (
        client.post(BASE, json=missing_license, headers=admin_headers).status_code
        == 422
    )

    missing_class = _driver_payload(driver_user, license_class="   ")
    assert (
        client.post(BASE, json=missing_class, headers=admin_headers).status_code
        == 422
    )

    missing_user = _driver_payload(driver_user)
    missing_user.pop("user_id")
    assert (
        client.post(BASE, json=missing_user, headers=admin_headers).status_code
        == 422
    )

    empty_status = _driver_payload(driver_user, status="   ")
    assert (
        client.post(BASE, json=empty_status, headers=admin_headers).status_code
        == 422
    )

    long_status = _driver_payload(driver_user, status="X" * 21)
    assert (
        client.post(BASE, json=long_status, headers=admin_headers).status_code
        == 422
    )


def test_invalid_and_missing_ids(auth):
    _, staff_headers = auth("STAFF")

    invalid_uuid = client.get(f"{BASE}/not-a-uuid", headers=staff_headers)
    assert invalid_uuid.status_code == 422, invalid_uuid.text

    missing_id = uuid.uuid4()
    assert (
        client.get(f"{BASE}/{missing_id}", headers=staff_headers).status_code
        == 404
    )
    assert (
        client.put(
            f"{BASE}/{missing_id}",
            json={"license_class": "E"},
            headers=staff_headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"{BASE}/{missing_id}/status",
            json={"status": "ACTIVE"},
            headers=staff_headers,
        ).status_code
        == 404
    )

    # Authentication is enforced before resource lookup.
    assert client.get(f"{BASE}/{missing_id}").status_code == 401
    assert (
        client.put(
            f"{BASE}/{missing_id}", json={"license_class": "E"}
        ).status_code
        == 401
    )
    assert (
        client.patch(
            f"{BASE}/{missing_id}/status", json={"status": "ACTIVE"}
        ).status_code
        == 401
    )


def test_expired_license_is_stored_for_profile(db, auth):
    _, admin_headers = auth("ADMIN")
    user = _new_user(db)
    try:
        created = _create_driver(
            user,
            admin_headers,
            license_expiry=str(date.today() - timedelta(days=1)),
        )
        assert created["license_expiry"] == str(date.today() - timedelta(days=1))
    finally:
        _cleanup_user(db, user.id)


def test_search_pagination_and_status_filter(db, auth):
    _, admin_headers = auth("ADMIN")
    _, staff_headers = auth("STAFF")
    token = _token()
    first_user = _new_user(db, full_name=f"Pytest {token} Alpha")
    second_user = _new_user(db, full_name=f"Pytest {token} Beta")
    try:
        first = _create_driver(
            first_user,
            admin_headers,
            license_number=f"PY{token}A",
            status="ACTIVE",
        )
        second = _create_driver(
            second_user,
            admin_headers,
            license_number=f"PY{token}B",
            status="ACTIVE",
        )

        by_license = client.get(
            BASE, params={"search": token}, headers=staff_headers
        )
        assert by_license.status_code == 200, by_license.text
        assert by_license.json()["total"] == 2

        by_name = client.get(
            BASE, params={"search": f"{token} Alpha"}, headers=staff_headers
        )
        assert by_name.status_code == 200, by_name.text
        assert by_name.json()["total"] == 1
        assert by_name.json()["items"][0]["id"] == first["id"]

        by_phone = client.get(
            BASE, params={"search": first_user.phone}, headers=staff_headers
        )
        assert by_phone.status_code == 200, by_phone.text
        phone_ids = {item["id"] for item in by_phone.json()["items"]}
        assert first["id"] in phone_ids

        page_one = client.get(
            BASE,
            params={"search": token, "skip": 0, "limit": 1},
            headers=staff_headers,
        )
        page_two = client.get(
            BASE,
            params={"search": token, "skip": 1, "limit": 1},
            headers=staff_headers,
        )
        assert page_one.status_code == page_two.status_code == 200
        assert page_one.json()["total"] == 2
        assert page_two.json()["total"] == 2
        assert len(page_one.json()["items"]) == 1
        assert len(page_two.json()["items"]) == 1
        assert page_one.json()["items"][0]["id"] != page_two.json()["items"][0]["id"]
        assert {page_one.json()["items"][0]["id"], page_two.json()["items"][0]["id"]} == {
            first["id"],
            second["id"],
        }

        filtered = client.get(
            BASE,
            params={"search": token, "status": "ACTIVE"},
            headers=staff_headers,
        )
        assert filtered.status_code == 200, filtered.text
        assert filtered.json()["total"] == 2
    finally:
        _cleanup_user(db, first_user.id)
        _cleanup_user(db, second_user.id)


@pytest.mark.parametrize("role", ["STAFF", "ADMIN", "CUSTOMER"])
def test_driver_profile_requires_driver_role(db, auth, role):
    """TASK 19 (approved): only a DRIVER account may own a driver profile."""
    _, admin_headers = auth("ADMIN")
    user = _new_user(db, role=role)
    try:
        response = client.post(
            BASE, json=_driver_payload(user), headers=admin_headers
        )
        assert response.status_code == 409, response.text
        assert response.json()["detail"] == (
            "Only a user with role DRIVER can be linked to a driver profile"
        )
        db.expire_all()
        assert db.query(Driver).filter(Driver.user_id == user.id).count() == 0
    finally:
        _cleanup_user(db, user.id)


def test_staff_cannot_create_driver_profile_for_staff_user(db, auth):
    _, staff_headers = auth("STAFF")
    user = _new_user(db, role="STAFF")
    try:
        response = client.post(
            BASE, json=_driver_payload(user), headers=staff_headers
        )
        assert response.status_code == 403, response.text
        db.expire_all()
        assert db.query(Driver).filter(Driver.user_id == user.id).count() == 0
    finally:
        _cleanup_user(db, user.id)


def test_driver_role_user_can_still_be_linked(driver_user, auth):
    _, admin_headers = auth("ADMIN")
    response = client.post(
        BASE, json=_driver_payload(driver_user), headers=admin_headers
    )
    assert response.status_code == 201, response.text
    assert response.json()["user_id"] == str(driver_user.id)
