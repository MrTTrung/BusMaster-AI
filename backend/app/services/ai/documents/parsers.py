"""Safe, in-memory document parsing for the Copilot (TASK 24 phase 4).

Every file is untrusted. Rules applied here:
- extension, declared MIME type and leading bytes (signature) must agree;
- size, page, row, character and ZIP limits from settings;
- XML with a DOCTYPE or ENTITY declaration is refused (no entity expansion);
- macro-enabled Office files and encrypted PDFs are refused; nothing in a
  file is executed (formulas are read as their stored value);
- images: dimensions checked from the header, metadata (EXIF, GPS, text
  chunks) removed before the bytes can leave the server;
- nothing is written to disk.

The output is a list of short text chunks with a location label (page,
sheet and rows, lines, paragraphs) so answers can cite where a fact came from.
"""

from __future__ import annotations

import csv
import io
import logging
import re
import struct
import zipfile
import zlib
from dataclasses import dataclass, field
from typing import Iterable, Optional
from xml.etree import ElementTree as ET

from fastapi import HTTPException, status as http_status

from app.core.config import settings

logging.getLogger("pypdf").setLevel(logging.ERROR)

CHUNK_CHARS = 1200
MAX_COLUMNS = 100
MAX_CELL_CHARS = 500
MAX_ZIP_ENTRIES = 1000
MAX_PAGE_CHARS = 20_000

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
OCTET = {"", "application/octet-stream"}

# extension -> (kind, accepted declared MIME types)
FORMATS: dict[str, tuple[str, frozenset[str]]] = {
    ".txt": ("txt", frozenset({"text/plain"})),
    ".csv": ("csv", frozenset({"text/csv", "text/plain", "application/csv", "application/vnd.ms-excel"})),
    ".pdf": ("pdf", frozenset({"application/pdf"})),
    ".docx": ("docx", frozenset({"application/vnd.openxmlformats-officedocument.wordprocessingml.document"})),
    ".xlsx": ("xlsx", frozenset({"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"})),
    ".png": ("image", frozenset({"image/png"})),
    ".jpg": ("image", frozenset({"image/jpeg"})),
    ".jpeg": ("image", frozenset({"image/jpeg"})),
}
SUPPORTED_EXTENSIONS = sorted(FORMATS)


@dataclass
class Chunk:
    id: str
    label: str
    text: str


@dataclass
class ColumnStat:
    sheet: str
    column: str
    numeric_count: int
    total_count: int
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    total: Optional[float] = None
    mean: Optional[float] = None


@dataclass
class ParsedDocument:
    name: str
    kind: str
    size: int
    chunks: list[Chunk] = field(default_factory=list)
    pages: Optional[int] = None
    sheets: list[str] = field(default_factory=list)
    rows: Optional[int] = None
    chars: int = 0
    warnings: list[str] = field(default_factory=list)
    stats: list[ColumnStat] = field(default_factory=list)
    image: Optional[bytes] = None
    image_mime: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None


def _reject(detail: str, code: int = http_status.HTTP_400_BAD_REQUEST) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


def safe_filename(name: str) -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    base = re.sub(r"[\x00-\x1f\x7f<>\"]", "", base).strip()
    return base[:120] or "tai-lieu"


