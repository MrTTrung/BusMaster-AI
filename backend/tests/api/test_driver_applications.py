"""TASK 21: driver membership applications and ADMIN review."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.driver_application import DriverApplication
from app.models.user import User
from tests.api.account_factory import AccountWorld, headers, token

client = TestClient(app)
MINE = "/api/v1/driver-applications"
ADMIN = "/api/v1/admin/driver-applications"


@pytest.fixture
def world():
    w = AccountWorld()
    yield w
    w.cleanup()


def _form(**overrides) -> dict:
    data = {
        "license_number": f"pyt21-{token()}",
        "license_class": "d",
        "license_expiry": (date.today() + timedelta(days=400)).isoformat(),
        "experience_years": 5,
        "note": "Đã lái xe khách 5 năm",
    }
    data.update(overrides)
    return data


def _submit(customer: User, **overrides):
    return client.post(MINE, json=_form(**overrides), headers=headers(customer))


def _approve(admin: User, application_id, **body):
    return client.post(f"{ADMIN}/{application_id}/approve", json=body, headers=headers(admin))


def _reject(admin: User, application_id, reason="Giấy phép chưa đủ hạng"):
    return client.post(f"{ADMIN}/{application_id}/reject", json={"reason": reason}, headers=headers(admin))


def _actions(world: AccountWorld, target_id) -> list[str]:
    world.db.expire_all()
    return [a.action for a in world.db.query(AuditLog).filter(AuditLog.target_id == str(target_id)).all()]


# ---- applicant ----------------------------------------------------------------

def test_customer_submits_and_sees_own_application(world):
    customer = world.user("CUSTOMER")
    response = _submit(customer)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "PENDING" and body["user_id"] == str(customer.id)
    assert body["license_number"].startswith("PYT21-") and body["license_class"] == "D"
    assert body["full_name"] == customer.full_name and body["phone"] == customer.phone
    assert body.get("applicant_email") is None and body.get("reviewer_name") is None
    assert "driver_application.submit" in _actions(world, body["id"])

    mine = client.get(f"{MINE}/me", headers=headers(customer)).json()
    assert [a["id"] for a in mine] == [body["id"]]
    other = world.user("CUSTOMER")
    assert client.get(f"{MINE}/me", headers=headers(other)).json() == []
    world.refresh(customer)
    assert customer.role == "CUSTOMER"


def test_second_pending_application_is_refused(world):
    customer = world.user("CUSTOMER")
    assert _submit(customer).status_code == 201
    second = _submit(customer)
    assert second.status_code == 409 and "chờ duyệt" in second.json()["detail"]


def test_concurrent_submissions_keep_one_pending(world):
    customer = world.user("CUSTOMER")
    barrier = Barrier(3)

    def attempt(_):
        barrier.wait()
        return _submit(customer).status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        codes = sorted(pool.map(attempt, range(3)))
    assert codes == [201, 409, 409], codes
    world.db.expire_all()
    assert world.db.query(DriverApplication).filter(
        DriverApplication.user_id == customer.id, DriverApplication.status == "PENDING").count() == 1


@pytest.mark.parametrize("overrides", [
    {"license_expiry": date.today().isoformat()}, {"license_expiry": "2020-01-01"}, {"experience_years": -1},
    {"experience_years": 61}, {"license_number": ""}, {"license_class": ""}, {"note": "x" * 2001},
    {"status": "APPROVED"}, {"user_id": str(uuid.uuid4())}, {"role": "DRIVER"}, {"reviewed_by": str(uuid.uuid4())},
])
def test_submission_validation_and_mass_assignment(world, overrides):
    customer = world.user("CUSTOMER")
    assert _submit(customer, **overrides).status_code == 422, overrides
    world.db.expire_all()
    assert world.db.query(DriverApplication).filter(DriverApplication.user_id == customer.id).count() == 0


def test_submission_needs_phone_and_unused_license(world):
    no_phone = world.user("CUSTOMER", with_phone=False)
    assert _submit(no_phone).status_code == 422
    driver_user = world.user("DRIVER")
    profile = world.driver_profile(driver_user)
    taken = _submit(world.user("CUSTOMER"), license_number=profile.license_number.lower())
    assert taken.status_code == 409, taken.text


def test_only_customers_submit_and_only_admin_reviews(world):
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    for role in ("ADMIN", "STAFF", "DRIVER"):
        assert _submit(world.user(role)).status_code == 403, role
    assert client.post(MINE, json=_form()).status_code == 401

    staff = world.user("STAFF")
    driver = world.user("DRIVER")
    for actor in (customer, staff, driver):
        h = headers(actor)
        assert client.get(ADMIN, headers=h).status_code == 403
        assert client.get(f"{ADMIN}/{app_id}", headers=h).status_code == 403
        assert client.post(f"{ADMIN}/{app_id}/approve", json={}, headers=h).status_code == 403
        assert client.post(f"{ADMIN}/{app_id}/reject", json={"reason": "Không đạt"}, headers=h).status_code == 403
    assert client.get(ADMIN).status_code == 401
    world.refresh(customer)
    assert customer.role == "CUSTOMER"


def test_cancel_own_pending_only(world):
    owner = world.user("CUSTOMER")
    intruder = world.user("CUSTOMER")
    app_id = _submit(owner).json()["id"]
    assert client.post(f"{MINE}/{app_id}/cancel", headers=headers(intruder)).status_code == 404
    assert client.post(f"{MINE}/{uuid.uuid4()}/cancel", headers=headers(owner)).status_code == 404
    cancelled = client.post(f"{MINE}/{app_id}/cancel", headers=headers(owner))
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
    assert client.post(f"{MINE}/{app_id}/cancel", headers=headers(owner)).status_code == 409
    # A new application is allowed after cancelling.
    assert _submit(owner).status_code == 201


# ---- ADMIN review ---------------------------------------------------------------

def test_admin_lists_filters_and_reads(world):
    admin = world.user("ADMIN")
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    listing = client.get(ADMIN, params={"status": "pending", "search": customer.email}, headers=headers(admin))
    assert listing.status_code == 200, listing.text
    items = listing.json()["items"]
    assert [i["id"] for i in items] == [app_id]
    assert items[0]["applicant_email"] == customer.email and items[0]["applicant_role"] == "CUSTOMER"
    assert client.get(ADMIN, params={"status": "WHATEVER"}, headers=headers(admin)).status_code == 422
    assert client.get(f"{ADMIN}/{app_id}", headers=headers(admin)).json()["id"] == app_id
    assert client.get(f"{ADMIN}/{uuid.uuid4()}", headers=headers(admin)).status_code == 404


def test_approve_turns_customer_into_inactive_driver_in_one_step(world):
    admin = world.user("ADMIN")
    customer = world.user("CUSTOMER")
    customer_profile = world.db.query(Customer).filter(Customer.user_id == customer.id).one()
    app_id = _submit(customer).json()["id"]

    approved = _approve(admin, app_id, note="Đủ điều kiện")
    assert approved.status_code == 200, approved.text
    body = approved.json()
    assert body["status"] == "APPROVED" and body["reviewer_name"] == admin.full_name
    assert body["reviewed_at"] and body["driver_id"]

    world.refresh(customer)
    assert customer.role == "DRIVER"
    driver = world.db.get(Driver, uuid.UUID(body["driver_id"]))
    assert driver.user_id == customer.id and driver.status == "INACTIVE"
    assert driver.license_number == body["license_number"]
    # Booking history stays: the customer profile is not removed.
    assert world.db.get(Customer, customer_profile.id) is not None

    assert "user.role_change" in _actions(world, customer.id)
    assert "driver.create" in _actions(world, driver.id)
    assert "driver_application.approve" in _actions(world, app_id)

    # The applicant (now DRIVER) still sees the decision; the new role applies at once.
    mine = client.get(f"{MINE}/me", headers=headers(customer))
    assert mine.status_code == 200 and mine.json()[0]["status"] == "APPROVED"
    assert client.get("/api/v1/customers/me", headers=headers(customer)).status_code == 403

    # INACTIVE drivers can be activated by STAFF via the existing driver API.
    activated = client.patch(f"/api/v1/drivers/{driver.id}/status", json={"status": "ACTIVE"},
                             headers=headers(world.user("STAFF")))
    assert activated.status_code == 200, activated.text


def test_approve_twice_and_reject_after_approve_are_refused(world):
    admin = world.user("ADMIN")
    app_id = _submit(world.user("CUSTOMER")).json()["id"]
    assert _approve(admin, app_id).status_code == 200
    assert _approve(admin, app_id).status_code == 409
    assert _reject(admin, app_id).status_code == 409


def test_concurrent_approvals_create_one_driver(world):
    admins = [world.user("ADMIN") for _ in range(3)]
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    barrier = Barrier(3)

    def attempt(admin):
        barrier.wait()
        return _approve(admin, app_id).status_code

    with ThreadPoolExecutor(max_workers=3) as pool:
        codes = sorted(pool.map(attempt, admins))
    assert codes == [200, 409, 409], codes
    world.db.expire_all()
    assert world.db.query(Driver).filter(Driver.user_id == customer.id).count() == 1


def test_approval_rolls_back_completely_on_failure(world):
    admin = world.user("ADMIN")
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    safe_client = TestClient(app, raise_server_exceptions=False)
    with patch("app.services.driver_application.audit.stage", side_effect=RuntimeError("boom")):
        failed = safe_client.post(f"{ADMIN}/{app_id}/approve", json={}, headers=headers(admin))
    assert failed.status_code == 500
    world.db.expire_all()
    world.refresh(customer)
    assert customer.role == "CUSTOMER"
    assert world.db.query(Driver).filter(Driver.user_id == customer.id).count() == 0
    assert world.db.get(DriverApplication, uuid.UUID(app_id)).status == "PENDING"
    assert _approve(admin, app_id).status_code == 200


def test_reject_keeps_role_and_records_reason(world):
    admin = world.user("ADMIN")
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    assert _reject(admin, app_id, reason="  ").status_code == 422
    rejected = _reject(admin, app_id)
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "REJECTED"
    assert rejected.json()["decision_reason"] == "Giấy phép chưa đủ hạng"
    assert rejected.json()["reviewer_name"] == admin.full_name
    world.refresh(customer)
    assert customer.role == "CUSTOMER"
    assert world.db.query(Driver).filter(Driver.user_id == customer.id).count() == 0
    assert "driver_application.reject" in _actions(world, app_id)
    mine = client.get(f"{MINE}/me", headers=headers(customer)).json()
    assert mine[0]["decision_reason"] == "Giấy phép chưa đủ hạng"
    # The customer may apply again after a rejection.
    assert _submit(customer).status_code == 201


def test_admin_cannot_approve_own_application(world):
    # An ADMIN cannot submit (CUSTOMER only), so self-approval is impossible:
    # an application from an account that is no longer CUSTOMER is refused.
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    customer.role = "ADMIN"
    world.db.commit()
    approve_self = _approve(customer, app_id)
    assert approve_self.status_code == 409, approve_self.text
    world.refresh(customer)
    assert world.db.query(Driver).filter(Driver.user_id == customer.id).count() == 0


def test_approve_refuses_inactive_applicant_and_deactivated_admin(world):
    admin = world.user("ADMIN")
    customer = world.user("CUSTOMER")
    app_id = _submit(customer).json()["id"]
    customer.is_active = False
    world.db.commit()
    assert _approve(admin, app_id).status_code == 409
    world.refresh(customer)
    assert customer.role == "CUSTOMER"

    other_app = _submit(world.user("CUSTOMER")).json()["id"]
    admin.is_active = False
    world.db.commit()
    assert _approve(admin, other_app).status_code == 403
