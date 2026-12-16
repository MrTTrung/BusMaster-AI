import io
import uuid

import pytest
from fastapi.testclient import TestClient

from app.cli.create_user import UserCreationError, create_user, main
from app.core.security import verify_password
from app.db.session import SessionLocal
from app.main import app
from app.models.user import User

client = TestClient(app)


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


def _email(tag: str) -> str:
    return f"pytest.cli.{tag}.{uuid.uuid4().hex[:8]}@example.com"


def test_create_user_and_login(db):
    session, emails = db
    email = _email("admin")
    emails.append(email)
    user = create_user(
        session,
        email=f"  {email.upper()} ",
        full_name="  Quản trị viên  ",
        role="admin",
        password="Cli-Passw0rd!",
    )
    assert user.email == email
    assert user.full_name == "Quản trị viên"
    assert user.role == "ADMIN"
    assert user.is_active is True
    assert user.password_hash != "Cli-Passw0rd!"
    assert verify_password("Cli-Passw0rd!", user.password_hash)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Cli-Passw0rd!"},
    )
    assert login.status_code == 200, login.text
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert me.json()["role"] == "ADMIN"


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"email": "not-an-email"}, "Email"),
        ({"full_name": "   "}, "Họ tên"),
        ({"role": "SUPERUSER"}, "Vai trò"),
        ({"password": "short"}, "Mật khẩu"),
        ({"password": ""}, "Mật khẩu"),
        ({"phone": "1" * 51}, "điện thoại"),
    ],
)
def test_invalid_input_writes_nothing(db, overrides, message):
    session, emails = db
    email = _email("bad")
    emails.append(email)
    values = {
        "email": email,
        "full_name": "Bad Input",
        "role": "STAFF",
        "password": "Cli-Passw0rd!",
    } | overrides
    with pytest.raises(UserCreationError, match=message):
        create_user(session, **values)
    assert session.query(User).filter(User.email == email).count() == 0


def test_duplicate_email_is_case_insensitive(db):
    session, emails = db
    email = _email("dup")
    emails.append(email)
    create_user(
        session, email=email, full_name="First", role="STAFF", password="Cli-Passw0rd!"
    )
    with pytest.raises(UserCreationError, match="Email đã được dùng"):
        create_user(
            session,
            email=email.upper(),
            full_name="Second",
            role="ADMIN",
            password="Cli-Passw0rd!",
        )
    assert session.query(User).filter(User.email == email).count() == 1


def test_main_reads_password_from_stdin_and_never_prints_it(db, monkeypatch, capsys):
    session, emails = db
    email = _email("main")
    emails.append(email)
    monkeypatch.setattr("sys.stdin", io.StringIO("Stdin-Passw0rd!\n"))
    code = main(
        ["--email", email, "--full-name", "Từ CLI", "--role", "driver", "--password-stdin"]
    )
    out = capsys.readouterr()
    assert code == 0, out.err
    assert email in out.out and "DRIVER" in out.out
    assert "Stdin-Passw0rd!" not in out.out + out.err
    stored = session.query(User).filter(User.email == email).one()
    assert verify_password("Stdin-Passw0rd!", stored.password_hash)

    monkeypatch.setattr("sys.stdin", io.StringIO("Stdin-Passw0rd!\n"))
    again = main(
        ["--email", email, "--full-name", "Again", "--role", "STAFF", "--password-stdin"]
    )
    assert again == 2
    assert "Email đã được dùng" in capsys.readouterr().err
