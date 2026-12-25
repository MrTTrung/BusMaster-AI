"""Blog (Smart Mobility SM-F1, BR-25): review workflow, public snapshot, bookmarks. Runtime role."""

from __future__ import annotations

from tests.mobility.conftest import client, tok

API = "/api/v1/blog"


def _category(world, name=None):
    r = client.post(f"{API}/categories", headers=world.user("STAFF").headers, json={"name": name or f"PYM Tin {tok()}"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _post(author, title="Kinh nghiệm đi đêm", body="Nội dung bài", category=None):
    r = client.post(f"{API}/posts", headers=author.headers,
                    json={"title": title, "excerpt": "Tóm tắt", "body": body, "category_id": category})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _public_ids(**params):
    return [p["id"] for p in client.get(f"{API}/public/posts", params=params).json()]


def test_driver_submits_staff_publishes_and_only_the_snapshot_is_public(world):
    driver, _ = world.driver()
    staff, admin = world.user("STAFF"), world.user("ADMIN")
    category = _category(world)
    post = _post(driver, category=category)
    assert post not in _public_ids()  # a draft is not public
    assert client.post(f"{API}/posts/{post}/approve", headers=staff.headers).status_code == 409  # not submitted
    assert client.post(f"{API}/posts/{post}/approve", headers=driver.headers).status_code == 403  # a driver cannot publish
    assert client.post(f"{API}/posts/{post}/submit", headers=driver.headers).json()["status"] == "PENDING_REVIEW"
    assert post not in _public_ids()
    published = client.post(f"{API}/posts/{post}/approve", headers=staff.headers).json()
    assert published["status"] == "PUBLISHED" and published["published"]["title"] == "Kinh nghiệm đi đêm"
    detail = client.get(f"{API}/public/posts/{post}").json()
    assert set(detail) == {"id", "title", "excerpt", "category", "published_at", "body", "operator"}  # no author identity
    assert detail["operator"] is None  # names a company on the demo network only
    assert detail["category"]["id"] == category and detail["body"] == "Nội dung bài"
    assert post in _public_ids(category_id=category) and post in _public_ids(q="đi đêm")
    assert post not in _public_ids(q="không có")
    # an edit goes back to review; the published version stays public
    edited = client.put(f"{API}/posts/{post}", headers=driver.headers,
                        json={"title": "Bản sửa chưa duyệt", "body": "Mới", "category_id": category}).json()
    assert edited["status"] == "PENDING_REVIEW" and edited["has_unpublished_changes"]
    assert client.get(f"{API}/public/posts/{post}").json()["title"] == "Kinh nghiệm đi đêm"
    rejected = client.post(f"{API}/posts/{post}/reject", headers=staff.headers, json={"reason": "Cần viết rõ hơn"}).json()
    assert rejected["status"] == "REJECTED" and rejected["review_note"] == "Cần viết rõ hơn"
    assert client.get(f"{API}/public/posts/{post}").json()["title"] == "Kinh nghiệm đi đêm"
    # an approved edit replaces the public version
    client.put(f"{API}/posts/{post}", headers=driver.headers, json={"title": "Bản sửa đã duyệt", "body": "Mới hơn", "category_id": category})
    client.post(f"{API}/posts/{post}/submit", headers=driver.headers)
    assert client.post(f"{API}/posts/{post}/approve", headers=staff.headers).json()["has_unpublished_changes"] is False
    assert client.get(f"{API}/public/posts/{post}").json()["title"] == "Bản sửa đã duyệt"
    # only ADMIN takes a published post down
    assert client.post(f"{API}/posts/{post}/take-down", headers=staff.headers, json={"reason": "Vi phạm quy định"}).status_code == 403
    assert client.post(f"{API}/posts/{post}/take-down", headers=admin.headers, json={"reason": "Vi phạm quy định"}).status_code == 200
    assert client.get(f"{API}/public/posts/{post}").status_code == 404


def test_only_the_author_edits_and_drivers_see_only_their_own(world):
    driver, _ = world.driver()
    other_driver, _ = world.driver()
    staff = world.user("STAFF")
    post = _post(driver)
    body = {"title": "Sửa trộm", "body": "x"}
    assert client.put(f"{API}/posts/{post}", headers=other_driver.headers, json=body).status_code == 404
    assert client.put(f"{API}/posts/{post}", headers=staff.headers, json=body).status_code == 404
    assert client.post(f"{API}/posts/{post}/submit", headers=other_driver.headers).status_code == 404
    assert client.get(f"{API}/posts/{post}", headers=other_driver.headers).status_code == 404
    assert client.get(f"{API}/posts/{post}", headers=staff.headers).status_code == 200  # reviewers read
    assert client.get(f"{API}/posts", headers=driver.headers).status_code == 403  # the review queue is staff only
    customer, _ = world.customer()
    assert client.post(f"{API}/posts", headers=customer.headers, json=body).status_code == 403
    # submit needs a body; unknown fields are refused (no image URL)
    empty = _post(driver, body="")
    assert client.post(f"{API}/posts/{empty}/submit", headers=driver.headers).status_code == 422
    assert client.post(f"{API}/posts", headers=driver.headers, json={**body, "image_url": "http://x"}).status_code == 422


def test_categories_unique_and_inactive_cannot_be_used(world):
    staff, driver = world.user("STAFF"), world.driver()[0]
    name = f"PYM Mẹo {tok()}"
    category = _category(world, name)
    assert client.post(f"{API}/categories", headers=staff.headers, json={"name": name.upper()}).status_code == 409
    assert client.post(f"{API}/categories", headers=driver.headers, json={"name": f"PYM {tok()}"}).status_code == 403
    client.put(f"{API}/categories/{category}", headers=staff.headers, json={"name": name, "is_active": False})
    assert category not in [c["id"] for c in client.get(f"{API}/public/categories").json()]
    r = client.post(f"{API}/posts", headers=driver.headers, json={"title": "Bài mới", "body": "x", "category_id": category})
    assert r.status_code == 422


def test_bookmarks_only_published_and_per_user(world):
    author, staff = world.user("STAFF"), world.user("STAFF")
    customer, _ = world.customer()
    other, _ = world.customer()
    post = _post(author)
    assert client.put(f"{API}/bookmarks/{post}", headers=customer.headers).status_code == 404  # not published
    client.post(f"{API}/posts/{post}/submit", headers=author.headers)
    client.post(f"{API}/posts/{post}/approve", headers=staff.headers)
    assert client.put(f"{API}/bookmarks/{post}", headers=customer.headers).status_code == 204
    assert client.put(f"{API}/bookmarks/{post}", headers=customer.headers).status_code == 204  # idempotent
    assert [p["id"] for p in client.get(f"{API}/bookmarks", headers=customer.headers).json()] == [post]
    assert client.get(f"{API}/bookmarks", headers=other.headers).json() == []
    assert client.delete(f"{API}/bookmarks/{post}", headers=customer.headers).status_code == 204
    assert client.get(f"{API}/bookmarks", headers=customer.headers).json() == []


def test_other_company_posts_are_isolated(world):
    author_b, admin_b = world.user("STAFF", org="b"), world.user("ADMIN", org="b")
    post_b = _post(author_b, title="Bài công ty B")
    client.post(f"{API}/posts/{post_b}/submit", headers=author_b.headers)
    assert client.post(f"{API}/posts/{post_b}/approve", headers=admin_b.headers).status_code == 200
    assert post_b not in _public_ids()  # the public site is the public company only
    assert client.get(f"{API}/public/posts/{post_b}").status_code == 404
    staff_a = world.user("STAFF")
    assert client.get(f"{API}/posts/{post_b}", headers=staff_a.headers).status_code == 404
    assert client.post(f"{API}/posts/{post_b}/reject", headers=staff_a.headers, json={"reason": "Không được phép"}).status_code == 404
    customer, _ = world.customer()
    assert client.put(f"{API}/bookmarks/{post_b}", headers=customer.headers).status_code == 404