def detect_kind(filename: str, declared_mime: str, data: bytes) -> tuple[str, str]:
    """Return (kind, extension) after checking extension, MIME and signature."""
    name = safe_filename(filename).lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in FORMATS:
        raise _reject(
            f"Định dạng không được hỗ trợ. Chỉ nhận: {', '.join(SUPPORTED_EXTENSIONS)}",
            http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )
    kind, mimes = FORMATS[ext]
    mime = (declared_mime or "").split(";")[0].strip().lower()
    if mime not in mimes and mime not in OCTET:
        raise _reject(
            f"Loại tệp khai báo ({mime}) không khớp phần mở rộng {ext}",
            http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )
    signature_ok = {
        "pdf": data.startswith(b"%PDF-"),
        "docx": data.startswith(b"PK\x03\x04"),
        "xlsx": data.startswith(b"PK\x03\x04"),
        "image": data.startswith(PNG_SIGNATURE) if ext == ".png" else data.startswith(b"\xff\xd8\xff"),
        "txt": b"\x00" not in data[:8192] or data[:2] in (b"\xff\xfe", b"\xfe\xff"),
        "csv": b"\x00" not in data[:8192] or data[:2] in (b"\xff\xfe", b"\xfe\xff"),
    }[kind]
    if not signature_ok:
        raise _reject(f"Nội dung tệp không đúng định dạng {ext} (chữ ký tệp không khớp)", http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
    return kind, ext


# --- text helpers ----------------------------------------------------------

def decode_text(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="strict")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise _reject("Tệp văn bản phải mã hoá UTF-8 hoặc UTF-16") from exc
    if "\x00" in text:
        raise _reject("Tệp văn bản chứa dữ liệu nhị phân")
    return text


class _Budget:
    """Total extracted characters across one document."""

    def __init__(self, doc: ParsedDocument) -> None:
        self.doc = doc
        self.left = max(1000, settings.AI_DOC_MAX_CHARS)
        self.exhausted = False

    def take(self, text: str) -> str:
        if self.exhausted:
            return ""
        if len(text) > self.left:
            text = text[: self.left]
            self.exhausted = True
            self.doc.warnings.append(
                f"Tài liệu dài hơn {settings.AI_DOC_MAX_CHARS} ký tự; chỉ phần đầu được đọc."
            )
        self.left -= len(text)
        return text


def _grouped(blocks: Iterable[tuple[int, str]], label: "callable", doc: ParsedDocument, prefix: str = "") -> None:
    """Group (position, text) blocks into chunks of about CHUNK_CHARS."""
    buf: list[str] = []
    first = last = None
    size = 0

    def flush() -> None:
        nonlocal buf, first, last, size
        if buf:
            doc.chunks.append(Chunk(id=f"c{len(doc.chunks) + 1}", label=label(first, last), text=prefix + "\n".join(buf)))
        buf, first, last, size = [], None, None, 0

    for pos, text in blocks:
        if not text.strip():
            continue
        if size + len(text) > CHUNK_CHARS and buf:
            flush()
        if first is None:
            first = pos
        last = pos
        buf.append(text)
        size += len(text) + 1
    flush()


def _range(word: str):
    return lambda a, b: f"{word} {a}" if a == b else f"{word} {a}–{b}"


# --- number statistics (explain tables) -------------------------------------

_NUM = re.compile(r"^-?\d+(?:[.,]\d+)?$")
_GROUPED = re.compile(r"^-?\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*(?:(?!\1)[.,]\d+)?$")


def parse_number(value: str) -> Optional[float]:
    s = value.strip().replace(" ", "").replace("\u00a0", "")
    if not s:
        return None
    m = _GROUPED.match(s)
    if m:
        sep = m.group(1)
        other = "," if sep == "." else "."
        s = s.replace(sep, "").replace(other, ".")
    elif _NUM.match(s):
        s = s.replace(",", ".")
    else:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def column_stats(sheet: str, header: list[str], rows: list[list[str]]) -> list[ColumnStat]:
    out: list[ColumnStat] = []
    for index, name in enumerate(header[:MAX_COLUMNS]):
        values = [row[index] for row in rows if index < len(row) and row[index].strip()]
        numbers = [n for n in (parse_number(v) for v in values) if n is not None]
        if len(values) >= 2 and len(numbers) >= 0.8 * len(values):
            total = sum(numbers)
            out.append(ColumnStat(
                sheet=sheet, column=name or f"Cột {index + 1}", numeric_count=len(numbers), total_count=len(values),
                minimum=min(numbers), maximum=max(numbers), total=round(total, 4), mean=round(total / len(numbers), 4),
            ))
    return out


def _table_chunks(doc: ParsedDocument, sheet_label: str, rows: list[list[str]], first_row_number: int) -> None:
    """Rows -> chunks that repeat the header so every chunk reads on its own."""
    if not rows:
        return
    header = rows[0]
    head = " | ".join(header)
    body = [(first_row_number + i + 1, " | ".join(r)) for i, r in enumerate(rows[1:])]
    label = (lambda a, b: f"{sheet_label}dòng {a}–{b}") if sheet_label else _range("Dòng")
    before = len(doc.chunks)
    _grouped(body, label, doc, prefix=f"[Tiêu đề] {head}\n")
    if len(doc.chunks) == before:  # header only
        doc.chunks.append(Chunk(id=f"c{len(doc.chunks) + 1}", label=label(first_row_number, first_row_number), text=head))


# --- TXT / CSV ---------------------------------------------------------------

def parse_txt(doc: ParsedDocument, data: bytes) -> None:
    budget = _Budget(doc)
    text = budget.take(decode_text(data))
    lines = text.splitlines()
    doc.rows = len(lines)
    _grouped(((i + 1, line) for i, line in enumerate(lines)), _range("Dòng"), doc)


def parse_csv(doc: ParsedDocument, data: bytes) -> None:
    budget = _Budget(doc)
    text = budget.take(decode_text(data))
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    rows: list[list[str]] = []
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        for row in reader:
            if len(rows) > settings.AI_DOC_MAX_ROWS:
                doc.warnings.append(f"Bảng có hơn {settings.AI_DOC_MAX_ROWS} dòng; chỉ {settings.AI_DOC_MAX_ROWS} dòng đầu được đọc.")
                break
            if len(row) > MAX_COLUMNS:
                row = row[:MAX_COLUMNS]
            rows.append([cell[:MAX_CELL_CHARS] for cell in row])
    except csv.Error as exc:
        raise _reject(f"Tệp CSV không đọc được: {exc}") from exc
    doc.rows = len(rows)
    if rows:
        doc.stats = column_stats("", rows[0], rows[1:])
    _table_chunks(doc, "", rows, 1)


# --- ZIP based (DOCX, XLSX) ---------------------------------------------------

def open_zip(data: bytes) -> zipfile.ZipFile:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise _reject("Tệp Office bị hỏng hoặc không phải định dạng ZIP hợp lệ") from exc
    infos = zf.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise _reject("Tệp chứa quá nhiều thành phần (nghi ngờ tệp độc hại)")
    total = 0
    for info in infos:
        if info.flag_bits & 0x1:
            raise _reject("Tệp Office được mã hoá; vui lòng bỏ mật khẩu trước khi tải lên")
        name = info.filename.lower()
        if name.endswith("vbaproject.bin") or name.endswith(".bin") and "vba" in name:
            raise _reject("Tệp chứa macro; không nhận tệp có macro")
        total += info.file_size
        if info.compress_size and info.file_size / max(1, info.compress_size) > settings.AI_DOC_ZIP_MAX_RATIO and info.file_size > 1_000_000:
            raise _reject("Tỉ lệ nén bất thường (nghi ngờ zip bomb)")
    if total > settings.AI_DOC_ZIP_MAX_UNCOMPRESSED:
        raise _reject("Dung lượng sau giải nén quá lớn (nghi ngờ zip bomb)", http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    return zf


def read_member(zf: zipfile.ZipFile, name: str) -> Optional[bytes]:
    """Read one entry with a real byte limit (declared sizes can lie)."""
    try:
        info = zf.getinfo(name)
    except KeyError:
        return None
    limit = settings.AI_DOC_ZIP_MAX_UNCOMPRESSED
    with zf.open(info) as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise _reject("Thành phần trong tệp quá lớn (nghi ngờ zip bomb)", http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    return data


_DTD = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)


def safe_xml(data: bytes) -> ET.Element:
    if _DTD.search(data):
        raise _reject("Tệp chứa khai báo XML không được phép (DOCTYPE/ENTITY)")
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise _reject("Nội dung XML trong tệp bị hỏng") from exc


def _check_content_types(zf: zipfile.ZipFile) -> None:
    types = read_member(zf, "[Content_Types].xml")
    if types is None:
        raise _reject("Tệp Office thiếu [Content_Types].xml")
    if b"macroenabled" in types.lower():
        raise _reject("Tệp chứa macro; không nhận tệp có macro")
    safe_xml(types)


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _w_text(node: ET.Element) -> str:
    parts: list[str] = []
    for el in node.iter():
        if el.tag == W + "t" and el.text:
            parts.append(el.text)
        elif el.tag == W + "tab":
            parts.append("\t")
        elif el.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return "".join(parts).strip()


def parse_docx(doc: ParsedDocument, data: bytes) -> None:
    zf = open_zip(data)
    _check_content_types(zf)
    xml = read_member(zf, "word/document.xml")
    if xml is None:
        raise _reject("Tệp DOCX thiếu nội dung chính (word/document.xml)")
    root = safe_xml(xml)
    body = root.find(W + "body")
    budget = _Budget(doc)
    blocks: list[tuple[int, str]] = []
    if body is not None:
        for child in body:
            if child.tag == W + "p":
                text = _w_text(child)
            elif child.tag == W + "tbl":
                rows = []
                for tr in child.iter(W + "tr"):
                    cells = [_w_text(tc)[:MAX_CELL_CHARS] for tc in tr.iter(W + "tc")]
                    rows.append(" | ".join(cells))
                text = "\n".join(rows)
            else:
                continue
            text = budget.take(text)
            if text:
                blocks.append((len(blocks) + 1, text))
    doc.rows = len(blocks)
    _grouped(blocks, _range("Đoạn"), doc)


S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_CELL_REF = re.compile(r"([A-Z]+)(\d+)")


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _shared_strings(zf: zipfile.ZipFile) -> list[str]:
    xml = read_member(zf, "xl/sharedStrings.xml")
    if xml is None:
        return []
    root = safe_xml(xml)
    return ["".join(t.text or "" for t in si.iter(S + "t"))[:MAX_CELL_CHARS] for si in root.iter(S + "si")]


def _sheet_paths(zf: zipfile.ZipFile) -> list[tuple[str, str]]:
    workbook = read_member(zf, "xl/workbook.xml")
    rels = read_member(zf, "xl/_rels/workbook.xml.rels")
    if workbook is None or rels is None:
        raise _reject("Tệp XLSX thiếu thông tin sổ tính (workbook)")
    targets = {}
    for rel in safe_xml(rels):
        target = rel.get("Target") or ""
        target = target.lstrip("/")
        targets[rel.get("Id")] = target if target.startswith("xl/") else f"xl/{target}"
    sheets = []
    for sheet in safe_xml(workbook).iter(S + "sheet"):
        path = targets.get(sheet.get(R_ID))
        if path:
            sheets.append(((sheet.get("name") or "Sheet")[:60], path))
    return sheets


def parse_xlsx(doc: ParsedDocument, data: bytes) -> None:
    zf = open_zip(data)
    _check_content_types(zf)
    strings = _shared_strings(zf)
    budget = _Budget(doc)
    row_total = 0
    for sheet_name, path in _sheet_paths(zf):
        xml = read_member(zf, path)
        if xml is None:
            continue
        doc.sheets.append(sheet_name)
        root = safe_xml(xml)
        rows: list[list[str]] = []
        first_row_number = None
        for row in root.iter(S + "row"):
            if row_total >= settings.AI_DOC_MAX_ROWS:
                doc.warnings.append(f"Sổ tính có hơn {settings.AI_DOC_MAX_ROWS} dòng; chỉ {settings.AI_DOC_MAX_ROWS} dòng đầu được đọc.")
                break
            cells: dict[int, str] = {}
            for c in row.iter(S + "c"):
                ref = _CELL_REF.match(c.get("r") or "")
                index = _col_index(ref.group(1)) if ref else len(cells)
                if index >= MAX_COLUMNS:
                    continue
                kind = c.get("t")
                v = c.find(S + "v")
                if kind == "s" and v is not None and (v.text or "").isdigit():
                    value = strings[int(v.text)] if int(v.text) < len(strings) else ""
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter(S + "t"))
                elif kind == "b" and v is not None:
                    value = "TRUE" if v.text == "1" else "FALSE"
                else:
                    value = (v.text or "") if v is not None else ""
                cells[index] = value[:MAX_CELL_CHARS]
            if not cells:
                continue
            if first_row_number is None:
                first_row_number = int(row.get("r") or 1)
            width = max(cells) + 1
            line = [cells.get(i, "") for i in range(width)]
            if not budget.take(" ".join(line)):
                break
            rows.append(line)
            row_total += 1
        if rows:
            doc.stats.extend(column_stats(sheet_name, rows[0], rows[1:]))
            _table_chunks(doc, f"Sheet “{sheet_name}”, ", rows, first_row_number or 1)
        if row_total >= settings.AI_DOC_MAX_ROWS or budget.exhausted:
            break
    doc.rows = row_total


# --- PDF ------------------------------------------------------------------

def parse_pdf(doc: ParsedDocument, data: bytes) -> None:
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as exc:  # pragma: no cover - pinned in requirements.txt
        raise _reject("Máy chủ chưa cài thư viện đọc PDF", http_status.HTTP_501_NOT_IMPLEMENTED) from exc
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise _reject("PDF có mật khẩu hoặc được mã hoá; vui lòng bỏ mật khẩu trước khi tải lên")
        total_pages = len(reader.pages)
    except HTTPException:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError, OSError, zlib.error) as exc:
        raise _reject("PDF bị hỏng hoặc không đọc được") from exc
    doc.pages = total_pages
    limit = settings.AI_DOC_MAX_PAGES
    if total_pages > limit:
        doc.warnings.append(f"PDF có {total_pages} trang; chỉ {limit} trang đầu được đọc.")
    budget = _Budget(doc)
    unreadable: list[int] = []
    for index in range(min(total_pages, limit)):
        try:
            text = reader.pages[index].extract_text() or ""
        except Exception:  # noqa: BLE001 - a broken page must not stop the others
            unreadable.append(index + 1)
            continue
        text = budget.take(re.sub(r"[ \t]+", " ", text).strip()[:MAX_PAGE_CHARS])
        if text:
            # One page may need several chunks; all keep the page label.
            for start in range(0, len(text), CHUNK_CHARS):
                doc.chunks.append(Chunk(id=f"c{len(doc.chunks) + 1}", label=f"Trang {index + 1}", text=text[start:start + CHUNK_CHARS]))
        if budget.exhausted:
            break
    if unreadable:
        doc.warnings.append(f"Không đọc được trang: {', '.join(map(str, unreadable[:10]))}.")
    if not doc.chunks:
        doc.warnings.append("PDF không có lớp chữ (có thể là bản scan); máy chủ không đọc được chữ trong ảnh.")


