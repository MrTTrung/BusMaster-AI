"""Current organization and branches API (enterprise Q-01)."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import create_access_token
from app.core.tenancy import ORG_KEY
from app.db.session import SessionLocal
from app.main import app
from app.models.organization import Branch, Organization
from app.models.user import User

client = TestClient(app)


def _tok() -> str:
    return uuid.uuid4().hex[:8].upper()


@pytest.fixture
def make_user(owner_db):
    created = []

    def _make(role="ADMIN", org=None):
        info = {ORG_KEY: org} if org else {}
        with SessionLocal(info=info) as db:
            user = User(full_name=f"Pytest Org {role}", email=f"org.{_tok().lower()}@pytest-org.example.com",
                        phone=f"09{uuid.uuid4().int % 10**8:08d}", password_hash="x", role=role, is_active=True)
            db.add(user)
            db.commit()
            created.append(user.id)
            return {"Authorization": f"Bearer {create_access_token(user.id, role)}"}

    yield _make
    with owner_db.begin() as db:
        db.execute(text("DELETE FROM branches WHERE code LIKE 'PYT%'"))
        db.execute(text("DELETE FROM audit_logs WHERE actor_user_id = ANY(:ids)"), {"ids": created})
        db.execute(text("DELETE FROM users WHERE id = ANY(:ids)"), {"ids": created})


@pytest.fixture
def other_org(owner_db):
    org_id = uuid.uuid4()
    with owner_db.begin() as db:  # organizations are created by the owner role only
        db.execute(text("INSERT INTO organizations (id, code, name) VALUES (:i, :c, 'Pytest Other Org')"),
                   {"i": org_id, "c": f"pyt-{_tok().lower()}"})
    yield org_id
    with owner_db.begin() as db:
        db.execute(text("DELETE FROM audit_logs WHERE organization_id = :o"), {"o": org_id})
        db.execute(text("DELETE FROM branches WHERE organization_id = :o"), {"o": org_id})
        db.execute(text("DELETE FROM users WHERE organization_id = :o"), {"o": org_id})
        db.execute(text("DELETE FROM organizations WHERE id = :o"), {"o": org_id})


def test_current_organization_roles(make_user):
    assert client.get("/api/v1/organizations/current", headers=make_user("ADMIN")).json()["code"] == "default"
    assert client.get("/api/v1/organizations/current", headers=make_user("STAFF")).status_code == 200
    for role in ("DRIVER", "CUSTOMER"):
        assert client.get("/api/v1/organizations/current", headers=make_user(role)).status_code == 403
    assert client.get("/api/v1/organizations/current").status_code == 401


def test_only_admin_renames_own_organization(make_user, other_org):
    staff = make_user("STAFF")
    assert client.patch("/api/v1/organizations/current", headers=staff, json={"name": "X"}).status_code == 403
    admin_b = make_user("ADMIN", other_org)
    response = client.patch("/api/v1/organizations/current", headers=admin_b, json={"name": "  Renamed B  "})
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Renamed B" and response.json()["id"] == str(other_org)
    with SessionLocal() as db:
        assert db.query(Organization).filter(Organization.code == "default").one().name != "Renamed B"
    assert client.patch("/api/v1/organizations/current", headers=admin_b,
                        json={"name": "Y", "code": "hijack"}).status_code == 422
    assert client.patch("/api/v1/organizations/current", headers=admin_b, json={"name": "   "}).status_code == 422


def test_branch_crud_validation_and_roles(make_user):
    admin, staff = make_user("ADMIN"), make_user("STAFF")
    code = f"PYT{_tok()}"
    created = client.post("/api/v1/branches", headers=admin, json={"code": code.lower(), "name": " Chi nhánh 1 "})
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["code"] == code and body["name"] == "Chi nhánh 1" and body["is_active"] is True
    assert client.post("/api/v1/branches", headers=admin, json={"code": code, "name": "Dup"}).status_code == 409
    assert client.post("/api/v1/branches", headers=staff, json={"code": f"PYT{_tok()}", "name": "S"}).status_code == 403
    assert client.post("/api/v1/branches", headers=admin, json={"code": "bad code!", "name": "N"}).status_code == 422
    assert client.post("/api/v1/branches", headers=admin,
                       json={"code": f"PYT{_tok()}", "name": "N", "organization_id": str(uuid.uuid4())}).status_code == 422

    listed = client.get(f"/api/v1/branches?search={code}", headers=staff)
    assert listed.status_code == 200 and listed.json()["total"] == 1
    patched = client.patch(f"/api/v1/branches/{body['id']}", headers=admin, json={"is_active": False, "phone": "0281234567"})
    assert patched.status_code == 200 and patched.json()["is_active"] is False
    assert client.patch(f"/api/v1/branches/{body['id']}", headers=admin, json={"code": "NEW"}).status_code == 422
    assert client.patch(f"/api/v1/branches/{body['id']}", headers=staff, json={"name": "S"}).status_code == 403
    inactive = client.get("/api/v1/branches?is_active=false", headers=admin).json()["items"]
    assert body["id"] in {b["id"] for b in inactive}
    assert client.get(f"/api/v1/branches/{uuid.uuid4()}", headers=admin).status_code == 404


def test_branch_codes_and_rows_are_per_organization(make_user, other_org):
    admin_a, admin_b = make_user("ADMIN"), make_user("ADMIN", other_org)
    code = f"PYT{_tok()}"
    a = client.post("/api/v1/branches", headers=admin_a, json={"code": code, "name": "A"})
    b = client.post("/api/v1/branches", headers=admin_b, json={"code": code, "name": "B"})
    assert a.status_code == 201 and b.status_code == 201
    assert client.get(f"/api/v1/branches/{a.json()['id']}", headers=admin_b).status_code == 404
    assert client.patch(f"/api/v1/branches/{a.json()['id']}", headers=admin_b, json={"name": "x"}).status_code == 404
    assert {x["id"] for x in client.get("/api/v1/branches", headers=admin_b).json()["items"]} == {b.json()["id"]}


def test_branch_changes_are_audited(make_user, owner_db):
    admin = make_user("ADMIN")
    code = f"PYT{_tok()}"
    branch_id = client.post("/api/v1/branches", headers=admin, json={"code": code, "name": "Audit"}).json()["id"]
    client.patch(f"/api/v1/branches/{branch_id}", headers=admin, json={"name": "Audit 2"})
    with owner_db.connect() as db:
        actions = [r[0] for r in db.execute(text(
            "SELECT action FROM audit_logs WHERE target_id = :t ORDER BY occurred_at"), {"t": branch_id})]
    assert actions == ["branch.create", "branch.update"]
