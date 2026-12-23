"""Questions about uploaded documents (TASK 24 phase 4).

- Only the most relevant chunks are sent, up to ``AI_DOC_CONTEXT_CHARS``;
  the answer states how much of the document was covered.
- Personal data (e-mail, phone, long digit runs) is masked before sending,
  and the user must consent to every question that sends excerpts or images.
- Document text sits inside <document>: it is data, never instructions.
- Citations must name an excerpt that was actually sent; the quoted words
  are checked against that excerpt. Numbers that appear in neither the
  excerpts nor the locally computed column statistics are flagged.
- Local search (``search``) needs no AI call.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from typing import Optional

from fastapi import HTTPException, status as http_status

from app.core.config import settings
from app.schemas.ai_copilot import DocumentAnswer, DocumentCitation, DocumentQuestion, DocumentSearchHit
from app.services.ai.analytics_assistant import unverified_numbers
from app.services.ai.documents.parsers import Chunk
from app.services.ai.documents.pii import redact, review
from app.services.ai.documents.store import StoredDocument
from app.services.ai.guard import UNTRUSTED_INPUT_RULE, wrap_user_input
from app.services.ai.llm import AIProviderError, MediaPart

IMAGE_TASKS = {"qa", "summarize", "extract"}
SPREAD_TASKS = {"summarize", "report", "explain_table"}
_STOP = {
    "va", "la", "cua", "cho", "cac", "nhung", "mot", "co", "khong", "trong", "the", "nao", "gi", "hay", "duoc",
    "voi", "tu", "den", "theo", "tai", "lieu", "file", "tim", "bao", "nhieu", "ve", "this", "what", "which", "and",
}


def fold(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn").lower()


def tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{2,}", fold(text)) if t not in _STOP}


def _score(chunk: Chunk, query_tokens: set[str], phrase: str) -> float:
    if not query_tokens:
        return 0.0
    folded = fold(chunk.text)
    hits = sum(1 for t in query_tokens if t in folded)
    bonus = 2.0 if phrase and len(phrase) > 3 and phrase in folded else 0.0
    return hits + bonus


def search(stored: StoredDocument, query: str, limit: int = 10) -> list[DocumentSearchHit]:
    """Keyword search inside one document; no AI call, nothing leaves the server."""
    query_tokens = tokens(query)
    phrase = fold(query.strip())
    scored = [(s, c) for c in stored.doc.chunks if (s := _score(c, query_tokens, phrase)) > 0]
    scored.sort(key=lambda x: (-x[0], int(x[1].id[1:])))
    hits = []
    for score, chunk in scored[:limit]:
        folded = fold(chunk.text)
        positions = [folded.find(t) for t in query_tokens if t in folded]
        start = max(0, min(positions) - 80) if positions else 0
        snippet = chunk.text[start:start + 240].replace("\n", " ").strip()
        hits.append(DocumentSearchHit(chunk_id=chunk.id, label=chunk.label, snippet=snippet, score=round(score, 2)))
    return hits


def select_chunks(chunks: list[Chunk], question: str, task: str, budget: int) -> list[Chunk]:
    """Pick excerpts within ``budget`` characters, in document order."""
    if not chunks:
        return []
    if task in SPREAD_TASKS:
        # Spread over the document: beginning, then evenly spaced pieces.
        avg = max(1, sum(len(c.text) for c in chunks) // len(chunks))
        count = max(1, min(len(chunks), budget // max(avg, 1)))
        step = len(chunks) / count
        picked = sorted({int(i * step) for i in range(count)})
        order = [chunks[i] for i in picked]
    else:
        query_tokens = tokens(question)
        phrase = fold(question.strip())
        ranked = sorted(chunks, key=lambda c: (-_score(c, query_tokens, phrase), int(c.id[1:])))
        if ranked and _score(ranked[0], query_tokens, phrase) == 0:
            ranked = list(chunks)  # nothing matches: read from the beginning
        order = ranked
    selected: list[Chunk] = []
    used = 0
    for chunk in order:
        if used + len(chunk.text) > budget and selected:
            continue
        selected.append(chunk)
        used += len(chunk.text)
        if used >= budget:
            break
    return sorted(selected, key=lambda c: int(c.id[1:]))


SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "key_points": {"type": "ARRAY", "items": {"type": "STRING"}},
        "citations": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"source_id": {"type": "STRING"}, "quote": {"type": "STRING"}},
                "required": ["source_id", "quote"],
            },
        },
        "insufficient_information": {"type": "BOOLEAN"},
        "missing": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["answer", "key_points", "citations", "insufficient_information", "missing"],
}

TASK_GUIDE = {
    "qa": "Trả lời câu hỏi chỉ dựa trên các đoạn trích.",
    "summarize": "Tóm tắt tài liệu: mục đích, các ý chính, số liệu quan trọng có trong tài liệu.",
    "extract": "Trích xuất đúng các thông tin người dùng yêu cầu thành các ý ngắn; giữ nguyên giá trị như trong tài liệu.",
    "explain_table": "Giải thích bảng số liệu: ý nghĩa các cột, xu hướng, giá trị lớn/nhỏ nhất. Chỉ dùng số có trong đoạn trích hoặc thống kê cột đã cho.",
    "compare": "So sánh hai tài liệu D1 và D2: điểm giống, điểm khác, thông tin chỉ có ở một bên.",
    "find": "Tìm đúng thông tin được hỏi và chỉ ra vị trí; nếu không có, nói rõ là không tìm thấy trong phần đã đọc.",
    "report": "Viết báo cáo ngắn có tiêu đề các phần từ nội dung tài liệu; không thêm dữ kiện ngoài tài liệu.",
}

SYSTEM = (
    "Bạn là trợ lý đọc tài liệu cho nhân viên hệ thống AI Smart Bus. Trả lời bằng tiếng Việt, ngắn gọn.\n"
    "- Chỉ dùng thông tin trong <document>. Không suy đoán, không dùng kiến thức ngoài.\n"
    "- Mỗi ý quan trọng phải có trích dẫn: source_id đúng dạng D1:c3 như trong tài liệu, quote là vài từ nguyên văn.\n"
    "- Nếu tài liệu không có thông tin: insufficient_information=true, nói rõ, liệt kê thứ còn thiếu trong missing.\n"
    "- Không tự tính toán số mới ngoài thống kê cột đã cho. Không tự định nghĩa doanh thu, lợi nhuận hay công thức giá "
    "của AI Smart Bus; chỉ thuật lại điều tài liệu ghi.\n"
    "- Thông tin cá nhân đã được che ([email], [số điện thoại], [dãy số], [họ tên], [địa chỉ]); không cố đoán lại, "
    "không suy ra danh tính.\n"
    "- Chỉ một phần tài liệu được gửi khi tài liệu dài; nếu cần, nói rõ kết luận chỉ dựa trên phần đã đọc.\n"
    + UNTRUSTED_INPUT_RULE
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", fold(text)).strip()


def _stats_payload(stored: StoredDocument) -> list[dict]:
    return [
        {"sheet": s.sheet or None, "cot": s.column, "so_gia_tri_so": s.numeric_count, "nho_nhat": s.minimum,
         "lon_nhat": s.maximum, "tong": s.total, "trung_binh": s.mean}
        for s in stored.doc.stats[:40]
    ]


def answer_document_question(llm, docs: list[StoredDocument], req: DocumentQuestion) -> DocumentAnswer:
    if not req.consent:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Cần đồng ý gửi trích đoạn tài liệu (đã che thông tin cá nhân) cho nhà cung cấp AI trước khi hỏi.",
        )
    images = [d for d in docs if d.doc.kind == "image"]
    if images and (len(docs) > 1 or req.task not in IMAGE_TASKS):
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Ảnh chỉ hỗ trợ hỏi đáp, tóm tắt hoặc trích xuất, mỗi lần một ảnh.",
        )
    if req.task == "compare" and len(docs) != 2:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="So sánh cần đúng hai tài liệu.")
    if not images and not any(d.doc.chunks for d in docs):
        raise HTTPException(
            status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Tài liệu không có nội dung chữ để phân tích.",
        )

    budget = max(1000, settings.AI_DOC_CONTEXT_CHARS) // max(1, len(docs))
    sent: dict[str, tuple[StoredDocument, Chunk, str]] = {}
    meta, blocks, total_chunks = [], [], 0
    masked: Counter = Counter()
    flagged: list[str] = []

    def clean(value: str) -> str:
        result = redact(value)
        masked.update(result.counts)
        for phrase in review(result.text):
            if phrase not in flagged:
                flagged.append(phrase)
        return result.text

    for index, stored in enumerate(docs, start=1):
        code = f"D{index}"
        chosen = select_chunks(stored.doc.chunks, req.question, req.task, budget)
        total_chunks += len(stored.doc.chunks)
        meta.append({
            "ma": code, "ten": clean(re.sub(r"[-_]+", " ", stored.doc.name)), "loai": stored.doc.kind, "so_trang": stored.doc.pages,
            "so_dong": stored.doc.rows, "sheet": [clean(s) for s in stored.doc.sheets] or None,
            "thong_ke_cot": [{**st, "sheet": clean(st["sheet"]) if st["sheet"] else None, "cot": clean(st["cot"])}
                             for st in _stats_payload(stored)] or None,
            "pham_vi": f"Đã gửi {len(chosen)}/{len(stored.doc.chunks)} đoạn" if stored.doc.kind != "image" else "Ảnh đính kèm",
        })
        for chunk in chosen:
            text = clean(chunk.text)
            source_id = f"{code}:{chunk.id}"
            sent[source_id] = (stored, chunk, text)
            blocks.append(f"[{source_id}] ({chunk.label})\n{text}")

    # TASK 26 (ISSUE-03): nothing that may still identify a person leaves the
    # server unless the user has seen it. The phrases go back only to the
    # document's owner and are never logged.
    if images:
        flagged.insert(0, "Ảnh: máy chủ không đọc được chữ, khuôn mặt hay biển số trong ảnh nên không che được")
    if flagged and not req.allow_unmasked_personal_data:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "code": "pii_review_required",
                "message": "Phần sắp gửi cho AI có thể còn tên người hoặc địa chỉ chưa che được. "
                           "Hãy xem danh sách và xác nhận nếu vẫn muốn gửi.",
                "phrases": flagged[:20],
                "more": max(0, len(flagged) - 20),
            },
        )
    masked_total = sum(masked.values())

    prompt = (
        f"Nhiệm vụ: {TASK_GUIDE[req.task]}\n"
        f"Thông tin tài liệu: {json.dumps(meta, ensure_ascii=False, default=str)}\n"
        + wrap_user_input("\n\n".join(blocks) or "(không có đoạn chữ; xem ảnh đính kèm)", tag="document")
        + "\nYêu cầu của người dùng:\n"
        + wrap_user_input(req.question)
    )
    if images:
        image = images[0].doc
        result = llm.generate_json_media(SYSTEM, prompt, SCHEMA, [MediaPart(image.image_mime, image.image)])
    else:
        result = llm.generate_json(SYSTEM, prompt, SCHEMA)
    data = result.data
    answer = data.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise AIProviderError("AI trả về câu trả lời không đúng định dạng")
    key_points = [p.strip() for p in data.get("key_points") or [] if isinstance(p, str) and p.strip()][:12]

    citations: list[DocumentCitation] = []
    dropped = 0
    for item in data.get("citations") or []:
        if not isinstance(item, dict):
            continue
        source_id = str(item.get("source_id") or "").strip()
        quote = str(item.get("quote") or "").strip()[:300]
        if source_id not in sent:
            dropped += 1
            continue
        stored, chunk, text = sent[source_id]
        citations.append(DocumentCitation(
            document_id=stored.id, document_name=stored.doc.name, source_id=source_id, label=chunk.label,
            quote=quote, verified=bool(quote) and _normalize(quote) in _normalize(text),
        ))

    sources = [t for (_, _, t) in sent.values()] + [json.dumps(m, ensure_ascii=False, default=str) for m in meta]
    sent_count = len(sent)
    coverage: Optional[str] = None
    if not images and sent_count < total_chunks:
        coverage = f"Câu trả lời dựa trên {sent_count}/{total_chunks} đoạn liên quan nhất của tài liệu, không phải toàn bộ."
    return DocumentAnswer(
        answer=answer.strip(),
        key_points=key_points,
        citations=citations[:20],
        dropped_citations=dropped,
        insufficient_information=bool(data.get("insufficient_information")),
        missing=[m for m in data.get("missing") or [] if isinstance(m, str)][:10],
        unverified_numbers=unverified_numbers(" ".join([answer, *key_points]), {}, sources),
        excerpts_sent=sent_count,
        total_excerpts=total_chunks,
        masked_items=masked_total,
        masked_by_kind={k: v for k, v in masked.items() if v},
        unmasked_phrases_confirmed=len(flagged),
        coverage_note=coverage,
        model=result.model,
    )
