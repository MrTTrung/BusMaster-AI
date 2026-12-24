"""SM-K: the 409/422 envelope as clients receive it. Runtime role."""

from __future__ import annotations

import uuid

from tests.mobility.conftest import client


def test_conflict_and_business_422_keep_detail_and_add_code_and_message(world):
    branch = world.branch("errors")
    staff = world.user("STAFF", branch=branch)
    body = {"code": f"PYM-{uuid.uuid4().hex[:6]}", "name": "Bến lỗi", "address": "Địa chỉ"}
    assert client.post("/api/v1/mobility/stops", headers=staff.headers, json=body).status_code == 201
    dup = client.post("/api/v1/mobility/stops", headers=staff.headers, json=body)
    assert dup.status_code == 409 and dup.json() == {
        "detail": "A stop with this code already exists", "code": "DUPLICATE_STOP_CODE", "message": "Đã có điểm dừng cùng mã."}
    driver, _ = world.driver()
    post = client.post("/api/v1/blog/posts", headers=driver.headers,
                       json={"title": "Bài lỗi", "body": "x [[BIÊN TẬP: y]]"}).json()["id"]
    refused = client.post(f"/api/v1/blog/posts/{post}/submit", headers=driver.headers)
    assert refused.status_code == 422
    assert refused.json()["code"] == "EDITORIAL_NOTES_LEFT" and refused.json()["detail"].startswith("Remove the editorial notes")
    assert "BIÊN TẬP" in refused.json()["message"]


def test_validation_errors_keep_items_and_add_vietnamese(world):
    staff = world.user("STAFF", branch=world.branch("errors-v"))
    r = client.post("/api/v1/mobility/stops", headers=staff.headers, json={"code": "", "address": "x", "photo": "y"})
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"
    items = {tuple(i["loc"]): i for i in r.json()["detail"]}
    assert {"loc", "msg", "type", "msg_vi"} <= set(items[("body", "name")])  # debug fields kept
    assert items[("body", "name")]["msg_vi"] == "Bắt buộc nhập."
    assert items[("body", "code")]["msg_vi"] == "Quá ngắn (tối thiểu 1 ký tự)."
    assert items[("body", "photo")]["msg_vi"] == "Trường này không được chấp nhận."
    assert r.json()["message"].startswith("Dữ liệu gửi lên không hợp lệ: ")


def test_other_statuses_are_unchanged(world):
    staff = world.user("STAFF", branch=world.branch("errors-404"))
    r = client.get(f"/api/v1/mobility/stops/{uuid.uuid4()}", headers=staff.headers)
    assert r.status_code == 404 and set(r.json()) == {"detail"}
    assert client.get("/api/v1/mobility/stops").json() == {"detail": "Not authenticated"}
