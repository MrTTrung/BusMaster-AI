"""TASK 21: public customer registration, login, own profile, password change."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import verify_password
from app.main import app
from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.user import User
from tests.api.account_factory import PASSWORD, AccountWorld, email, headers, phone

client = TestClient(app)
REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/customers/me"


@pytest.fixture
def world():
    w = AccountWorld()
    yield w
    w.cleanup()


def _payload(**overrides) -> dict:
    data = {"full_name": "Nguyễn Văn Khách", "email": email(), "phone": phone(), "password": PASSWORD}
    data.update(overrides)
    return data


def test_register_creates_customer_account_and_profile(world):
    payload = _payload(email=email().upper(), full_name="  Nguyễn   Văn  Khách ")
    response = client.post(REGISTER, json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["role"] == "CUSTOMER" and body["is_active"] is True
    assert body["email"] == payload["email"].lower()
    assert body["full_name"] == "Nguyễn Văn Khách"
    assert "password" not in response.text and "password_hash" not in body

    user = world.db.get(User, uuid.UUID(body["id"]))
    assert user.password_hash != PASSWORD and verify_password(PASSWORD, user.password_hash)
    customer = world.db.query(Customer).filter(Customer.user_id == user.id).one()
    assert customer.phone == payload["phone"] and customer.email == user.email
    audit = world.db.query(AuditLog).filter(AuditLog.action == "user.register", AuditLog.target_id == str(user.id)).one()
    assert "password" not in str(audit.changes).lower()

    login = client.post(LOGIN, json={"email": payload["email"], "password": PASSWORD})
    assert login.status_code == 200, login.text
    assert login.json()["user"]["role"] == "CUSTOMER"


@pytest.mark.parametrize("role", ["ADMIN", "STAFF", "DRIVER", "CUSTOMER", "admin"])
def test_register_refuses_any_client_supplied_role(world, role):
    payload = _payload(role=role)
    response = client.post(REGISTER, json=payload)
    assert response.status_code == 422, response.text
    assert world.db.query(User).filter(User.email == payload["email"]).count() == 0


@pytest.mark.parametrize("field,value", [
    ("is_active", False), ("id", str(uuid.uuid4())), ("password_hash", "x"), ("customer_id", str(uuid.uuid4())),
])
def test_register_refuses_mass_assignment(world, field, value):
    payload = _payload(**{field: value})
    assert client.post(REGISTER, json=payload).status_code == 422
    assert world.db.query(User).filter(User.email == payload["email"]).count() == 0


@pytest.mark.parametrize("overrides", [
    {"full_name": " "}, {"full_name": "A"}, {"email": "not-an-email"}, {"phone": None}, {"phone": "12345"},
    {"phone": "+1 555 0100"}, {"password": "short1"}, {"password": "        "}, {"password": "x" * 73},
])
def test_register_validation(world, overrides):
    payload = _payload(**overrides)
    if overrides.get("phone", "") is None:
        payload.pop("phone")
    assert client.post(REGISTER, json=payload).status_code == 422, overrides


def test_register_duplicate_email_and_phone(world):
    existing = world.user("STAFF")
    dup_email = client.post(REGISTER, json=_payload(email=existing.email.upper()))
    assert dup_email.status_code == 409 and "Email" in dup_email.json()["detail"]
    # +84 and 0 forms are the same number.
    dup_phone = client.post(REGISTER, json=_payload(phone="+84" + existing.phone[1:]))
    assert dup_phone.status_code == 409 and "điện thoại" in dup_phone.json()["detail"]


def test_register_does_not_link_staff_created_customer_record(world):
    # A Customer record made by STAFF (no account) with the same phone stays separate.
    walk_in_phone = phone()
    walk_in = Customer(id=uuid.uuid4(), user_id=None, full_name="Khách vãng lai", phone=walk_in_phone)
    world.db.add(walk_in)
    world.db.commit()
    try:
        response = client.post(REGISTER, json=_payload(phone=walk_in_phone))
        assert response.status_code == 201, response.text
        world.db.refresh(walk_in)
        assert walk_in.user_id is None
    finally:
        world.db.delete(walk_in)
        world.db.commit()


def test_concurrent_registrations_same_email_and_same_phone(world):
    same_email = email()
    same_phone = phone()
    barrier = Barrier(4)

    def attempt(i: int):
        body = _payload(email=same_email, phone=phone()) if i < 2 else _payload(phone=same_phone)
        barrier.wait()
        return i, client.post(REGISTER, json=body).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(attempt, range(4)))
    by_email = sorted(code for i, code in results if i < 2)
    by_phone = sorted(code for i, code in results if i >= 2)
    assert by_email == [201, 409] and by_phone == [201, 409], results
    world.db.expire_all()
    assert world.db.query(User).filter(User.email == same_email).count() == 1
    assert world.db.query(User).filter(User.phone == same_phone).count() == 1


def test_register_is_rate_limited_per_ip(world):
    for _ in range(settings.REGISTER_MAX_PER_IP):
        assert client.post(REGISTER, json=_payload()).status_code == 201
    blocked = client.post(REGISTER, json=_payload())
    assert blocked.status_code == 429 and "Retry-After" in blocked.headers


def test_login_rules_for_registered_account(world):
    payload = _payload()
    assert client.post(REGISTER, json=payload).status_code == 201
    wrong = client.post(LOGIN, json={"email": payload["email"], "password": "Wrong-Passw0rd"})
    assert wrong.status_code == 401
    user = world.db.query(User).filter(User.email == payload["email"]).one()
    user.is_active = False
    world.db.commit()
    assert client.post(LOGIN, json={"email": payload["email"], "password": PASSWORD}).status_code in (401, 403)
    assert client.get(ME, headers=headers(user)).status_code == 403


def test_customer_reads_and_updates_own_profile_only(world):
    customer = world.user("CUSTOMER")
    other = world.user("CUSTOMER")
    h = headers(customer)
    me = client.get(ME, headers=h)
    assert me.status_code == 200, me.text
    assert me.json()["email"] == customer.email and me.json()["role"] == "CUSTOMER"
    assert "password_hash" not in me.text

    new_phone = phone()
    updated = client.patch(ME, json={"full_name": "Tên Mới Khách", "phone": new_phone}, headers=h)
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Tên Mới Khách" and updated.json()["phone"] == new_phone
    profile = world.db.query(Customer).filter(Customer.user_id == customer.id).one()
    world.refresh(profile)
    assert profile.phone == new_phone and profile.full_name == "Tên Mới Khách"

    for forbidden in ({"role": "ADMIN"}, {"email": email()}, {"is_active": False}, {"id": str(other.id)}):
        assert client.patch(ME, json=forbidden, headers=h).status_code == 422, forbidden
    assert client.patch(ME, json={"phone": other.phone}, headers=h).status_code == 409
    world.refresh(customer)
    assert customer.role == "CUSTOMER" and customer.is_active

    assert client.get(ME).status_code == 401
    for role in ("ADMIN", "STAFF", "DRIVER"):
        assert client.get(ME, headers=headers(world.user(role))).status_code == 403


def test_change_password(world):
    customer = world.user("CUSTOMER")
    h = headers(customer)
    url = "/api/v1/auth/change-password"
    assert client.post(url, json={"current_password": "Wrong-Passw0rd", "new_password": "New-Passw0rd-1"},
                       headers=h).status_code == 400
    assert client.post(url, json={"current_password": PASSWORD, "new_password": PASSWORD}, headers=h).status_code == 400
    assert client.post(url, json={"current_password": PASSWORD, "new_password": "short"}, headers=h).status_code == 422
    assert client.post(url, json={"current_password": PASSWORD, "new_password": "New-Passw0rd-1"}).status_code == 401
    ok = client.post(url, json={"current_password": PASSWORD, "new_password": "New-Passw0rd-1"}, headers=h)
    assert ok.status_code == 204, ok.text
    assert client.post(LOGIN, json={"email": customer.email, "password": PASSWORD}).status_code == 401
    assert client.post(LOGIN, json={"email": customer.email, "password": "New-Passw0rd-1"}).status_code == 200
