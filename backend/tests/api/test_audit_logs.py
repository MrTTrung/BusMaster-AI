"""Audit trail (TASK 19, D-16 approved principle)."""

import uuid
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.audit_log import AuditLog
from app.models.driver import Driver
from app.models.user import User
from app.services import audit

client = TestClient(app)
PASSWORD = "Pytest-Audit-Passw0rd"
DOMAIN = "pytest-audit.example.com"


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
def make_user(db: Session, owner_db):
    def _make(role: str = "STAFF") -> User:
        token = uuid.uuid4().hex[:10]
        user = User(
            id=uuid.uuid4(),
            full_name=f"Pytest Audit {token}",
            email=f"a.{token}@{DOMAIN}",
            password_hash=hash_password(PASSWORD, rounds=4),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    yield _make

    db.rollback()
    ids = [r[0] for r in db.query(User.id).filter(User.email.like(f"%@{DOMAIN}")).all()]
    target_ids = [str(i) for i in ids]
    # Audit rows are append-only for the runtime role (RLS grants): the owner removes them.
    with owner_db.begin() as owner:
        owner.execute(text("DELETE FROM audit_logs WHERE target_id = ANY(:ids)"), {"ids": target_ids})
    db.query(Driver).filter(Driver.user_id.in_(ids)).delete(synchronize_session=False)
    db.query(User).filter(User.id.in_(ids)).delete(synchronize_session=False)
    db.commit()


def _owner_delete(owner_db, ids) -> None:
    """Audit rows are append-only for the runtime role: the owner removes them."""
    with owner_db.begin() as owner:
        owner.execute(text("DELETE FROM audit_logs WHERE id = ANY(:ids)"), {"ids": list(ids)})


def _logs(db: Session, **filters) -> list[AuditLog]:
    db.expire_all()
    stmt = select(AuditLog).filter_by(**filters).order_by(AuditLog.occurred_at)
    return list(db.scalars(stmt))


def test_audit_is_enabled_on_migrated_test_db():
    assert audit.is_enabled()


def test_user_create_is_audited_without_password(db, make_user):
    admin = make_user("ADMIN")
    email = f"created.{uuid.uuid4().hex[:8]}@{DOMAIN}"
    response = client.post(
        "/api/v1/users",
        json={"full_name": "Audit Target", "email": email, "role": "STAFF", "password": PASSWORD},
        headers=_headers(admin),
    )
    assert response.status_code == 201
    created_id = response.json()["id"]

    logs = _logs(db, action="user.create", target_id=created_id)
    assert len(logs) == 1
    log = logs[0]
    assert log.actor_user_id == admin.id
    assert log.actor_role == "ADMIN"
    assert log.target_type == "users"
    assert log.changes["after"]["email"] == email
    assert log.changes["after"]["role"] == "STAFF"
    text = str(log.changes)
    assert "password" not in text and PASSWORD not in text


def test_status_change_records_before_and_after(db, make_user):
    admin = make_user("ADMIN")
    target = make_user("STAFF")
    response = client.patch(
        f"/api/v1/users/{target.id}/status", json={"is_active": False}, headers=_headers(admin)
    )
    assert response.status_code == 200
    logs = _logs(db, action="user.deactivate", target_id=str(target.id))
    assert len(logs) == 1
    assert logs[0].changes == {"before": {"is_active": True}, "after": {"is_active": False}}


def test_rejected_change_writes_no_audit_row(db, make_user):
    admin = make_user("ADMIN")
    response = client.patch(
        f"/api/v1/users/{admin.id}/status", json={"is_active": False}, headers=_headers(admin)
    )
    assert response.status_code == 409
    assert _logs(db, target_id=str(admin.id), action="user.deactivate") == []


def test_rollback_discards_staged_events(db, make_user):
    actor = make_user("ADMIN")
    target = make_user("STAFF")
    audit.stage(db, actor, "test.rolled_back", target=target)
    db.rollback()
    db.commit()
    assert _logs(db, action="test.rolled_back") == []


def test_audit_row_commits_with_the_change(db, make_user):
    actor = make_user("ADMIN")
    target = make_user("STAFF")
    target.full_name = "Renamed In Same Transaction"
    audit.stage(db, actor, "test.atomic", target=target, after={"full_name": target.full_name})
    db.commit()
    logs = _logs(db, action="test.atomic", target_id=str(target.id))
    assert len(logs) == 1
    # Removed by make_user's owner clean-up (target is one of its users).


def test_driver_create_is_audited(db, make_user, owner_db):
    admin = make_user("ADMIN")
    driver_user = make_user("DRIVER")
    response = client.post(
        "/api/v1/drivers",
        json={
            "user_id": str(driver_user.id),
            "license_number": f"PY{uuid.uuid4().hex[:10].upper()}",
            "license_class": "D",
            "license_expiry": str(date.today() + timedelta(days=365)),
        },
        headers=_headers(admin),
    )
    assert response.status_code == 201, response.text
    driver_id = response.json()["id"]
    logs = _logs(db, action="driver.create", target_id=driver_id)
    assert len(logs) == 1
    assert logs[0].target_type == "drivers"
    assert logs[0].changes["after"]["user_id"] == str(driver_user.id)
    _owner_delete(owner_db, [logs[0].id])


def test_failed_login_audits_account_but_not_typed_email(db, make_user, owner_db):
    user = make_user("STAFF")
    response = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "wrong-password-1"}
    )
    assert response.status_code == 401
    logs = _logs(db, action="auth.login_failed", target_id=str(user.id))
    assert len(logs) == 1
    assert logs[0].actor_user_id is None
    assert logs[0].changes == {"known_account": True}

    unknown = f"nobody.{uuid.uuid4().hex[:8]}@{DOMAIN}"
    response = client.post("/api/v1/auth/login", json={"email": unknown, "password": "wrong-pass-2"})
    assert response.status_code == 401
    rows = _logs(db, action="auth.login_failed")
    assert all(unknown not in str(r.changes) for r in rows)
    assert any(r.target_id is None and r.changes == {"known_account": False} for r in rows)
    _owner_delete(owner_db, [r.id for r in rows if r.target_id is None])


