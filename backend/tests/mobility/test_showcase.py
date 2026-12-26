"""Public showcase (Smart Mobility SM-E1): approved snapshots only, allowlist fields. Runtime role."""

from __future__ import annotations

from sqlalchemy import text

from tests.mobility.conftest import client
from tests.mobility.test_reviews import _completed_ride, _review

API = "/api/v1/showcase"
PROFILES = "/api/v1/profiles"
VEHICLE_KEYS = {"id", "headline", "description", "amenities", "vehicle_type", "seat_capacity", "brand", "model",
                "manufacture_year", "rating_avg", "rating_count", "published_at", "is_demo"}


def _approve_vehicle(world, vehicle, headline="Limousine 9 chỗ"):
    admin = world.user("ADMIN")
    url = f"{PROFILES}/vehicles/{vehicle}"
    client.put(url, headers=admin.headers, json={"headline": headline, "description": "Ghế da", "amenities": ["Wi-Fi"]})
    client.post(f"{url}/submit", headers=admin.headers)
    return client.post(f"{url}/approve", headers=admin.headers).json()["id"], admin


def test_only_approved_snapshot_is_public(world):
    vehicle = world.vehicle(seats=9)
    profile_id, admin = _approve_vehicle(world, vehicle)
    listed = {v["id"]: v for v in client.get(f"{API}/vehicles").json()}
    assert profile_id in listed and set(listed[profile_id]) == VEHICLE_KEYS
    assert listed[profile_id]["headline"] == "Limousine 9 chỗ" and listed[profile_id]["rating_count"] == 0
    body = client.get(f"{API}/vehicles/{profile_id}").text
    with world.owner.connect() as o:
        plate = o.execute(text("SELECT license_plate FROM vehicles WHERE id = :v"), {"v": vehicle}).scalar()
    assert plate not in body and str(vehicle) not in body  # no plate (D-13), no internal vehicle id
    # an edit under review does not change the public version
    client.put(f"{PROFILES}/vehicles/{vehicle}", headers=admin.headers,
               json={"headline": "Bản chưa duyệt", "description": None, "amenities": []})
    assert client.get(f"{API}/vehicles/{profile_id}").json()["headline"] == "Limousine 9 chỗ"
    # a draft that was never approved is not public
    draft_vehicle = world.vehicle()
    client.put(f"{PROFILES}/vehicles/{draft_vehicle}", headers=admin.headers, json={"headline": "Nháp", "amenities": []})
    assert all(v["headline"] != "Nháp" for v in client.get(f"{API}/vehicles").json())
    # an inactive vehicle leaves the showcase
    with world.owner.begin() as o:
        o.execute(text("UPDATE vehicles SET is_active = false WHERE id = :v"), {"v": vehicle})
    assert client.get(f"{API}/vehicles/{profile_id}").status_code == 404


def test_filters(world):
    small, big = world.vehicle(seats=4), world.vehicle(seats=45)
    small_id, _ = _approve_vehicle(world, small, headline="Sedan nhỏ")
    big_id, _ = _approve_vehicle(world, big, headline="Xe đoàn lớn")
    ids = [v["id"] for v in client.get(f"{API}/vehicles", params={"seats_min": 40}).json()]
    assert big_id in ids and small_id not in ids
    ids = [v["id"] for v in client.get(f"{API}/vehicles", params={"q": "sedan"}).json()]
    assert small_id in ids and big_id not in ids


def test_ratings_and_public_reviews_carry_no_identity(world):
    net, customer, booking = _completed_ride(world)
    _review(customer, booking, comment="Xe êm, sạch")
    _review(customer, booking, subject="DRIVER", rating=4, comment="Lái cẩn thận")
    profile_id, admin = _approve_vehicle(world, net.vehicle)
    detail = client.get(f"{API}/vehicles/{profile_id}").json()
    assert detail["rating_avg"] == 5.0 and detail["rating_count"] == 1
    assert detail["reviews"] == [{"rating": 5, "comment": "Xe êm, sạch", "created_at": detail["reviews"][0]["created_at"]}]
    # driver showcase
    url = f"{PROFILES}/drivers/{net.driver}"
    client.put(url, headers=admin.headers, json={"display_name": "Anh Minh", "bio": None, "years_experience": 8, "languages": []})
    client.post(f"{url}/submit", headers=admin.headers)
    driver_profile = client.post(f"{url}/approve", headers=admin.headers).json()["id"]
    d = client.get(f"{API}/drivers/{driver_profile}").json()
    assert d["display_name"] == "Anh Minh" and d["rating_avg"] == 4.0
    assert set(d) == {"id", "display_name", "bio", "years_experience", "languages", "rating_avg", "rating_count",
                      "published_at", "reviews", "is_demo", "avatar"}
    assert d["is_demo"] is False and d["avatar"] is None  # drawings belong to demo companies only
    # a hidden review leaves the average
    review_id = client.get("/api/v1/reviews/mine", headers=customer.headers).json()
    vehicle_review = next(r["id"] for r in review_id if r["subject_type"] == "VEHICLE")
    client.post(f"/api/v1/reviews/{vehicle_review}/hide", headers=admin.headers, json={"reason": "Kiểm tra ẩn"})
    detail = client.get(f"{API}/vehicles/{profile_id}").json()
    assert detail["rating_count"] == 0 and detail["reviews"] == []


def test_other_company_profiles_are_not_in_the_public_showcase(world):
    admin_b = world.user("ADMIN", org="b")
    vehicle_b = world.vehicle(org="b")
    url = f"{PROFILES}/vehicles/{vehicle_b}"
    client.put(url, headers=admin_b.headers, json={"headline": "Xe công ty B", "amenities": []})
    client.post(f"{url}/submit", headers=admin_b.headers)
    profile_b = client.post(f"{url}/approve", headers=admin_b.headers).json()["id"]
    assert profile_b not in [v["id"] for v in client.get(f"{API}/vehicles").json()]
    assert client.get(f"{API}/vehicles/{profile_b}").status_code == 404
