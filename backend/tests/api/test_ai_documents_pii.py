"""TASK 26 ISSUE-03: personal-data minimisation for document excerpts.

MOCK NOTICE: the AI provider is DocFake; no real service is called. The rules
are deterministic and cannot recognise every name or address: these tests
check what is masked, that what is *not* recognised is held back for the
user's review (never sent silently), and that nothing is logged.
"""

import logging

import pytest

from app.services.ai.documents.pii import redact, review
from app.services.ai.documents.store import document_store, upload_limiter
from tests.api.test_ai_documents import BASE, DocFake, upload
from tests.api.test_ai_smart_booking import _h, _use, client, env  # noqa: F401


@pytest.fixture(autouse=True)
def _clean_store():
    document_store.clear()
    upload_limiter.clear()
    yield
    document_store.clear()
    upload_limiter.clear()


# --- rules -----------------------------------------------------------------------

@pytest.mark.parametrize("text, gone, kinds", [
    # Vietnamese names with diacritics: labelled, titled, family-name led
    ("Người liên hệ: Nguyễn Văn An, điện thoại 0912345678", ["Nguyễn Văn An", "0912345678"], {"name", "phone"}),
    ("Hôm qua chị Trần Thị Bích Ngọc gọi báo. Phạm Minh Tuấn đã xử lý.", ["Trần Thị Bích Ngọc", "Phạm Minh Tuấn"], {"name"}),
    ("Ông Lê Văn Hùng ký biên bản", ["Lê Văn Hùng"], {"name"}),
    # English names: labelled or titled
    ("Contact: John Smith. Mr. Robert Brown approved.", ["John Smith", "Robert Brown"], {"name"}),
    # Vietnamese addresses
    ("Địa chỉ: 12 Lê Lợi, Phường Bến Nghé, Quận 1, TP.HCM", ["12 Lê Lợi", "Bến Nghé"], {"address"}),
    ("Đón tại 34/5 đường Nguyễn Trãi, Q.5", ["34/5", "Nguyễn Trãi"], {"address"}),
    ("Nhà ở số 7 ngõ 12 Láng Hạ, Đống Đa.", ["ngõ 12", "Láng Hạ", "Đống Đa"], {"address"}),
    # Foreign addresses
    ("Ship to 221B Baker Street, London NW1 6XE.", ["221B Baker Street", "NW1 6XE"], {"address"}),
    ("Office: 350 Fifth Avenue, Apt 12", ["350 Fifth Avenue", "Apt 12"], {"address"}),
    ("Seoul: 테헤란로 152 / Teheran-ro 152", ["테헤란로 152", "Teheran-ro 152"], {"address"}),
    # E-mail, phone (VN and international), ID numbers
    ("Email an.nguyen@example.com, +44 20 7946 0958, +84 912 345 678, CCCD 001203004567",
     ["an.nguyen@example.com", "7946", "912 345 678", "001203004567"], {"email", "phone", "id_number"}),
    # Table columns under a name / address header
    ("[Tiêu đề] Mã | Họ tên | Địa chỉ | Số ghế\nT1 | Lò Thị Mỷ | Bản Mường, Sơn La | 29",
     ["Lò Thị Mỷ", "Bản Mường"], {"name", "address"}),
])
def test_rules_mask_names_addresses_contacts(text, gone, kinds):
    result = redact(text)
    for value in gone:
        assert value not in result.text, (value, result.text)
    assert kinds <= {k for k, n in result.counts.items() if n}


def test_fleet_wording_is_not_mangled():
    text = "Xe 29 Chỗ và 45 Coach chạy tuyến Hà Nội – Hải Phòng. Đón ở Bến xe Mỹ Đình, đi Hồ Chí Minh. Đường Nguyễn Huệ đông xe."
    result = redact(text)
    assert result.text == text and result.total == 0
    assert review(result.text) == []


def test_unrecognised_names_are_reported_for_review_not_claimed_masked():
    text = "Yesterday Marco Rossi and Lò Văn Pắng reported a flat tyre; khách Emily Clark đi cùng."
    result = redact(text)
    flagged = review(result.text)
    # These are not caught by the rules (no title, label or known family name)...
    assert "Marco Rossi" in result.text and "Emily Clark" in result.text
    # ...so they must be listed for the user before anything is sent.
    assert any("Marco Rossi" in p for p in flagged) and "Emily Clark" in flagged
    assert "Pắng" not in result.text  # "Văn" is itself a family name, so most of this one is caught