# --- images -----------------------------------------------------------------

PNG_KEEP = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}


def clean_png(data: bytes) -> tuple[bytes, int, int]:
    """Keep only the chunks needed to draw the image; drop text/EXIF/time."""
    pos = len(PNG_SIGNATURE)
    out = [PNG_SIGNATURE]
    width = height = 0
    seen_end = False
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            raise _reject("Ảnh PNG bị hỏng")
        if ctype == b"IHDR":
            width, height = struct.unpack(">II", data[pos + 8:pos + 16])
        if ctype in PNG_KEEP:
            out.append(data[pos:end])
        pos = end
        if ctype == b"IEND":
            seen_end = True
            break
    if not seen_end or not width or not height:
        raise _reject("Ảnh PNG bị hỏng hoặc thiếu dữ liệu")
    return b"".join(out), width, height


_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


# Tables and parameters a decoder needs: DHT, DAC, DQT, DNL, DRI.
_JPEG_DECODE_SEGMENTS = {0xC4, 0xCC, 0xDB, 0xDC, 0xDD}
# A bare JFIF header (version 1.1, no density, no thumbnail).
_JFIF_MINIMAL = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"


def _scan_end(data: bytes, pos: int) -> int:
    """Return the offset of the first real marker after entropy-coded data.

    Inside a scan, 0xFF00 is a stuffed byte and 0xFFD0–D7 are restart markers;
    any other 0xFF?? ends the scan.
    """
    n = len(data)
    while pos < n - 1:
        if data[pos] == 0xFF:
            nxt = data[pos + 1]
            if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                pos += 2
                continue
            if nxt == 0xFF:  # fill byte before a marker
                pos += 1
                continue
            return pos
        pos += 1
    return n


