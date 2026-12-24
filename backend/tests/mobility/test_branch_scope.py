"""SM-A2: branch assignment of STAFF accounts and the branch scope helper."""

import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.core.branch_scope import ALL_BRANCHES, branch_for_new_row, branch_scope, can_use_branch
from app.models.user import User
from tests.mobility.conftest import client

API = "/api/v1"


def _assign(actor, user_id, branch_id):
    return client.put(f"{API}/users/{user_id}/branch", headers=actor.headers,
                      json={"branch_id": str(branch_id) if branch_id else None})


def test_admin_assigns_staff_to_a_branch_and_it_is_audited(world):
    b1 = world.branch("A1")
    admin, staff = world.user("ADMIN"), world.user("STAFF")
    response = _assign(admin, staff.id, b1)
    assert response.status_code == 200, response.text
    assert response.json()["branch_id"] == str(b1)
    assert client.get(f"{API}/auth/me", headers=staff.headers).json()["branch_id"] == str(b1)
    with world.owner.connect() as o:
        row = o.execute(text("SELECT changes FROM audit_logs WHERE action = 'user.branch_assign' AND target_id = :t"),
                        {"t": str(staff.id)}).one()
    assert row.changes["after"]["branch_id"] == str(b1) and row.changes["before"]["branch_id"] is None
    cleared = _assign(admin, staff.id, None)
    assert cleared.status_code == 200 and cleared.json()["branch_id"] is None


def test_only_admin_assigns_and_only_staff_is_assigned(world):
    b1 = world.branch("A1")
    admin, staff, other_staff = world.user("ADMIN"), world.user("STAFF", branch=b1), world.user("STAFF")
    assert _assign(staff, other_staff.id, b1).status_code == 403
    for role in ("DRIVER", "CUSTOMER", "ADMIN"):
        assert _assign(admin, world.user(role).id, b1).status_code == 422, role


def test_branch_must_be_an_active_branch_of_the_same_company(world):
    admin, staff = world.user("ADMIN"), world.user("STAFF")
    assert _assign(admin, staff.id, world.branch("B1", org="b")).status_code == 404
    assert _assign(admin, staff.id, uuid.uuid4()).status_code == 404
    assert _assign(admin, staff.id, world.branch("A-closed", active=False)).status_code == 409
    admin_b, staff_b = world.user("ADMIN", org="b"), world.user("STAFF", org="b")
    assert _assign(admin_b, staff.id, None).status_code == 404  # another company's account


def test_database_refuses_a_branch_of_another_company(world):
    from sqlalchemy.exc import IntegrityError

    b_branch = world.branch("B1", org="b")
    staff = world.user("STAFF")
    with world.owner.connect() as o:
        o.begin()
        with pytest.raises(IntegrityError):  # composite key (organization_id, branch_id)
            o.execute(text("UPDATE users SET branch_id = :b WHERE id = :u"), {"b": b_branch, "u": staff.id})
        o.rollback()


def test_role_change_away_from_staff_clears_the_branch(world):
    b1 = world.branch("A1")
    admin, staff = world.user("ADMIN"), world.user("STAFF", branch=b1)
    response = client.put(f"{API}/users/{staff.id}", headers=admin.headers,
                          json={"role": "CUSTOMER", "role_change_reason": "Pytest mobility role change"})
    assert response.status_code == 200, response.text
    assert response.json()["branch_id"] is None


def test_unknown_fields_are_refused(world):
    admin, staff = world.user("ADMIN"), world.user("STAFF")
    response = client.put(f"{API}/users/{staff.id}/branch", headers=admin.headers,
                          json={"branch_id": None, "organization_id": str(uuid.uuid4())})
    assert response.status_code == 422


def _u(role, branch=None):
    return User(id=uuid.uuid4(), role=role, branch_id=branch)


def test_scope_helper():
    b1, b2 = uuid.uuid4(), uuid.uuid4()
    assert branch_scope(_u("ADMIN")) is ALL_BRANCHES
    assert branch_scope(_u("STAFF", b1)) == b1
    assert can_use_branch(_u("ADMIN"), b2) and can_use_branch(_u("STAFF", b1), b1)
    assert not can_use_branch(_u("STAFF", b1), b2)
    for user in (_u("STAFF"), _u("DRIVER", b1), _u("CUSTOMER")):
        with pytest.raises(HTTPException) as exc:
            branch_scope(user)
        assert exc.value.status_code == 403
    assert branch_for_new_row(_u("STAFF", b1), None) == b1
    assert branch_for_new_row(_u("ADMIN"), b2) == b2
    with pytest.raises(HTTPException) as exc:
        branch_for_new_row(_u("STAFF", b1), b2)
    assert exc.value.status_code == 403
    with pytest.raises(HTTPException) as exc:
        branch_for_new_row(_u("ADMIN"), None)
    assert exc.value.status_code == 422
