"""Personal-data minimisation for document excerpts (TASK 26, ISSUE-03).

Applied only to the *copy* of the text that is sent to the AI provider; the
stored document, local search and citation labels keep the original text.

This is a deterministic, rule-based filter (no external model):

1. e-mail, phone (Vietnamese and international) and long digit runs (ID cards,
   bank accounts) — as before;
2. labelled values: "Họ tên:", "Người liên hệ:", "Khách hàng:", "Name:",
   "Địa chỉ:", "Address:"… -> the value is replaced;
3. names introduced by a title (Ông, Bà, Anh, Chị, Mr, Mrs, Ms, Dr…) or that
   start with a common Vietnamese family name;
4. table columns whose header is a name or address column;
5. street-level addresses (house number + street), Vietnamese, international
   (123 Main Street) and Korean (테헤란로 123 / Teheran-ro 123).

Rules cannot recognise every name or address. ``review()`` therefore lists
what still *looks* like a name or address after redaction; the caller must not
send those excerpts unless the user has looked at that list and confirmed.
Nothing in this module logs text.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

LABELS = {
    "email": "[email]",
    "phone": "[số điện thoại]",
    "id_number": "[dãy số]",
    "name": "[họ tên]",
    "address": "[địa chỉ]",
}

_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE_VN = re.compile(r"(?<![\w])(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?![\w])")
_PHONE_INTL = re.compile(r"(?<![\w])\+\d{1,3}(?:[\s.\-]?\(?\d{1,4}\)?){2,5}(?![\w])")
_LONG_DIGITS = re.compile(r"(?<!\d)\d{9,}(?!\d)")

# "Label: value" (value runs to the end of the line, a table cell or ';').
_NAME_LABEL = (
    r"(?:họ\s+và\s+tên|họ\s+tên|tên\s+khách(?:\s+hàng)?|tên\s+tài\s+xế|tên\s+người\s+\w+|người\s+liên\s+hệ|người\s+đại\s+diện|"
    r"người\s+nhận|người\s+gửi|người\s+lái|người\s+báo|người\s+khai|khách\s+hàng|hành\s+khách|tài\s+xế|lái\s+xe|"
    r"full\s+name|name|contact(?:\s+person)?|customer|passenger|driver|recipient|sender)"
)
_ADDRESS_LABEL = (
    r"(?:địa\s+chỉ(?:\s+\w+)?|nơi\s+ở(?:\s+hiện\s+nay)?|chỗ\s+ở|thường\s+trú|tạm\s+trú|quê\s+quán|nơi\s+cư\s+trú|"
    r"address|home\s+address|residence)"
)
_NAME_LABELLED = re.compile(
    rf"(?P<label>\b{_NAME_LABEL})\s*[:：]\s*(?P<value>[^\n;|,.()]+)",
    re.IGNORECASE,
)
_ADDRESS_LABELLED = re.compile(
    rf"(?P<label>\b{_ADDRESS_LABEL})\s*[:：]\s*(?P<value>(?:[^\n;|.]|\.(?!\s))+)",
    re.IGNORECASE,
)

_TITLES = r"(?:Ông|Bà|Anh|Chị|Cô|Chú|Bác|Em|Mr|Mrs|Ms|Miss|Mx|Dr|Prof)\.?"

# Common Vietnamese family names (covers the large majority of the population).
SURNAMES = frozenset(
    "Nguyễn Trần Lê Phạm Hoàng Huỳnh Phan Vũ Võ Đặng Bùi Đỗ Hồ Ngô Dương Lý Đinh Đoàn Trương Lâm Mai Trịnh Cao "
    "Lương Tạ Hà Tô La Châu Quách Thái Kiều Lưu Tăng Chu Hứa Mạc Phùng Tôn Văn Triệu Khúc Âu Diệp Thân Giang "
    "Kim Lã Lại Nghiêm Ninh Ông Phó Quan Thạch Tiêu Từ Vương Viên Yên Hầu Đàm Đào Doãn Khổng Lục Mã Mẫn Ung".split()
)


def _fold(word: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", word) if unicodedata.category(c) != "Mn").replace("Đ", "D").replace("đ", "d")


# The same names written without diacritics ("Nguyen Van An"), common in file
# names, e-mails and foreign systems. Two-letter ones that are also English
# words ("Do", "Le", "Ho", "La", "Ma"...) count only when followed by a common
# Vietnamese middle name ("Do Van Hung", not "Do Not Enter").
SURNAMES_ASCII = frozenset(_fold(s) for s in SURNAMES)
_SHORT_ASCII = frozenset(s for s in SURNAMES_ASCII if len(s) <= 2)
_MIDDLE_ASCII = frozenset(
    "Van Thi Duc Minh Ngoc Huu Quoc Thanh Hoang Xuan Kim Hong Anh Tuan Dinh Cong Quang Thu Bich Thuy Gia Bao Phuong "
    "Trung Hai Tien Manh Viet Nhat Khanh Dang Ba Trong".split()
)

# Places and common terms that look like "Surname + Word" but are not people.
PLACE_WORDS = frozenset(
    w.casefold() for w in (
        "Hà Nội", "Hà Giang", "Hà Nam", "Hà Tĩnh", "Hà Đông", "Hồ Chí Minh", "Hồ Gươm", "Hồ Tây", "Lâm Đồng", "Cao Bằng",
        "Thái Nguyên", "Thái Bình", "Đồng Nai", "Đồng Tháp", "Lê Chân", "Mai Châu", "Kim Bôi", "Giang Nam",
        "Tô Lịch", "Châu Đốc", "Phú Quốc", "La Gi", "Đinh Quán", "Trịnh Văn Bô", "Vũng Tàu", "Mạc Thị Bưởi",
        "Ninh Bình", "Ninh Thuận", "Quan Hoa", "Lương Sơn", "Từ Sơn", "Văn Lâm", "Văn Giang", "Hoàng Mai", "Châu Thành",
        "Hồ Chí", "Thái Hà", "Kim Mã", "Ngô Quyền", "Lý Sơn", "Phan Thiết", "Phan Rang", "Cao Lãnh", "Bến Thành",
        "Tân Sơn Nhất", "Nội Bài", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Đà Lạt", "Nha Trang", "Huế", "Sa Pa",
    )
)

# Words that commonly start a capitalised heading or phrase in fleet documents;
# runs made only of these are not flagged for review.
_COMMON = frozenset(
    w.casefold() for w in (
        "Báo", "Cáo", "Biên", "Bản", "Hợp", "Đồng", "Quy", "Trình", "Tuyến", "Xe", "Chuyến", "Bến", "Trạm", "Điểm", "Đón", "Trả",
        "Lịch", "Bảo", "Dưỡng", "Sự", "Cố", "Tài", "Xế", "Khách", "Hàng", "Ghi", "Chú", "Ngày", "Tháng", "Năm", "Tổng", "Cộng",
        "Công", "Ty", "Cổ", "Phần", "TNHH", "Phòng", "Ban", "Điều", "Hành", "Vận", "Tải", "Giám", "Đốc", "Trưởng", "Nhân", "Viên",
        "Mục", "Nội", "Dung", "Kết", "Luận", "Thời", "Gian", "Địa", "Chỉ", "Số", "Lượng", "Trạng", "Thái", "Danh", "Sách",
        "Quận", "Huyện", "Phường", "Xã", "Thành", "Phố", "Tỉnh", "Thị", "Trấn", "Đường", "Việt", "Nam", "Bus", "Coach",
        "Limousine", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February",
        "March", "April", "May", "June", "July", "August", "September", "October", "November", "December", "The", "This",
        "Report", "Vehicle", "Trip", "Route", "Station", "Total", "Page", "Table", "Sheet", "Smart", "AI", "PDF",
    )
)

_STREET_WORDS = r"(?:đường|phố|ngõ|ngách|hẻm|kiệt|số\s+nhà|tổ|thôn|xóm|ấp|khu\s+phố|lô|tòa|toà|căn\s+hộ|phòng)"
_CAP = r"[A-ZÀ-ỸĐ][\wÀ-ỹđĐ]*"
_HOUSE = r"\b(?:(?i:số|so)\s+)?\d{1,5}[A-Za-z]?(?:/\d{1,5}[A-Za-z]?)*"
_SURNAME_ALT = "|".join(sorted(SURNAMES, key=len, reverse=True))
# A house number is an address only with street context, so "29 Chỗ" or
# "45 Coach" (seat counts) are left alone:
#   "34/5 đường Nguyễn Trãi", "12 phố Huế"            (street keyword)
#   "12 Lê Lợi", "88 Trần Hưng Đạo"                   (street named after a person)
#   "7 Bến Vân Đồn, Phường 12" / "5 Láng Hạ, Q. Đống Đa" (followed by an admin unit)
_VN_STREET = re.compile(
    rf"{_HOUSE}\s*,?\s+(?:"
    rf"(?i:{_STREET_WORDS})\s+(?:\d{{1,4}}\s+)?{_CAP}(?:\s+{_CAP}){{0,4}}"
    rf"|(?:{_SURNAME_ALT})(?:\s+{_CAP}){{1,3}}"
    rf"|{_CAP}(?:\s+{_CAP}){{0,4}}(?=\s*,\s*(?i:phường|p\.|quận|q\.|xã|huyện|thị\s+trấn|tp\.?|thành\s+phố)(?!\w))"
    rf")",
)
# "số 7 ngõ 12 Láng Hạ, Đống Đa", "hẻm 45/2 Lý Thường Kiệt", "thôn 3"
_VN_STREET_KEYWORD = re.compile(
    rf"(?:{_HOUSE}\s+)?(?i:{_STREET_WORDS})\s+\d{{1,5}}[A-Za-z]?(?:/\d{{1,5}}[A-Za-z]?)*(?:\s*,?\s+{_CAP})*",
)
_INTL_STREET = re.compile(
    r"\b\d{1,6}[A-Za-z]?\s+(?:[A-Z][a-z]+\.?\s+){1,4}"
    r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Court|Ct|Place|Pl|Square|Sq|Terrace|Highway|Hwy)\b\.?"
    r"(?:,?\s*(?:Apt|Suite|Unit|#)\s*[\w-]+)?"
)
_KR_STREET = re.compile(r"(?:[가-힣]+(?:로|길)\s*\d{1,5}(?:-\d{1,5})?)|(?:\b[A-Z][a-z]+-(?:ro|gil|daero)\s*\d{1,5}(?:-\d{1,5})?)")
_UK_POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b")

_NAME_HEADER = re.compile(rf"^\s*(?:{_NAME_LABEL})\s*$", re.IGNORECASE)
_ADDRESS_HEADER = re.compile(rf"^\s*(?:{_ADDRESS_LABEL})\s*$", re.IGNORECASE)

_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)?")
_ADDRESS_HINT = re.compile(
    r"\b(?:phường|quận|huyện|xã|thị\s+trấn|tp\.?|street|road|avenue|ave|st\.|blvd|district|ward|apt|suite)\b",
    re.IGNORECASE,
)


_PLACE_CONTEXT = re.compile(
    r"(?:bến\s+xe|bến|ga|sân\s+bay|đường|phố|ngõ|quận|huyện|phường|xã|tỉnh|thành\s+phố|tp\.?|khu|chợ|cầu|hồ|"
    r"street|road|district|ward|city|province|station|airport)\s*$"
)
_PLACE_LEADS = frozenset(
    w.casefold() for w in ("Đường", "Phố", "Ngõ", "Quận", "Huyện", "Phường", "Xã", "Tỉnh", "Thành", "Bến", "Ga", "Sân",
                           "Chợ", "Cầu", "Khu", "Quốc")
)


def _is_cap(word: str) -> bool:
    first = word[0]
    return first.isupper() and (len(word) == 1 or not word[1:].isupper() or len(word) <= 3)


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


@dataclass
class Redaction:
    text: str
    counts: Counter = field(default_factory=Counter)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def _cap_runs(text: str):
    """Yield (start, end, words) for runs of capitalised words separated by one space."""
    run: list[re.Match] = []
    for m in _WORD.finditer(text):
        if _is_cap(m.group()) and (not run or text[run[-1].end():m.start()] == " "):
            run.append(m)
            continue
        if run:
            yield run[0].start(), run[-1].end(), [r.group() for r in run]
        run = [m] if _is_cap(m.group()) else []
    if run:
        yield run[0].start(), run[-1].end(), [r.group() for r in run]


def _cap_runs_spans(text: str):
    """Like ``_cap_runs`` but yields [(word, start, end), ...] for each run."""
    for start, end, _words in _cap_runs(text):
        yield start, end, [(m.group(), m.start() + start, m.end() + start) for m in _WORD.finditer(text[start:end])]


def _mask_tables(text: str, counts: Counter) -> str:
    """Blank cells under a name/address header in " | " tables."""
    lines = text.split("\n")
    cols: dict[int, str] = {}
    width = 0
    for i, line in enumerate(lines):
        body = line[len("[Tiêu đề] "):] if line.startswith("[Tiêu đề] ") else line
        if " | " not in body:
            cols, width = {}, 0
            continue
        cells = body.split(" | ")
        header_cols = {j: ("name" if _NAME_HEADER.match(c) else "address")
                       for j, c in enumerate(cells) if _NAME_HEADER.match(c) or _ADDRESS_HEADER.match(c)}
        if header_cols:
            cols, width = header_cols, len(cells)
            continue
        if cols and len(cells) == width:
            for j, kind in cols.items():
                if cells[j].strip() and cells[j].strip() not in LABELS.values():
                    cells[j] = LABELS[kind]
                    counts[kind] += 1
            prefix = line[: len(line) - len(body)]
            lines[i] = prefix + " | ".join(cells)
    return "\n".join(lines)


def redact(text: str) -> Redaction:
    text = _nfc(text)
    counts: Counter = Counter()

    def sub(pattern: re.Pattern, kind: str, value: str) -> str:
        value, n = pattern.subn(LABELS[kind], value)
        counts[kind] += n
        return value

    text = sub(_EMAIL, "email", text)
    text = sub(_PHONE_INTL, "phone", text)
    text = sub(_PHONE_VN, "phone", text)
    text = sub(_LONG_DIGITS, "id_number", text)
    text = _mask_tables(text, counts)

    def labelled(kind: str):
        def repl(m: re.Match) -> str:
            value = m.group("value").strip()
            if not value or value in LABELS.values():
                return m.group(0)
            counts[kind] += 1
            return f"{m.group('label')}: {LABELS[kind]}"
        return repl

    text = _ADDRESS_LABELLED.sub(labelled("address"), text)
    text = _NAME_LABELLED.sub(labelled("name"), text)

    for pattern in (_INTL_STREET, _KR_STREET, _UK_POSTCODE, _VN_STREET_KEYWORD, _VN_STREET):
        text = sub(pattern, "address", text)

    def titled(m: re.Match) -> str:
        counts["name"] += 1
        return f"{m.group('title')} {LABELS['name']}"

    text = re.sub(
        rf"(?P<title>\b{_TITLES})\s+(?P<name>[A-ZÀ-ỸĐ][\wÀ-ỹđĐ'-]*(?:\s+[A-ZÀ-ỸĐ][\wÀ-ỹđĐ'-]*){{0,4}})",
        titled,
        text,
    )

    def is_surname(words: list[str], i: int) -> bool:
        word = words[i]
        if word in SURNAMES:
            return True
        return word in SURNAMES_ASCII and (word not in _SHORT_ASCII or _fold(words[i + 1]) in _MIDDLE_ASCII)

    out, last = [], 0
    for start, end, words in _cap_runs_spans(text):
        # The family name may follow another capitalised word ("Khách Nguyễn
        # Văn An", "Contact Tran Thi Mai"): start the name at the family name.
        idx = next((i for i in range(len(words) - 1) if is_surname([w for w, _, _ in words], i)), None)
        if idx is None:
            continue
        name_words = words[idx:]
        phrase = " ".join(w for w, _, _ in name_words)
        if phrase.casefold() in PLACE_WORDS or " ".join(w for w, _, _ in name_words[:2]).casefold() in PLACE_WORDS:
            continue
        name_start = name_words[0][1]
        before = text[max(0, name_start - 12):name_start].casefold()
        if re.search(r"(?:đường|phố|ngõ|street|tỉnh|thành phố|quận|huyện|xã|phường)\s*$", before):
            continue  # a street or place named after a person
        out.append(text[last:name_start] + LABELS["name"])
        last = end
        counts["name"] += 1
    text = "".join(out) + text[last:]
    return Redaction(text=text, counts=counts)


def review(redacted_text: str, limit: int = 20) -> list[str]:
    """Phrases that may still be a name or an address after ``redact``.

    Over-reports on purpose: capitalised runs of 2–5 words that are not known
    places or common document words, and lines with an address hint (ward,
    district, street…) that still contain a house-number-like token.
    """
    found: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        value = value.strip(" ,.;:")
        key = value.casefold()
        if value and key not in seen and len(found) < limit:
            seen.add(key)
            found.append(value)

    for start, _end, words in _cap_runs(redacted_text):
        if not 2 <= len(words) <= 5:
            continue
        before = redacted_text[max(0, start - 14):start].casefold()
        if _PLACE_CONTEXT.search(before) or words[0].casefold() in _PLACE_LEADS:
            continue  # "Bến xe Mỹ Đình", "đường Nguyễn Huệ", "Quận Hoàn Kiếm"
        phrase = " ".join(words)
        if phrase.casefold() in PLACE_WORDS or all(w.casefold() in _COMMON for w in words):
            continue
        if any(len(w) > 1 and w.isupper() for w in words):  # acronyms, plates, codes
            continue
        add(phrase)
    for line in redacted_text.split("\n"):
        if _ADDRESS_HINT.search(line) and re.search(r"\b\d{1,5}[A-Za-z]?(?:/\d+)?\b", line) and LABELS["address"] not in line:
            add(line[:120])
    return found
