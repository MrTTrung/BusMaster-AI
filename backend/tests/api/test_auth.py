import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps.auth import require_roles
from app.core.config import settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.session import SessionLocal
from app.main import app
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/auth"
TEST_PASSWORD = "Pytest-Passw0rd-123"

# Small isolated app used only to exercise the reusable role dependency.
protected_app = FastAPI()


@protected_app.get("/admin-only")
def admin_only(current_user: User = Depends(require_roles("ADMIN"))):
    return {"role": current_user.role}


protected_client = TestClient(protected_app)


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def make_user(db: Session):
    created_ids: list[uuid.UUID] = []

    def _make(
        role: str = "CUSTOMER",
        password: str = TEST_PASSWORD,
        is_active: bool = True,
        email: str | None = None,
    ) -> User:
        token = uuid.uuid4().hex[:10]
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Auth {token}",
            email=email or f"pytest.auth.{token.lower()}@example.com",
            phone=f"09{uuid.uuid4().int % 100_000_000:08d}",
            password_hash=hash_password(password, rounds=4),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        created_ids.append(user.id)
        return user

    yield _make

    db.rollback()
    if created_ids:
        db.query(User).filter(User.id.in_(created_ids)).delete(
            synchronize_session=False
        )
        db.commit()


def _login(email: str, password: str = TEST_PASSWORD, **extra):
    return client.post(
        f"{BASE}/login", json={"email": email, "password": password, **extra}
    )


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _forge_token(user_id: uuid.UUID, role: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )


def test_password_hash_roundtrip():
    hashed = hash_password(TEST_PASSWORD, rounds=4)
    assert hashed != TEST_PASSWORD
    assert verify_password(TEST_PASSWORD, hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password(TEST_PASSWORD, "not-a-hash") is False


def test_login_success_and_me(make_user):
    user = make_user(role="STAFF")

    response = _login(user.email)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] > 0
    assert body["user"]["id"] == str(user.id)
    assert body["user"]["role"] == "STAFF"
    assert body["user"]["email"] == user.email
    assert "password_hash" not in body["user"]
    assert "password" not in body["user"]

    me = client.get(f"{BASE}/me", headers=_auth_header(body["access_token"]))
    assert me.status_code == 200, me.text
    assert me.json()["id"] == str(user.id)
    assert me.json()["role"] == "STAFF"
    assert "password_hash" not in me.json()


def test_login_is_case_insensitive_for_email(make_user):
    user = make_user(role="CUSTOMER")
    response = _login(user.email.upper())
    assert response.status_code == 200, response.text
    assert response.json()["user"]["id"] == str(user.id)


def test_login_wrong_password(make_user):
    user = make_user()
    response = _login(user.email, password="definitely-wrong")
    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "Incorrect email or password"
    assert response.headers.get("WWW-Authenticate") == "Bearer"


def test_login_unknown_email():
    response = _login(f"missing.{uuid.uuid4().hex[:8]}@example.com")
    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_inactive_account(make_user):
    user = make_user(is_active=False)
    response = _login(user.email)
    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Account is inactive"


def test_login_validation(make_user):
    user = make_user()

    missing_password = client.post(f"{BASE}/login", json={"email": user.email})
    assert missing_password.status_code == 422

    missing_email = client.post(f"{BASE}/login", json={"password": TEST_PASSWORD})
    assert missing_email.status_code == 422

    invalid_email = _login("not-an-email")
    assert invalid_email.status_code == 422

    # A client cannot add a role to the login payload.
    role_escalation = _login(user.email, role="ADMIN")
    assert role_escalation.status_code == 422


def test_me_without_or_with_invalid_token():
    missing = client.get(f"{BASE}/me")
    assert missing.status_code == 401, missing.text
    assert missing.headers.get("WWW-Authenticate") == "Bearer"

    invalid = client.get(f"{BASE}/me", headers=_auth_header("not-a-token"))
    assert invalid.status_code == 401

    wrong_signature = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "ADMIN",
            "type": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "wrong-secret",
        algorithm=ALGORITHM,
    )
    assert (
        client.get(f"{BASE}/me", headers=_auth_header(wrong_signature)).status_code
        == 401
    )


def test_me_with_expired_token(make_user):
    user = make_user()
    token = create_access_token(user.id, user.role, expires_minutes=-1)
    response = client.get(f"{BASE}/me", headers=_auth_header(token))
    assert response.status_code == 401, response.text


def test_me_with_wrong_token_type(make_user):
    user = make_user()
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "role": user.role,
            "type": "refresh",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get(f"{BASE}/me", headers=_auth_header(token)).status_code == 401


def test_me_with_token_for_missing_user(make_user):
    user = make_user()
    token = create_access_token(uuid.uuid4(), "ADMIN")
    assert client.get(f"{BASE}/me", headers=_auth_header(token)).status_code == 401
    assert user.id is not None


def test_role_dependency_returns_401_and_403(make_user):
    admin = make_user(role="ADMIN")
    staff = make_user(role="STAFF")

    assert protected_client.get("/admin-only").status_code == 401

    staff_token = create_access_token(staff.id, staff.role)
    denied = protected_client.get(
        "/admin-only", headers=_auth_header(staff_token)
    )
    assert denied.status_code == 403, denied.text
    assert denied.json()["detail"] == "Insufficient permissions"

    admin_token = create_access_token(admin.id, admin.role)
    allowed = protected_client.get(
        "/admin-only", headers=_auth_header(admin_token)
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["role"] == "ADMIN"


def test_role_claim_cannot_elevate_a_user(make_user):
    staff = make_user(role="STAFF")

    forged = _forge_token(staff.id, "ADMIN")
    me = client.get(f"{BASE}/me", headers=_auth_header(forged))
    assert me.status_code == 200, me.text
    # The response uses the role stored in PostgreSQL, not the token claim.
    assert me.json()["role"] == "STAFF"

    denied = protected_client.get("/admin-only", headers=_auth_header(forged))
    assert denied.status_code == 403, denied.text


def test_failed_logins_are_throttled(make_user):
    """TASK 19: after LOGIN_MAX_FAILURES failures the pair gets 429."""
    user = make_user(role="STAFF")
    limit = settings.LOGIN_MAX_FAILURES
    assert limit > 0
    for _ in range(limit):
        assert _login(user.email, password="definitely-wrong").status_code == 401

    blocked = _login(user.email)  # correct password, still refused
    assert blocked.status_code == 429, blocked.text
    assert int(blocked.headers["Retry-After"]) >= 1
    assert "password" not in blocked.text.lower()
    assert _login(user.email.upper(), password="definitely-wrong").status_code == 429

    # Another account from the same client is not affected.
    other = make_user(role="CUSTOMER")
    assert _login(other.email).status_code == 200


def test_successful_login_resets_the_counter(make_user):
    user = make_user(role="STAFF")
    for _ in range(settings.LOGIN_MAX_FAILURES - 1):
        assert _login(user.email, password="definitely-wrong").status_code == 401
    assert _login(user.email).status_code == 200
    for _ in range(settings.LOGIN_MAX_FAILURES - 1):
        assert _login(user.email, password="definitely-wrong").status_code == 401
    assert _login(user.email).status_code == 200


def test_inactive_account_attempts_are_not_counted_as_failures(make_user):
    user = make_user(is_active=False)
    for _ in range(settings.LOGIN_MAX_FAILURES + 2):
        assert _login(user.email).status_code == 403
