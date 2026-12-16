import uuid

import pytest
from fastapi.testclient import TestClient

from app.cli import reset_password as reset_module
from app.cli.create_user import create_user
from app.cli.reset_password import PasswordResetError, main, reset_password
from app.core.security import verify_password
from app.db.session import SessionLocal
from app.main import app
from app.models.user import User

client = TestClient(app)

OLD_PASSWORD = "Old-Passw0rd!"
NEW_PASSWORD = "New-Passw0rd!"


@pytest.fixture
def db():
    session = SessionLocal()
    emails = []
    try:
        yield session, emails
    finally:
        session.rollback()
        if emails:
            session.query(User).filter(User.email.in_(emails)).delete(
                synchronize_session=False
            )
            session.commit()
        session.close()


def _make_user(session, emails, tag: str, role: str = "STAFF") -> User:
    email = f"pytest.reset.{tag}.{uuid.uuid4().hex[:8]}@example.com"
    emails.append(email)
    return create_user(
        session, email=email, full_name=f"Reset {tag}", role=role, password=OLD_PASSWORD
    )


def _login(email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _prompts(monkeypatch, *answers: str) -> None:
    replies = iter(answers)
    monkeypatch.setattr(reset_module.getpass, "getpass", lambda prompt="": next(replies))


def test_reset_changes_only_password_hash_and_updated_at(db):
    session, emails = db
    user = _make_user(session, emails, "target", role="ADMIN")
    other = _make_user(session, emails, "other")
    before = {c: getattr(user, c) for c in ("id", "email", "full_name", "phone", "role", "is_active", "created_at")}
    old_hash, old_updated = user.password_hash, user.updated_at
    other_hash = other.password_hash

    result = reset_password(session, email=f"  {user.email.upper()} ", password=NEW_PASSWORD)

    assert result.id == user.id
    assert {c: getattr(result, c) for c in before} == before
    assert result.password_hash != old_hash
    assert result.password_hash != NEW_PASSWORD
    assert verify_password(NEW_PASSWORD, result.password_hash)
    assert result.updated_at > old_updated
    session.refresh(other)
    assert other.password_hash == other_hash

    assert _login(user.email, OLD_PASSWORD).status_code == 401
    login = _login(user.email, NEW_PASSWORD)
    assert login.status_code == 200, login.text
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert me.json()["role"] == "ADMIN"
    assert _login(other.email, OLD_PASSWORD).status_code == 200


def test_unknown_email_never_creates_a_user(db):
    session, emails = db
    email = f"pytest.reset.missing.{uuid.uuid4().hex[:8]}@example.com"
    emails.append(email)
    with pytest.raises(PasswordResetError, match="Không tìm thấy"):
        reset_password(session, email=email, password=NEW_PASSWORD)
    assert session.query(User).filter(User.email == email).count() == 0


@pytest.mark.parametrize(
    "email, password, message",
    [
        ("not-an-email", NEW_PASSWORD, "Email"),
        (None, "short", "ít nhất"),
        (None, "", "ít nhất"),
        (None, "x" * 73, "tối đa"),
    ],
)
def test_invalid_input_writes_nothing(db, email, password, message):
    session, emails = db
    user = _make_user(session, emails, "invalid")
    old_hash = user.password_hash
    with pytest.raises(PasswordResetError, match=message):
        reset_password(session, email=email or user.email, password=password)
    session.refresh(user)
    assert user.password_hash == old_hash


def test_failure_during_update_rolls_back(db, monkeypatch):
    session, emails = db
    user = _make_user(session, emails, "rollback")
    old_hash, old_updated = user.password_hash, user.updated_at

    def boom(password):
        raise RuntimeError("hash failure")

    monkeypatch.setattr(reset_module, "hash_password", boom)
    with pytest.raises(RuntimeError):
        reset_password(session, email=user.email, password=NEW_PASSWORD)

    check = SessionLocal()
    try:
        stored = check.query(User).filter(User.id == user.id).one()
        assert stored.password_hash == old_hash
        assert stored.updated_at == old_updated
    finally:
        check.close()


def test_main_resets_with_hidden_prompt_and_never_prints_password(db, monkeypatch, capsys):
    session, emails = db
    user = _make_user(session, emails, "main")
    _prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)

    code = main(["--email", user.email])

    out = capsys.readouterr()
    assert code == 0, out.err
    assert user.email in out.out and "STAFF" in out.out
    assert NEW_PASSWORD not in out.out + out.err
    session.expire_all()
    stored = session.query(User).filter(User.id == user.id).one()
    assert verify_password(NEW_PASSWORD, stored.password_hash)


@pytest.mark.parametrize(
    "answers, message",
    [
        ((NEW_PASSWORD, "Different-Passw0rd!"), "không khớp"),
        (("short", "short"), "ít nhất"),
    ],
)
def test_main_rejects_bad_confirmation_without_writing(db, monkeypatch, capsys, answers, message):
    session, emails = db
    user = _make_user(session, emails, "confirm")
    old_hash = user.password_hash
    _prompts(monkeypatch, *answers)

    code = main(["--email", user.email])

    out = capsys.readouterr()
    assert code == 2
    assert message in out.err
    for secret in answers:
        assert secret not in out.out + out.err
    session.expire_all()
    assert session.query(User).filter(User.id == user.id).one().password_hash == old_hash


def test_main_unknown_email_exits_2_without_creating(db, monkeypatch, capsys):
    session, emails = db
    email = f"pytest.reset.nouser.{uuid.uuid4().hex[:8]}@example.com"
    emails.append(email)
    _prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)

    code = main(["--email", email])

    out = capsys.readouterr()
    assert code == 2
    assert "Không tìm thấy" in out.err
    assert NEW_PASSWORD not in out.out + out.err
    assert session.query(User).filter(User.email == email).count() == 0


def test_password_argument_is_rejected_without_echoing_it(monkeypatch, capsys):
    def no_prompt(prompt=""):
        raise AssertionError("must not prompt when arguments are invalid")

    monkeypatch.setattr(reset_module.getpass, "getpass", no_prompt)
    code = main(["--email", "someone@example.com", "--password", NEW_PASSWORD])
    out = capsys.readouterr()
    assert code == 2
    assert "không hợp lệ" in out.err
    assert NEW_PASSWORD not in out.out + out.err