# --- endpoint --------------------------------------------------------------------

MIXED = (
    "Biên bản sự cố ngày 12/12.\n"
    "Người liên hệ: Nguyễn Văn An, điện thoại 0912345678, email an.nguyen@example.com.\n"
    "Địa chỉ: 12 Lê Lợi, Phường Bến Nghé, Quận 1, TP.HCM.\n"
    "Hành khách: John Smith, 221B Baker Street.\n"
    "Xe 29 chỗ bị hỏng phanh tại km 45.\n"
)


def test_masked_excerpts_reach_the_provider_with_citations(env, caplog):
    staff = env["user"]("STAFF")
    fake = _use(DocFake())
    info = upload(staff, "su-co.txt", MIXED.encode(), "text/plain").json()
    assert info["personal_data_kinds"].get("name", 0) >= 2 and info["personal_data_kinds"].get("address", 0) >= 2
    with caplog.at_level(logging.DEBUG):
        r = client.post(f"{BASE}/ask", json={"document_ids": [info["id"]], "question": "Xe hỏng ở đâu?", "consent": True},
                        headers=_h(staff))
    assert r.status_code == 200, r.text
    body = r.json()
    sent = fake.prompts[0]
    for value in ("Nguyễn Văn An", "0912345678", "an.nguyen@example.com", "12 Lê Lợi", "Bến Nghé", "John Smith", "Baker Street"):
        assert value not in sent, value
    assert "km 45" in sent and "hỏng phanh" in sent  # the facts the question needs are intact
    assert body["masked_by_kind"]["name"] >= 2 and body["masked_by_kind"]["address"] >= 2
    assert body["unmasked_phrases_confirmed"] == 0
    assert body["citations"] and all(c["label"] for c in body["citations"])  # line labels still work
    logged = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "Nguyễn Văn An" not in logged and "Lê Lợi" not in logged
    # the stored original is unchanged (local search still finds it)
    hits = client.get(f"{BASE}/{info['id']}/search", params={"q": "Lê Lợi"}, headers=_h(staff)).json()["hits"]
    assert hits


def test_uncertain_phrases_block_sending_until_the_user_confirms(env, caplog):
    staff = env["user"]("STAFF")
    fake = _use(DocFake())
    text = "Ghi chú: hôm qua Marco Rossi đi xe 45 chỗ, lốp bị thủng gần trạm dừng.\n"
    info = upload(staff, "ghi-chu.txt", text.encode(), "text/plain").json()
    with caplog.at_level(logging.DEBUG):
        r = client.post(f"{BASE}/ask", json={"document_ids": [info["id"]], "question": "Chuyện gì xảy ra?", "consent": True},
                        headers=_h(staff))
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert detail["code"] == "pii_review_required" and "Marco Rossi" in detail["phrases"]
    assert fake.prompts == []  # nothing was sent
    assert "Marco Rossi" not in "\n".join(rec.getMessage() for rec in caplog.records)
    r = client.post(f"{BASE}/ask", json={"document_ids": [info["id"]], "question": "Chuyện gì xảy ra?", "consent": True,
                                         "allow_unmasked_personal_data": True}, headers=_h(staff))
    assert r.status_code == 200 and r.json()["unmasked_phrases_confirmed"] >= 1
    assert len(fake.prompts) == 1


def test_document_name_and_sheet_names_are_masked(env):
    staff = env["user"]("STAFF")
    fake = _use(DocFake())
    info = upload(staff, "ho-so-Nguyen-Van-An.txt", "Lịch bảo dưỡng xe tháng 12.".encode(), "text/plain").json()
    r = client.post(f"{BASE}/ask", json={"document_ids": [info["id"]], "question": "Tóm tắt", "consent": True,
                                         "allow_unmasked_personal_data": True}, headers=_h(staff))
    assert r.status_code == 200, r.text
    assert fake.prompts and "Lịch bảo dưỡng" in fake.prompts[0]
    assert "Nguyen" not in fake.prompts[0] and "[họ tên]" in fake.prompts[0]


def test_names_without_diacritics_are_masked():
    assert "Nguyen Van An" not in redact("Tai xe Nguyen Van An nghi phep").text
    assert "Tran Thi Mai" not in redact("Contact Tran Thi Mai today").text
    # short ASCII family names that are also English words need three words
    assert redact("Do Not Enter the depot").text == "Do Not Enter the depot"