def test_successful_login_is_audited(db, make_user):
    user = make_user("STAFF")
    response = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert response.status_code == 200
    logs = _logs(db, action="auth.login_success", target_id=str(user.id))
    assert len(logs) == 1
    assert logs[0].actor_user_id == user.id


@pytest.mark.parametrize("role", ["STAFF", "DRIVER", "CUSTOMER"])
def test_only_admin_reads_audit_log(make_user, role):
    user = make_user(role)
    assert client.get("/api/v1/audit-logs", headers=_headers(user)).status_code == 403


def test_admin_lists_and_filters_audit_log(db, make_user):
    admin = make_user("ADMIN")
    target = make_user("STAFF")
    client.patch(f"/api/v1/users/{target.id}/status", json={"is_active": False}, headers=_headers(admin))
    response = client.get(
        "/api/v1/audit-logs",
        params={"target_type": "users", "target_id": str(target.id)},
        headers=_headers(admin),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["action"] == "user.deactivate"
    assert item["actor_name"] == admin.full_name

    assert client.get("/api/v1/audit-logs", headers={}).status_code == 401
    bad = client.get(
        "/api/v1/audit-logs",
        params={"occurred_from": "2026-02-01T00:00:00Z", "occurred_to": "2026-01-01T00:00:00Z"},
        headers=_headers(admin),
    )
    assert bad.status_code == 400


def test_disabled_audit_writes_nothing(db, make_user):
    actor = make_user("ADMIN")
    target = make_user("STAFF")
    audit.set_enabled(False)
    try:
        audit.stage(db, actor, "test.disabled", target=target)
        db.commit()
    finally:
        audit.set_enabled(True)
    assert _logs(db, action="test.disabled") == []


class _FakeEngine:
    def connect(self):
        result = SimpleNamespace(scalar=lambda: None)
        conn = SimpleNamespace(execute=lambda *_: result)

        class _Ctx:
            def __enter__(self_inner):
                return conn

            def __exit__(self_inner, *exc):
                return False

        return _Ctx()


def test_missing_table_blocks_production_but_not_development():
    try:
        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            audit.configure_audit(_FakeEngine(), "production")
        assert audit.configure_audit(_FakeEngine(), "development") is False
        assert not audit.is_enabled()
    finally:
        audit.set_enabled(True)
