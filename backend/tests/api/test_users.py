"""User management API (TASK 19, D-14: ADMIN creates staff/driver accounts)."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import SessionLocal
from app.main import app
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/users"
PASSWORD = "Pytest-Users-Passw0rd"
DOMAIN = "pytest-users.example.com"


def _headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id, user.role)}"}


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def make_user(db: Session):
    created: list[uuid.UUID] = []

    def _make(role: str = "STAFF", is_active: bool = True, **extra) -> User:
        token = uuid.uuid4().hex[:10]
        user = User(
            id=uuid.uuid4(),
            full_name=extra.get("full_name", f"Pytest User {token}"),
            email=extra.get("email", f"u.{token}@{DOMAIN}"),
            phone=extra.get("phone"),
            password_hash=hash_password(PASSWORD, rounds=4),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created.append(user.id)
        return user

    yield _make

    db.rollback()
    # Users created through the API carry the pytest domain.
    api_ids = [r[0] for r in db.query(User.id).filter(User.email.like(f"%@{DOMAIN}")).all()]
    ids = list(set(created) | set(api_ids))
    db.query(Driver).filter(Driver.user_id.in_(ids)).delete(synchronize_session=False)
    # A role change to CUSTOMER creates a Customer profile (TASK 21).
    db.query(Customer).filter(Customer.user_id.in_(ids)).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
    db.commit()


def _payload(**overrides) -> dict:
    token = uuid.uuid4().hex[:10]
    data = {
        "full_name": f"New Staff {token}",
        "email": f"New.{token}@{DOMAIN.upper()}",
        # Account phones are unique (TASK 21): one per generated account.
        "phone": f"09{uuid.uuid4().int % 10**8:08d}",
        "role": "STAFF",
        "password": PASSWORD,
    }
    data.update(overrides)
    return data


def test_only_admin_can_use_user_management(make_user):
    target = make_user("STAFF")
    urls = [
        ("get", BASE, None),
        ("get", f"{BASE}/{target.id}", None),
        ("post", BASE, _payload()),
        ("put", f"{BASE}/{target.id}", {"full_name": "X"}),
        ("patch", f"{BASE}/{target.id}/status", {"is_active": False}),
    ]
    for method, url, body in urls:
        assert getattr(client, method)(url, **({"json": body} if body else {})).status_code == 401
        bad = {"Authorization": "Bearer not-a-token"}
        assert getattr(client, method)(url, headers=bad, **({"json": body} if body else {})).status_code == 401
    for role in ("STAFF", "DRIVER", "CUSTOMER"):
        headers = _headers(make_user(role))
        for method, url, body in urls:
            response = getattr(client, method)(url, headers=headers, **({"json": body} if body else {}))
            assert response.status_code == 403, (role, method, url, response.text)


def test_admin_creates_staff_and_driver_accounts(make_user, db):
    admin = make_user("ADMIN")
    for role in ("STAFF", "DRIVER", "ADMIN"):
        payload = _payload(role=role.lower())
        response = client.post(BASE, json=payload, headers=_headers(admin))
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["role"] == role
        assert body["email"] == payload["email"].lower()
        assert body["is_active"] is True
        assert "password" not in body and "password_hash" not in body
        stored = db.get(User, uuid.UUID(body["id"]))
        db.refresh(stored)
        assert stored.password_hash != PASSWORD
        assert verify_password(PASSWORD, stored.password_hash)
        login = client.post(
            "/api/v1/auth/login", json={"email": payload["email"], "password": PASSWORD}
        )
        assert login.status_code == 200, login.text


def test_create_validation_and_duplicates(make_user):
    admin = make_user("ADMIN")
    headers = _headers(admin)
    existing = make_user("STAFF")

    dup = client.post(BASE, json=_payload(email=existing.email.upper()), headers=headers)
    assert dup.status_code == 409, dup.text
    assert dup.json()["detail"] == "Email already exists"

    for bad in (
        {"role": "CUSTOMER"},
        {"role": "SUPERADMIN"},
        {"password": "short"},
        {"password": "        "},
        {"password": "x" * 73},
        {"email": "not-an-email"},
        {"phone": "12345"},
        {"full_name": "   "},
    ):
        response = client.post(BASE, json=_payload(**bad), headers=headers)
        assert response.status_code == 422, (bad, response.text)


def test_list_search_filter_and_pagination(make_user):
    admin = make_user("ADMIN")
    token = uuid.uuid4().hex[:8]
    make_user("STAFF", full_name=f"Filter {token} One")
    make_user("DRIVER", full_name=f"Filter {token} Two")
    make_user("STAFF", is_active=False, full_name=f"Filter {token} Three")
    headers = _headers(admin)

    all_rows = client.get(BASE, params={"search": token}, headers=headers).json()
    assert all_rows["total"] == 3
    staff = client.get(BASE, params={"search": token, "role": "staff"}, headers=headers).json()
    assert staff["total"] == 2 and {u["role"] for u in staff["items"]} == {"STAFF"}
    inactive = client.get(
        BASE, params={"search": token, "is_active": "false"}, headers=headers
    ).json()
    assert inactive["total"] == 1 and inactive["items"][0]["is_active"] is False
    page = client.get(BASE, params={"search": token, "limit": 2, "skip": 2}, headers=headers).json()
    assert page["total"] == 3 and len(page["items"]) == 1
    assert client.get(BASE, params={"role": "BOSS"}, headers=headers).status_code == 422
    assert client.get(BASE, params={"limit": 0}, headers=headers).status_code == 422
    assert client.get(f"{BASE}/{uuid.uuid4()}", headers=headers).status_code == 404


def test_update_profile_fields(make_user):
    admin = make_user("ADMIN")
    target = make_user("STAFF", phone="0911111111")
    other = make_user("STAFF")
    headers = _headers(admin)

    response = client.put(
        f"{BASE}/{target.id}",
        json={"full_name": "  Renamed   Staff ", "phone": None},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["full_name"] == "Renamed Staff"
    assert response.json()["phone"] is None

    for field in ("full_name", "email", "role"):
        response = client.put(f"{BASE}/{target.id}", json={field: None}, headers=headers)
        assert response.status_code == 422, (field, response.text)

    dup = client.put(f"{BASE}/{target.id}", json={"email": other.email.upper()}, headers=headers)
    assert dup.status_code == 409, dup.text
    same = client.put(f"{BASE}/{target.id}", json={"email": target.email}, headers=headers)
    assert same.status_code == 200, same.text
    assert client.put(f"{BASE}/{uuid.uuid4()}", json={"full_name": "x"}, headers=headers).status_code == 404


def test_role_changes_and_guards(make_user, db):
    admin = make_user("ADMIN")
    headers = _headers(admin)

    staff = make_user("STAFF")
    # TASK 21: a role change needs a reason.
    no_reason = client.put(f"{BASE}/{staff.id}", json={"role": "DRIVER"}, headers=headers)
    assert no_reason.status_code == 422, no_reason.text
    promoted = client.put(
        f"{BASE}/{staff.id}", json={"role": "DRIVER", "role_change_reason": "Chuyển sang lái xe"}, headers=headers
    )
    assert promoted.status_code == 200 and promoted.json()["role"] == "DRIVER"

    # TASK 21 (owner decision): a DRIVER with a profile and no unfinished trip
    # may leave the role; the profile is kept and set INACTIVE.
    driver_user = make_user("DRIVER")
    profile = client.post(
        "/api/v1/drivers",
        json={
            "user_id": str(driver_user.id),
            "license_number": f"PYU{uuid.uuid4().hex[:8].upper()}",
            "license_class": "D",
            "license_expiry": "2030-01-01",
        },
        headers=headers,
    )
    assert profile.status_code == 201, profile.text
    moved = client.put(
        f"{BASE}/{driver_user.id}", json={"role": "STAFF", "role_change_reason": "Chuyển sang điều phối"}, headers=headers
    )
    assert moved.status_code == 200, moved.text
    assert client.get(f"{BASE}/{driver_user.id}", headers=headers).json()["driver_id"] == profile.json()["id"]
    kept = db.get(Driver, uuid.UUID(profile.json()["id"]))
    db.refresh(kept)
    assert kept.status == "INACTIVE"

    own = client.put(
        f"{BASE}/{admin.id}", json={"role": "STAFF", "role_change_reason": "Tự hạ quyền"}, headers=headers
    )
    assert own.status_code == 409, own.text
    db.refresh(admin)
    assert admin.role == "ADMIN"


def test_promoted_role_takes_effect_immediately(make_user):
    admin = make_user("ADMIN")
    staff = make_user("STAFF")
    staff_headers = _headers(staff)
    assert client.get(BASE, headers=staff_headers).status_code == 403
    reason = {"role_change_reason": "Kiểm thử đổi vai trò"}
    client.put(f"{BASE}/{staff.id}", json={"role": "ADMIN", **reason}, headers=_headers(admin))
    # The role is re-read from the database; the old token now carries ADMIN rights.
    assert client.get(BASE, headers=staff_headers).status_code == 200
    client.put(f"{BASE}/{staff.id}", json={"role": "STAFF", **reason}, headers=_headers(admin))
    assert client.get(BASE, headers=staff_headers).status_code == 403


def test_activate_and_deactivate(make_user):
    admin = make_user("ADMIN")
    headers = _headers(admin)
    staff = make_user("STAFF")

    off = client.patch(f"{BASE}/{staff.id}/status", json={"is_active": False}, headers=headers)
    assert off.status_code == 200 and off.json()["is_active"] is False
    login = client.post("/api/v1/auth/login", json={"email": staff.email, "password": PASSWORD})
    assert login.status_code == 403
    assert client.get("/api/v1/auth/me", headers=_headers(staff)).status_code == 403

    on = client.patch(f"{BASE}/{staff.id}/status", json={"is_active": True}, headers=headers)
    assert on.status_code == 200 and on.json()["is_active"] is True
    login = client.post("/api/v1/auth/login", json={"email": staff.email, "password": PASSWORD})
    assert login.status_code == 200

    self_off = client.patch(f"{BASE}/{admin.id}/status", json={"is_active": False}, headers=headers)
    assert self_off.status_code == 409, self_off.text
    assert client.patch(f"{BASE}/{staff.id}/status", json={}, headers=headers).status_code == 422


def test_two_admins_cannot_deactivate_each_other_at_once(make_user, db):
    """Row locks keep at least one active ADMIN when two admins race."""
    first = make_user("ADMIN")
    second = make_user("ADMIN")
    others = (
        db.query(User)
        .filter(User.role == "ADMIN", User.is_active.is_(True), User.id.notin_([first.id, second.id]))
        .count()
    )
    if others:
        pytest.skip("other active admins exist in the test database")
    barrier = Barrier(2)

    def deactivate(pair):
        actor, target = pair
        barrier.wait(timeout=20)
        with TestClient(app) as thread_client:
            return thread_client.patch(
                f"{BASE}/{target.id}/status",
                json={"is_active": False},
                headers=_headers(actor),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        codes = list(executor.map(deactivate, [(first, second), (second, first)]))

    db.expire_all()
    active = db.query(User).filter(User.id.in_([first.id, second.id]), User.is_active.is_(True)).count()
    assert active == 1, codes
    assert sorted(codes) in ([200, 403], [200, 409]), codes
