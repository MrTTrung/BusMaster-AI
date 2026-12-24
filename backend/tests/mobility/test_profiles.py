"""Driver and vehicle profiles with ADMIN approval (Smart Mobility SM-D2). Runtime role."""

from __future__ import annotations

from sqlalchemy import text

from tests.mobility.conftest import client

API = "/api/v1/profiles"
VEHICLE = {"headline": "Limousine 9 chỗ", "description": "Ghế da, cổng sạc", "amenities": ["Wi-Fi", "Nước uống"]}


def test_vehicle_profile_workflow_keeps_the_approved_version(world):
    admin, staff = world.user("ADMIN"), world.user("STAFF")
    vehicle = world.vehicle()
    url = f"{API}/vehicles/{vehicle}"
    assert client.get(url, headers=staff.headers).status_code == 404  # not created yet
    r = client.put(url, headers=staff.headers, json={"description": "Chưa có tiêu đề"})
    assert r.status_code == 200 and r.json()["status"] == "DRAFT" and r.json()["published"] is None
    assert client.post(f"{url}/submit", headers=staff.headers).status_code == 422  # headline required
    client.put(url, headers=staff.headers, json=VEHICLE)
    assert client.post(f"{url}/submit", headers=staff.headers).json()["status"] == "PENDING_REVIEW"
    assert client.post(f"{url}/approve", headers=staff.headers).status_code == 403
    approved = client.post(f"{url}/approve", headers=admin.headers).json()
    assert approved["status"] == "APPROVED" and approved["published"]["headline"] == "Limousine 9 chỗ"
    assert approved["has_unpublished_changes"] is False
    # an edit is reviewed again; the approved snapshot stays until then
    edited = client.put(url, headers=staff.headers, json={**VEHICLE, "headline": "Limousine VIP"}).json()
    assert edited["status"] == "PENDING_REVIEW" and edited["published"]["headline"] == "Limousine 9 chỗ"
    assert edited["has_unpublished_changes"] is True
    assert client.post(f"{url}/reject", headers=admin.headers, json={"reason": "x"}).status_code == 422
    rejected = client.post(f"{url}/reject", headers=admin.headers, json={"reason": "Tên quá chung chung"}).json()
    assert rejected["status"] == "REJECTED" and rejected["review_note"] == "Tên quá chung chung"
    assert rejected["published"]["headline"] == "Limousine 9 chỗ"
    assert client.post(f"{url}/approve", headers=admin.headers).status_code == 409
    # saving the same content does not trigger a review
    again = client.put(url, headers=staff.headers, json={**VEHICLE, "headline": "Limousine VIP"}).json()
    assert again["status"] == "REJECTED"
    assert client.put(url, headers=staff.headers, json={**VEHICLE, "headline": "Limousine 9 chỗ VIP"}).json()["status"] == "DRAFT"
    with world.owner.connect() as o:
        actions = [r[0] for r in o.execute(text(
            "SELECT action FROM audit_logs WHERE target_type = 'vehicle_profiles' AND target_id = :t ORDER BY occurred_at"),
            {"t": approved["id"]})]
    assert actions == ["vehicle_profile.create", "vehicle_profile.update", "vehicle_profile.submit",
                       "vehicle_profile.approve", "vehicle_profile.update", "vehicle_profile.reject",
                       "vehicle_profile.update"]


def test_public_text_refuses_contact_data(world):
    staff = world.user("STAFF")
    url = f"{API}/vehicles/{world.vehicle()}"
    for bad in ({"description": "Gọi 0901 234 567"}, {"headline": "mail: nhaxe@example.com"},
                {"amenities": ["Hotline 0909.123.456"]}, {"amenities": ["x" * 61]},
                {"amenities": [f"a{i}" for i in range(21)]}, {"plate": "51B"}):
        assert client.put(url, headers=staff.headers, json={**VEHICLE, **bad}).status_code == 422, bad
    ok = client.put(url, headers=staff.headers, json={**VEHICLE, "amenities": [" Wi-Fi ", "wi-fi", "Chăn"]}).json()
    assert ok["content"]["amenities"] == ["Wi-Fi", "Chăn"]


def test_driver_edits_only_their_own_profile(world):
    admin = world.user("ADMIN")
    account, driver_id = world.driver()
    other_account, other_driver = world.driver()
    body = {"display_name": "Anh Minh", "bio": "12 năm lái xe khách", "years_experience": 12, "languages": ["Tiếng Việt"]}
    r = client.put(f"{API}/me/driver", headers=account.headers, json=body)
    assert r.status_code == 200 and r.json()["subject_id"] == str(driver_id)
    assert client.post(f"{API}/me/driver/submit", headers=account.headers).json()["status"] == "PENDING_REVIEW"
    assert client.get(f"{API}/me/driver", headers=other_account.headers).status_code == 404
    assert client.put(f"{API}/drivers/{other_driver}", headers=account.headers, json=body).status_code == 403
    assert client.post(f"{API}/drivers/{driver_id}/approve", headers=account.headers).status_code == 403
    assert client.put(f"{API}/me/driver", headers=account.headers, json={**body, "years_experience": 61}).status_code == 422
    assert client.post(f"{API}/drivers/{driver_id}/approve", headers=admin.headers).json()["status"] == "APPROVED"
    queue = client.get(f"{API}/drivers", headers=admin.headers, params={"status": "APPROVED"}).json()
    assert str(driver_id) in [p["subject_id"] for p in queue]
    for role in ("CUSTOMER",):
        assert client.get(f"{API}/vehicles", headers=world.user(role).headers).status_code == 403
        assert client.get(f"{API}/me/driver", headers=world.user(role).headers).status_code == 403


def test_profiles_are_isolated_per_company(world):
    staff = world.user("STAFF")
    vehicle = world.vehicle()
    client.put(f"{API}/vehicles/{vehicle}", headers=staff.headers, json=VEHICLE)
    admin_b = world.user("ADMIN", org="b")
    assert client.get(f"{API}/vehicles/{vehicle}", headers=admin_b.headers).status_code == 404
    assert client.put(f"{API}/vehicles/{vehicle}", headers=admin_b.headers, json=VEHICLE).status_code == 404
    assert str(vehicle) not in [p["subject_id"] for p in client.get(f"{API}/vehicles", headers=admin_b.headers).json()]
