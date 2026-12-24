"""SM-K: 409/422 keep their detail and gain a stable code and a Vietnamese message."""

import pathlib
import re

from app.core import errors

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