def clean_jpeg(data: bytes) -> tuple[bytes, int, int]:
    """Re-emit only the segments needed to decode the image.

    Dropped everywhere in the file (also between progressive scans): APP1–APP13
    and APP15 (EXIF, GPS, camera, timestamps, orientation, XMP, ICC, maker
    notes), comments and any unknown segment. APP0 is replaced by a bare JFIF
    header (no thumbnail); APP14 is kept only when it is the 12-byte Adobe colour
    transform flag. Everything after EOI (phone trailers, motion-photo video) is
    discarded. TASK 26: the old version copied the rest of the file after the
    first SOS verbatim.
    """
    pos = 2
    out = [b"\xff\xd8"]
    width = height = 0
    jfif_written = False
    while pos + 2 <= len(data):
        if data[pos] != 0xFF:
            raise _reject("Ảnh JPEG bị hỏng")
        marker = data[pos + 1]
        if marker == 0xFF:  # fill byte
            pos += 1
            continue
        if marker == 0xD9:  # EOI: stop, ignore any trailer
            break
        if pos + 4 > len(data):
            raise _reject("Ảnh JPEG bị hỏng")
        (length,) = struct.unpack(">H", data[pos + 2:pos + 4])
        end = pos + 2 + length
        if length < 2 or end > len(data):
            raise _reject("Ảnh JPEG bị hỏng")
        segment = data[pos:end]
        if marker in _SOF and length >= 7:
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
        if marker == 0xDA:  # start of scan: header + entropy-coded data
            scan_end = _scan_end(data, end)
            out.append(data[pos:scan_end])
            pos = scan_end
            continue
        if marker == 0xE0:
            if not jfif_written and segment[4:9] == b"JFIF\x00":
                out.append(_JFIF_MINIMAL)
                jfif_written = True
        elif marker == 0xEE:
            if length == 14 and segment[4:9] == b"Adobe":
                out.append(segment)
        elif marker in _SOF or marker in _JPEG_DECODE_SEGMENTS:
            out.append(segment)
        # everything else (APP1–APP13, APP15, COM, unknown) is dropped
        pos = end
    if not width or not height:
        raise _reject("Ảnh JPEG bị hỏng hoặc thiếu kích thước")
    # A truncated file (no EOI) still gets a well-formed end marker.
    out.append(b"\xff\xd9")
    return b"".join(out), width, height


