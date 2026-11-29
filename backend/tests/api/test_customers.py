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
from app.models.customer import Customer
from app.models.user import User

client = TestClient(app)
BASE = "/api/v1/customers"


def _token() -> str:
    return uuid.uuid4().hex[:10].upper()


def _phone() -> str:
    return f"09{uuid.uuid4().int % 100_000_000:08d}"


def _format_phone(phone: str) -> str:
    return f"{phone[:4]} {phone[4:7]} {phone[7:]}"


def _new_user(
    db: Session, full_name: str | None = None, role: str = "CUSTOMER"
) -> User:
    token = _token()
    user = User(
        id=uuid.uuid4(),
        full_name=full_name or f"Pytest Customer User {token}",
        email=f"pytest.customer.{token.lower()}@example.com",
        phone=_phone(),
        password_hash="pytest-not-used",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _cleanup_customers(db: Session, customer_ids) -> None:
    ids = [uuid.UUID(value) if isinstance(value, str) else value for value in customer_ids]
    if not ids:
        return
    db.rollback()
    db.query(Customer).filter(Customer.id.in_(ids)).delete(synchronize_session=False)
    db.commit()


def _cleanup_user(db: Session, user_id: uuid.UUID) -> None:
    db.rollback()
    db.query(Customer).filter(Customer.user_id == user_id).delete(
        synchronize_session=False
    )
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
def customer_user(db):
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


def _customer_payload(**overrides) -> dict:
    token = _token()
    payload = {
        "full_name": f"Pytest Customer {token}",
        "phone": _phone(),
        "email": f"pytest.customer.{token.lower()}@example.com",
        "loyalty_class": "NEW",
        "notes": "pytest customer",
    }
    payload.update(overrides)
    return payload


def _create_customer(headers: dict, **overrides) -> dict:
    response = client.post(BASE, json=_customer_payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_get_customers_requires_auth_and_internal_role(auth):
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


def test_customer_crud_requires_internal_role_and_blocks_cross_customer_access(
    db, auth, customer_user
):
    _, staff_headers = auth("STAFF")
    _, customer_headers = auth("CUSTOMER")
    _, driver_headers = auth("DRIVER")

    own = _create_customer(staff_headers, user_id=str(customer_user.id))
    other = _create_customer(staff_headers)
    try:
        # Guest creation is internal CRM work; external roles are denied.
        for headers in (customer_headers, driver_headers):
            assert (
                client.post(
                    BASE, json=_customer_payload(), headers=headers
                ).status_code
                == 403
            )

        assert client.post(BASE, json=_customer_payload()).status_code == 401

        # A CUSTOMER cannot read their own CRM record or another customer.
        for customer_id in (own["id"], other["id"]):
            denied = client.get(
                f"{BASE}/{customer_id}", headers=customer_headers
            )
            assert denied.status_code == 403, denied.text

            denied_update = client.put(
                f"{BASE}/{customer_id}",
                json={"notes": "should not be allowed"},
                headers=customer_headers,
            )
            assert denied_update.status_code == 403, denied_update.text

        # Staff can read and update internal CRM records.
        allowed = client.get(f"{BASE}/{other['id']}", headers=staff_headers)
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["id"] == other["id"]

        updated = client.put(
            f"{BASE}/{other['id']}",
            json={"notes": "staff update"},
            headers=staff_headers,
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["notes"] == "staff update"
    finally:
        _cleanup_customers(db, [own["id"], other["id"]])


def test_forged_role_claim_cannot_expose_customer_pii(auth):
    customer, _ = auth("CUSTOMER")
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
    headers = {"Authorization": f"Bearer {forged}"}

    denied = client.get(BASE, headers=headers)
    assert denied.status_code == 403, denied.text


def test_create_guest_customer_and_get_detail(db, auth):
    _, staff_headers = auth("STAFF")
    user_count_before = db.query(User).count()
    created = _create_customer(
        staff_headers,
        full_name="  Pytest Guest Customer  ",
        phone="0912 345 678",
    )
    try:
        assert created["user_id"] is None
        assert created["full_name"] == "Pytest Guest Customer"
        assert created["phone"] == "0912345678"
        assert created["email"].startswith("pytest.customer.")
        assert created["loyalty_class"] == "NEW"
        assert created["notes"] == "pytest customer"

        assert db.query(User).count() == user_count_before

        detail = client.get(f"{BASE}/{created['id']}", headers=staff_headers)
        assert detail.status_code == 200, detail.text
        assert detail.json()["id"] == created["id"]
        assert detail.json()["user_id"] is None
    finally:
        _cleanup_customers(db, [created["id"]])


def test_create_linked_customer_and_duplicate_user(customer_user, db, auth):
    _, staff_headers = auth("STAFF")
    created = _create_customer(staff_headers, user_id=str(customer_user.id))
    try:
        assert created["user_id"] == str(customer_user.id)

        duplicate = client.post(
            BASE,
            json=_customer_payload(user_id=str(customer_user.id)),
            headers=staff_headers,
        )
        assert duplicate.status_code == 409, duplicate.text
        assert "already exists for this user" in duplicate.json()["detail"]
    finally:
        _cleanup_customers(db, [created["id"]])


def test_create_with_unknown_user_returns_404(db, auth):
    _, staff_headers = auth("STAFF")
    response = client.post(
        BASE,
        json=_customer_payload(user_id=str(uuid.uuid4())),
        headers=staff_headers,
    )
    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "User not found"


def test_duplicate_phone_is_allowed(db, auth):
    _, staff_headers = auth("STAFF")
    phone = _phone()
    first = _create_customer(staff_headers, phone=phone)
    second = _create_customer(staff_headers, phone=phone)
    try:
        assert first["phone"] == phone
        assert second["phone"] == phone
        assert first["id"] != second["id"]
    finally:
        _cleanup_customers(db, [first["id"], second["id"]])


@pytest.mark.parametrize(
    "phone",
    ["12345", "090123456", "090123456789", "abc", "+8412345678"],
)
def test_invalid_phone_rejected(auth, phone):
    _, staff_headers = auth("STAFF")
    response = client.post(
        BASE, json=_customer_payload(phone=phone), headers=staff_headers
    )
    assert response.status_code == 422, response.text


def test_customer_validation_errors(auth):
    _, staff_headers = auth("STAFF")

    missing_name = _customer_payload()
    missing_name.pop("full_name")
    assert (
        client.post(BASE, json=missing_name, headers=staff_headers).status_code
        == 422
    )

    blank_name = _customer_payload(full_name="   ")
    assert (
        client.post(BASE, json=blank_name, headers=staff_headers).status_code
        == 422
    )

    null_name = _customer_payload(full_name=None)
    assert (
        client.post(BASE, json=null_name, headers=staff_headers).status_code
        == 422
    )

    missing_phone = _customer_payload()
    missing_phone.pop("phone")
    assert (
        client.post(BASE, json=missing_phone, headers=staff_headers).status_code
        == 422
    )

    blank_phone = _customer_payload(phone="   ")
    assert (
        client.post(BASE, json=blank_phone, headers=staff_headers).status_code
        == 422
    )

    invalid_email = _customer_payload(email="not-an-email")
    assert (
        client.post(BASE, json=invalid_email, headers=staff_headers).status_code
        == 422
    )

    long_loyalty = _customer_payload(loyalty_class="X" * 21)
    assert (
        client.post(BASE, json=long_loyalty, headers=staff_headers).status_code
        == 422
    )

    invalid_user = _customer_payload(user_id="not-a-uuid")
    assert (
        client.post(BASE, json=invalid_user, headers=staff_headers).status_code
        == 422
    )


def test_update_customer_and_clear_optional_fields(db, auth):
    _, staff_headers = auth("STAFF")
    created = _create_customer(staff_headers)
    try:
        updated = client.put(
            f"{BASE}/{created['id']}",
            json={
                "full_name": "  Updated Customer  ",
                "phone": "0988 765 432",
                "email": "updated.customer@example.com",
                "loyalty_class": "VIP",
                "notes": "updated notes",
            },
            headers=staff_headers,
        )
        assert updated.status_code == 200, updated.text
        body = updated.json()
        assert body["full_name"] == "Updated Customer"
        assert body["phone"] == "0988765432"
        assert body["email"] == "updated.customer@example.com"
        assert body["loyalty_class"] == "VIP"
        assert body["notes"] == "updated notes"

        cleared = client.put(
            f"{BASE}/{created['id']}",
            json={"email": None, "loyalty_class": None, "notes": None},
            headers=staff_headers,
        )
        assert cleared.status_code == 200, cleared.text
        assert cleared.json()["email"] is None
        assert cleared.json()["loyalty_class"] is None
        assert cleared.json()["notes"] is None

        null_name = client.put(
            f"{BASE}/{created['id']}",
            json={"full_name": None},
            headers=staff_headers,
        )
        assert null_name.status_code == 422, null_name.text

        null_phone = client.put(
            f"{BASE}/{created['id']}",
            json={"phone": None},
            headers=staff_headers,
        )
        assert null_phone.status_code == 422, null_phone.text
    finally:
        _cleanup_customers(db, [created["id"]])


def test_update_link_guest_to_user_and_conflict(customer_user, db, auth):
    _, staff_headers = auth("STAFF")
    first = _create_customer(staff_headers)
    second = _create_customer(staff_headers)
    try:
        linked = client.put(
            f"{BASE}/{first['id']}",
            json={"user_id": str(customer_user.id)},
            headers=staff_headers,
        )
        assert linked.status_code == 200, linked.text
        assert linked.json()["user_id"] == str(customer_user.id)

        conflict = client.put(
            f"{BASE}/{second['id']}",
            json={"user_id": str(customer_user.id)},
            headers=staff_headers,
        )
        assert conflict.status_code == 409, conflict.text
        assert "already exists for this user" in conflict.json()["detail"]
    finally:
        _cleanup_customers(db, [first["id"], second["id"]])


def test_update_with_unknown_user_returns_404(db, auth):
    _, staff_headers = auth("STAFF")
    created = _create_customer(staff_headers)
    try:
        response = client.put(
            f"{BASE}/{created['id']}",
            json={"user_id": str(uuid.uuid4())},
            headers=staff_headers,
        )
        assert response.status_code == 404, response.text
        assert response.json()["detail"] == "User not found"

        detail = client.get(f"{BASE}/{created['id']}", headers=staff_headers)
        assert detail.json()["user_id"] is None
    finally:
        _cleanup_customers(db, [created["id"]])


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
            json={"notes": "missing"},
            headers=staff_headers,
        ).status_code
        == 404
    )

    assert client.get(f"{BASE}/{missing_id}").status_code == 401
    assert (
        client.put(
            f"{BASE}/{missing_id}", json={"notes": "missing"}
        ).status_code
        == 401
    )


def test_search_and_pagination(db, auth):
    _, staff_headers = auth("STAFF")
    token = _token()
    first_phone = _phone()
    second_phone = _phone()
    first = _create_customer(
        staff_headers,
        full_name=f"Pytest {token} Alpha",
        phone=_format_phone(first_phone),
    )
    second = _create_customer(
        staff_headers,
        full_name=f"Pytest {token} Beta",
        phone=_format_phone(second_phone),
    )
    try:
        by_name = client.get(
            BASE, params={"search": f"{token} Alpha"}, headers=staff_headers
        )
        assert by_name.status_code == 200, by_name.text
        assert by_name.json()["total"] == 1
        assert by_name.json()["items"][0]["id"] == first["id"]

        by_phone = client.get(
            BASE,
            params={"search": _format_phone(first_phone)},
            headers=staff_headers,
        )
        assert by_phone.status_code == 200, by_phone.text
        assert by_phone.json()["total"] == 1
        assert by_phone.json()["items"][0]["id"] == first["id"]

        all_matches = client.get(
            BASE, params={"search": token}, headers=staff_headers
        )
        assert all_matches.status_code == 200, all_matches.text
        assert all_matches.json()["total"] == 2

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
    finally:
        _cleanup_customers(db, [first["id"], second["id"]])


def test_delete_is_not_implemented(db, auth):
    _, staff_headers = auth("STAFF")
    created = _create_customer(staff_headers)
    try:
        response = client.delete(
            f"{BASE}/{created['id']}", headers=staff_headers
        )
        assert response.status_code == 405, response.text
    finally:
        _cleanup_customers(db, [created["id"]])
