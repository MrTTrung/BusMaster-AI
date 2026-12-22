"""TASK 21 (option B): ADMIN role changes with a reason, and how they affect
driver and customer profiles (owner decisions 2026-12-22)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.driver import Driver
from app.models.driver_application import DriverApplication
from tests.api.account_factory import AccountWorld, headers

client = TestClient(app)
USERS = "/api/v1/users"
REASON = "Điều chỉnh theo yêu cầu quản lý"


@pytest.fixture
def world():
    w = AccountWorld()
    yield w
    w.cleanup()


def _change(admin, user, role, reason=REASON):
    body = {"role": role}
    if reason is not None:
        body["role_change_reason"] = reason
    return client.put(f"{USERS}/{user.id}", json=body, headers=headers(admin))


@pytest.mark.parametrize("reason", [None, "", "   ", "abc"])
def test_reason_is_required(world, reason):
    admin = world.user("ADMIN")
    staff = world.user("STAFF")
    assert _change(admin, staff, "DRIVER", reason).status_code == 422
    world.refresh(staff)
    assert staff.role == "STAFF"


def test_role_change_is_audited_with_reason(world):
    admin = world.user("ADMIN")
    staff = world.user("STAFF")
    assert _change(admin, staff, "DRIVER").status_code == 200
    world.db.expire_all()
    log = world.db.query(AuditLog).filter(
        AuditLog.action == "user.role_change", AuditLog.target_id == str(staff.id)).one()
    assert log.actor_user_id == admin.id
    assert REASON in str(log.changes) and "DRIVER" in str(log.changes)


def test_non_admin_cannot_change_roles(world):
    target = world.user("CUSTOMER")
    for role in ("STAFF", "DRIVER", "CUSTOMER"):
        actor = world.user(role)
        assert _change(actor, target, "ADMIN").status_code == 403
    # A customer cannot raise their own role through the profile API either.
    assert client.patch("/api/v1/customers/me", json={"role": "ADMIN"}, headers=headers(target)).status_code == 422
    world.refresh(target)
    assert target.role == "CUSTOMER"


def test_admin_cannot_change_own_role(world):
    admin = world.user("ADMIN")
    world.user("ADMIN")
    assert _change(admin, admin, "STAFF").status_code == 409


def test_customer_to_staff_keeps_customer_profile_and_cancels_pending_application(world):
    admin = world.user("ADMIN")
    customer = world.user("CUSTOMER")
    profile = world.db.query(Customer).filter(Customer.user_id == customer.id).one()
    pending = client.post("/api/v1/driver-applications", json={
        "license_number": f"PYT21-{uuid.uuid4().hex[:8]}", "license_class": "D",
        "license_expiry": "2035-01-01", "experience_years": 2,
    }, headers=headers(customer))
    assert pending.status_code == 201, pending.text

    assert _change(admin, customer, "STAFF").status_code == 200
    world.db.expire_all()
    assert world.db.get(Customer, profile.id).user_id == customer.id
    application = world.db.get(DriverApplication, uuid.UUID(pending.json()["id"]))
    assert application.status == "CANCELLED" and application.reviewed_by == admin.id


def test_staff_to_customer_creates_customer_profile(world):
    admin = world.user("ADMIN")
    staff = world.user("STAFF")
    assert _change(admin, staff, "CUSTOMER").status_code == 200
    world.db.expire_all()
    profile = world.db.query(Customer).filter(Customer.user_id == staff.id).one()
    assert profile.phone == staff.phone
    assert client.get("/api/v1/customers/me", headers=headers(staff)).status_code == 200

    no_phone = world.user("STAFF", with_phone=False)
    assert _change(admin, no_phone, "CUSTOMER").status_code == 422
    world.refresh(no_phone)
    assert no_phone.role == "STAFF"


def test_driver_with_unfinished_trip_cannot_leave_driver_role(world):
    admin = world.user("ADMIN")
    driver_user = world.user("DRIVER")
    driver = world.driver_profile(driver_user)
    trip = world.trip_for(driver, status="STARTED")
    blocked = _change(admin, driver_user, "STAFF")
    assert blocked.status_code == 409 and "unfinished" in blocked.json()["detail"]
    world.refresh(driver_user)
    world.refresh(driver)
    assert driver_user.role == "DRIVER" and driver.status == "ACTIVE"

    trip.status = "COMPLETED"
    world.db.commit()
    assert _change(admin, driver_user, "STAFF").status_code == 200


def test_driver_demotion_keeps_profile_inactive_and_reactivates_on_return(world):
    admin = world.user("ADMIN")
    driver_user = world.user("DRIVER")
    driver = world.driver_profile(driver_user)
    world.trip_for(driver, status="COMPLETED")

    assert _change(admin, driver_user, "CUSTOMER").status_code == 200
    world.refresh(driver)
    assert driver.status == "INACTIVE" and driver.user_id == driver_user.id

    # The kept profile cannot be activated while the account is not DRIVER,
    # and it cannot be scheduled.
    staff_h = headers(world.user("STAFF"))
    assert client.patch(f"/api/v1/drivers/{driver.id}/status", json={"status": "ACTIVE"},
                        headers=staff_h).status_code == 409

    assert _change(admin, driver_user, "DRIVER").status_code == 200
    world.refresh(driver)
    assert driver.status == "ACTIVE"
    world.db.expire_all()
    assert world.db.query(Driver).filter(Driver.user_id == driver_user.id).count() == 1


def test_kept_profile_of_former_driver_cannot_be_scheduled(world):
    admin = world.user("ADMIN")
    driver_user = world.user("DRIVER")
    driver = world.driver_profile(driver_user)
    finished = world.trip_for(driver, status="COMPLETED")
    assert _change(admin, driver_user, "STAFF").status_code == 200
    # Even if the profile row were ACTIVE, a non-DRIVER account is refused.
    driver.status = "ACTIVE"
    world.db.commit()
    response = client.post("/api/v1/trips", json={
        "booking_id": str(finished.booking_id), "vehicle_id": str(finished.vehicle_id),
        "driver_id": str(driver.id), "status": "PLANNED",
    }, headers=headers(world.user("STAFF")))
    assert response.status_code == 409, response.text
    assert "no longer a DRIVER" in response.json()["detail"]


def test_admin_can_demote_another_admin(world):
    admin = world.user("ADMIN")
    other = world.user("ADMIN")
    assert _change(admin, other, "STAFF").status_code == 200
    world.refresh(other)
    assert other.role == "STAFF"


def test_admin_update_refuses_phone_of_another_account(world):
    admin = world.user("ADMIN")
    staff = world.user("STAFF")
    other = world.user("CUSTOMER")
    same = "+84" + other.phone[1:]  # canonical form equals other's phone
    response = client.put(f"{USERS}/{staff.id}", json={"phone": same}, headers=headers(admin))
    assert response.status_code == 409, response.text
    world.refresh(staff)
    assert staff.phone != same


def test_create_still_refuses_customer_role(world):
    admin = world.user("ADMIN")
    response = client.post(USERS, json={
        "full_name": "Không Được", "email": f"x.{uuid.uuid4().hex[:8]}@pytest-t21.example.com",
        "phone": "0900000001", "role": "CUSTOMER", "password": "Pytest-T21-Passw0rd",
    }, headers=headers(admin))
    assert response.status_code == 422