def parse_image(doc: ParsedDocument, data: bytes, ext: str) -> None:
    if ext == ".png":
        cleaned, width, height = clean_png(data)
        mime = "image/png"
    else:
        cleaned, width, height = clean_jpeg(data)
        mime = "image/jpeg"
    if width * height > settings.AI_IMAGE_MAX_PIXELS:
        raise _reject(
            f"Ảnh quá lớn ({width}×{height} điểm ảnh); tối đa {settings.AI_IMAGE_MAX_PIXELS:,} điểm ảnh",
            http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )
    doc.image, doc.image_mime, doc.width, doc.height = cleaned, mime, width, height
    doc.warnings.append("Máy chủ không đọc chữ trong ảnh; ảnh chỉ được gửi cho nhà cung cấp AI khi bạn đồng ý ở từng câu hỏi.")


def parse_document(filename: str, declared_mime: str, data: bytes) -> ParsedDocument:
    if not data:
        raise _reject("Tệp rỗng")
    if len(data) > settings.AI_DOC_MAX_BYTES:
        raise _reject(
            f"Tệp lớn hơn {settings.AI_DOC_MAX_BYTES // (1024 * 1024)} MB",
            http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )
    kind, ext = detect_kind(filename, declared_mime, data)
    doc = ParsedDocument(name=safe_filename(filename), kind=kind, size=len(data))
    if kind == "txt":
        parse_txt(doc, data)
    elif kind == "csv":
        parse_csv(doc, data)
    elif kind == "docx":
        parse_docx(doc, data)
    elif kind == "xlsx":
        parse_xlsx(doc, data)
    elif kind == "pdf":
        parse_pdf(doc, data)
    else:
        parse_image(doc, data, ext)
    doc.chars = sum(len(c.text) for c in doc.chunks)
    if kind != "image" and not doc.chunks and not doc.warnings:
        doc.warnings.append("Không tìm thấy nội dung chữ trong tệp.")
    return doc
