"""The Vietnamese error envelope (SM-K 409/422, then 401/403/404/429) as clients receive it. Runtime role."""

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


def test_401_403_404_carry_a_vietnamese_message_and_keep_detail(world):
    staff = world.user("STAFF", branch=world.branch("errors-404"))
    r = client.get(f"/api/v1/mobility/stops/{uuid.uuid4()}", headers=staff.headers)
    assert r.status_code == 404 and r.json() == {
        "detail": "Stop not found", "code": "STOP_NOT_FOUND",
        "message": "Không tìm thấy điểm dừng, hoặc điểm dừng nằm ngoài phạm vi bạn được xem."}
    assert client.get("/api/v1/mobility/stops").json() == {
        "detail": "Not authenticated", "code": "UNAUTHENTICATED", "message": "Bạn cần đăng nhập để tiếp tục."}
    r = client.get("/api/v1/users", headers=staff.headers)  # ADMIN only
    assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN"
    assert r.json()["detail"] == "Insufficient permissions" and r.json()["message"] == "Bạn không có quyền thực hiện thao tác này."
    wrong = client.post("/api/v1/auth/login", json={"email": "nobody-errors@example.com", "password": "wrong-password-1"})
    assert wrong.status_code == 401 and wrong.json()["message"] == "Email hoặc mật khẩu không đúng."


def test_translate_404_and_unknown_texts():
    from app.core.errors import translate
    assert translate(404, "Vehicles not found") == ("VEHICLE_NOT_FOUND", "Không tìm thấy xe, hoặc xe nằm ngoài phạm vi bạn được xem.")
    assert translate(404, "Price rule not found")[0] == "PRICE_RULE_NOT_FOUND"
    assert translate(404, "Spaceship not found")[0] == "NOT_FOUND"  # unknown thing: generic sentence
    assert translate(404, "Không tìm thấy đơn") == ("NOT_FOUND", "Không tìm thấy đơn")  # already Vietnamese: kept
    assert translate(403, "Some new English reason") == ("FORBIDDEN", "Bạn không có quyền thực hiện thao tác này.")
    assert translate(429, "Bạn đã đăng ký quá nhiều lần. Vui lòng thử lại sau.")[1].startswith("Bạn đã đăng ký")
