"""SM-K: 409/422 keep their detail and gain a stable code and a Vietnamese message."""

import asyncio
import json
import pathlib
import re

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy.exc import DataError

from app.core import errors
from app.main import app

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def test_known_details_are_translated():
    assert errors.translate(409, "Demo data cannot be booked") == (
        "DEMO_NOT_BOOKABLE", "Đây là dữ liệu demo: không thể đặt vé hay giao dịch.")
    assert errors.translate(409, "Stop BX-A is not approved") == ("STOP_NOT_APPROVED", "Điểm dừng BX-A chưa được duyệt.")
    assert errors.translate(409, "A CANCELLED trip cannot be started") == (
        "STATUS_TRANSITION", "Không thể thực hiện thao tác này với chuyến ở trạng thái CANCELLED.")
    assert errors.translate(409, "A BOOKED booking cannot change to COMPLETED")[0] == "STATUS_TRANSITION"
    assert errors.translate(409, "This driver still has 2 unfinished trip(s); reassign or complete them first")[1] == (
        "Tài xế còn 2 chuyến chưa xong: hãy phân công lại hoặc hoàn thành trước.")
    assert errors.translate(409, "Not enough seats on this part of the trip: 2 left")[1] == "Không đủ ghế trên chặng này: còn 2 ghế."


def test_vietnamese_structured_and_unknown_details():
    assert errors.translate(409, "Trùng giờ: xe 51B đang chạy") == ("CONFLICT", "Trùng giờ: xe 51B đang chạy")
    assert errors.translate(409, {"code": "pii_review_required", "message": "Cần xác nhận"}) == ("PII_REVIEW_REQUIRED", "Cần xác nhận")
    assert errors.translate(422, "Something nobody translated") == errors.GENERIC[422]
    assert errors.translate(409, None) == errors.GENERIC[409]


MARKER = re.compile(r"HTTP_409_CONFLICT|HTTP_422_UNPROCESSABLE_ENTITY|status_code\s*=\s*(?:409|422)|\bconflict\(|\bunprocessable\(|\b_?commit\(")
STRING = re.compile(r'(f?)"((?:\\.|[^"\\])*)"')


NOT_DETAILS = {"SM-A2: ADMIN assigns a STAFF account to an active branch of the company."}  # a docstring


def _details_in_code():
    """First string literal after a 409/422 marker (same line or the next three)."""
    found = set()
    for path in APP.rglob("*.py"):
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            marker = MARKER.search(line)
            if not marker:
                continue
            rest = " ".join([line[marker.end():], *lines[i + 1:i + 4]])
            for prefix, text in STRING.findall(rest):
                if " " in text and len(text) > 8:
                    found.add((path.relative_to(APP).as_posix(), prefix, text))
                    break
    return found


def test_every_literal_409_422_detail_in_the_code_has_a_translation():
    details = _details_in_code()
    assert len(details) > 100  # the scan really reads the code
    missing = sorted(f"{where}: {text}" for where, prefix, text in details
                     if not prefix and text not in NOT_DETAILS and not errors._VIETNAMESE.search(text)
                     and errors.translate(409, text) == errors.GENERIC[409])
    assert not missing, missing


# ---- text no response or database can carry (SM-VERIFY SMV-3) --------------------------------
RAW = {"Content-Type": "application/json"}
LEAK = re.compile(r"Traceback|psycopg|sqlalchemy|site-packages|File \\?\"|\[SQL|SELECT |INSERT ", re.I)
UNREADABLE = {
    "half a surrogate pair": (b'{"email": 1, "password": "a\\ud800b", "body": "\\udfff", "full_name": "\\ud800"}', RAW),
    "surrogate in a field name": (b'{"\\ud800": {"\\udfff": 1}}', RAW),
    "NaN and Infinity": (b'{"email": NaN, "password": [Infinity, -Infinity], "body": NaN}', RAW),
    "bytes that are not text": (b"\xff\xfe\x00\x81", {"Content-Type": "text/plain"}),
    "nested too deeply": (b"[" * 900 + b"]" * 900, RAW),
}


@pytest.fixture(scope="module")
def quiet_client():
    """Answers like the real server: an unhandled exception becomes a 500 instead of failing the test client."""
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("case", UNREADABLE)
def test_unreadable_input_is_a_validation_error_on_every_open_endpoint(quiet_client, case):
    content, headers = UNREADABLE[case]
    for path in ("/auth/login", "/auth/register"):
        r = quiet_client.post(f"/api/v1{path}", content=content, headers=headers)
        assert r.status_code == 422, (path, r.status_code, r.text[:200])
        data = r.json()  # the answer itself is valid UTF-8 JSON
        assert data["code"] == "VALIDATION_ERROR" and data["message"] and not LEAK.search(r.text)


def test_invalid_utf8_in_json_stays_a_400(quiet_client):
    assert quiet_client.post("/api/v1/auth/login", content=b'{"email": "\xff"}', headers=RAW).status_code == 400


def test_an_ordinary_validation_error_is_echoed_unchanged(quiet_client):
    sent = {"email": "không phải email", "password": "Mật khẩu 😀"}
    item = quiet_client.post("/api/v1/auth/login", json=sent).json()["detail"][0]
    assert item["loc"] == ["body", "email"] and item["input"] == sent["email"] and item["msg_vi"]


def _answer(handler, exc):
    request = Request({"type": "http", "method": "POST", "path": "/x", "headers": []})
    return asyncio.run(handler(request, exc))


class _DriverError(Exception):
    def __init__(self, text, sqlstate=None):
        super().__init__(text)
        self.sqlstate = sqlstate


@pytest.mark.parametrize("orig", [_DriverError("PostgreSQL text fields cannot contain NUL (0x00) bytes"),
                                  _DriverError("invalid byte sequence", "22021"), _DriverError("unsupported Unicode escape", "22P05")])
def test_text_the_database_refuses_is_a_422_without_the_sql(orig, caplog):
    r = _answer(errors.unstorable_text_handler, DataError("INSERT INTO users VALUES (secret)", {"p": "secret"}, orig))
    assert r.status_code == 422 and json.loads(r.body)["code"] == "INVALID_TEXT"
    assert b"secret" not in r.body and not LEAK.search(r.body.decode()) and "secret" not in caplog.text


def test_other_data_and_encoding_errors_are_not_hidden():
    for exc in (DataError("SELECT 1", {}, _DriverError("bigint out of range", "22003")), DataError("SELECT 1", {}, _DriverError("something else")),
                UnicodeEncodeError("ascii", "é", 0, 1, "ordinal not in range(128)")):
        with pytest.raises(type(exc)):
            _answer(errors.unstorable_text_handler, exc)
    assert _answer(errors.unstorable_text_handler, UnicodeEncodeError("utf-8", "\ud800", 0, 1, "surrogates not allowed")).status_code == 422


def test_http_errors_keep_status_headers_and_detail():
    r = _answer(errors.http_exception_handler, HTTPException(401, "Incorrect email or password", headers={"WWW-Authenticate": "Bearer"}))
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
    assert json.loads(r.body)["detail"] == "Incorrect email or password" and json.loads(r.body)["code"] == "INVALID_CREDENTIALS"
    assert json.loads(_answer(errors.http_exception_handler, HTTPException(409, "tên \ud800")).body)["detail"] == "tên \ufffd"
    assert json.loads(_answer(errors.http_exception_handler, HTTPException(400, "tên \ud800")).body) == {"detail": "tên \ufffd"}
