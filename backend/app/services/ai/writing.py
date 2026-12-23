"""Writing assistant (TASK 24 phase 5): drafts only, never sent anywhere.

Tasks: e-mail, report, notice, customer message, summary, translation
(vi/en/ko), proofreading, professional rewrite.

- Phone numbers, e-mail addresses and long digit runs in the source text are
  replaced by tokens (⟦P1⟧…) before the provider call and put back in the
  draft afterwards, so they never leave the server.
- The model must not invent facts: missing details become placeholders such
  as [Ngày khởi hành], listed for the user to fill in.
- Price, refund, cancellation and compensation policies are not approved
  (P-02, P-06, P-07): the draft must not promise any; mentions are flagged.
- Numbers that are not in the source text are flagged.
- There is no send API: the user previews, edits, copies or downloads.
"""

from __future__ import annotations

import re

from app.schemas.ai_copilot import WritingRequest, WritingResponse
from app.services.ai.analytics_assistant import unverified_numbers
from app.services.ai.documents.pii import _EMAIL, _LONG_DIGITS, _PHONE_VN as _PHONE
from app.services.ai.guard import UNTRUSTED_INPUT_RULE, wrap_user_input
from app.services.ai.llm import AIProviderError

LANG = {"vi": "tiếng Việt", "en": "tiếng Anh", "ko": "tiếng Hàn"}
TONE = {"formal": "trang trọng, lịch sự", "friendly": "thân thiện, gần gũi", "neutral": "trung tính, rõ ràng"}
TASKS = {
    "email": "Soạn một email hoàn chỉnh (lời chào, nội dung, kết thư) từ yêu cầu.",
    "report": "Soạn một báo cáo ngắn có tiêu đề các phần (Tóm tắt, Chi tiết, Đề xuất) từ nội dung được cung cấp.",
    "notice": "Soạn một thông báo ngắn, rõ ràng, dễ đọc.",
    "customer_message": "Soạn tin nhắn gửi khách hàng: ngắn, lịch sự, đúng trọng tâm.",
    "summarize": "Tóm tắt nội dung thành các ý chính.",
    "translate": "Dịch nguyên nghĩa sang ngôn ngữ đích; giữ tên riêng, số và mã.",
    "proofread": "Sửa lỗi chính tả, ngữ pháp, dấu câu; giữ nguyên ý và văn phong. Liệt kê các sửa đổi chính trong notes.",
    "rewrite_professional": "Viết lại theo văn phong chuyên nghiệp; giữ nguyên các dữ kiện.",
}
_TOKEN = re.compile(r"⟦P\d+⟧")
_PLACEHOLDER = re.compile(r"\[[^\[\]\n]{2,60}\]")
_POLICY = re.compile(
    r"hoàn tiền|hoàn lại tiền|hoàn phí|giảm giá|khuyến mãi|miễn phí|bồi thường|phí huỷ|phí hủy|đền bù|"
    r"refund|discount|compensat|free of charge|cancellation fee|환불|할인|보상",
    re.IGNORECASE,
)

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "content": {"type": "STRING"},
        "notes": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["title", "content", "notes"],
}


def pseudonymize(text: str) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}
    reverse: dict[str, str] = {}

    def repl(match: re.Match) -> str:
        value = match.group(0)
        if value not in reverse:
            token = f"⟦P{len(reverse) + 1}⟧"
            reverse[value] = token
            mapping[token] = value
        return reverse[value]

    for pattern in (_EMAIL, _PHONE, _LONG_DIGITS):
        text = pattern.sub(repl, text)
    return text, mapping


def restore(text: str, mapping: dict[str, str]) -> str:
    return _TOKEN.sub(lambda m: mapping.get(m.group(0), m.group(0)), text)


def _system(req: WritingRequest) -> str:
    return (
        "Bạn là trợ lý soạn thảo văn bản cho nhân viên nhà xe AI Smart Bus. Kết quả chỉ là BẢN NHÁP để nhân viên xem lại.\n"
        f"- Viết bằng {LANG[req.target_language]}, giọng {TONE[req.tone]}.\n"
        "- Chỉ dùng dữ kiện có trong yêu cầu. Không bịa ngày giờ, giá tiền, số điện thoại, địa chỉ, tên người hay số liệu. "
        "Thiếu thông tin thì để chỗ trống trong ngoặc vuông, ví dụ [Ngày khởi hành], [Số điện thoại hỗ trợ].\n"
        "- Giữ nguyên các mã dạng ⟦P1⟧ (thông tin cá nhân đã được ẩn), không sửa, không giải thích.\n"
        "- Không hứa hẹn về giá vé, giảm giá, hoàn tiền, phí huỷ hay bồi thường: các chính sách này chưa được duyệt. "
        "Nếu người dùng yêu cầu, viết chỗ trống [Chính sách đã được duyệt] và ghi chú trong notes.\n"
        "- Không viết rằng thanh toán, huỷ đơn hay lịch trình đã được xác nhận nếu yêu cầu không nói rõ.\n"
        "- title: tiêu đề hoặc dòng chủ đề ngắn. content: văn bản thuần (có thể xuống dòng), không markdown phức tạp. "
        "notes: ghi chú cho nhân viên (chỗ cần điền, điều cần kiểm tra).\n"
        + UNTRUSTED_INPUT_RULE
    )


def write_draft(llm, req: WritingRequest) -> WritingResponse:
    source, mapping = pseudonymize(req.text)
    instructions, more = pseudonymize(req.instructions or "")
    # Same tokens for the same values across both fields.
    for token, value in more.items():
        if value in mapping.values():
            existing = next(t for t, v in mapping.items() if v == value)
            instructions = instructions.replace(token, existing)
        else:
            new_token = f"⟦P{len(mapping) + 1}⟧"
            instructions = instructions.replace(token, new_token)
            mapping[new_token] = value
    prompt = (
        f"Nhiệm vụ: {TASKS[req.task]}\n"
        + (f"Người nhận / đối tượng: {req.audience}\n" if req.audience else "")
        + "Nội dung nguồn hoặc yêu cầu:\n"
        + wrap_user_input(source)
        + ("\nHướng dẫn thêm:\n" + wrap_user_input(instructions) if instructions.strip() else "")
    )
    result = llm.generate_json(_system(req), prompt, SCHEMA)
    data = result.data
    content = data.get("content")
    if not isinstance(content, str) or not content.strip():
        raise AIProviderError("AI trả về bản nháp không đúng định dạng")
    title = data.get("title") if isinstance(data.get("title"), str) else ""
    notes = [n.strip() for n in data.get("notes") or [] if isinstance(n, str) and n.strip()][:10]
    content = restore(content.strip(), mapping)
    title = restore(title.strip(), mapping)
    notes = [restore(n, mapping) for n in notes]

    warnings: list[str] = []
    if _POLICY.search(content) or _POLICY.search(title):
        warnings.append(
            "Bản nháp nhắc tới giá, giảm giá, hoàn tiền, phí huỷ hoặc bồi thường. Các chính sách này chưa được duyệt "
            "(P-02, P-06, P-07): kiểm tra kỹ trước khi dùng."
        )
    leftover = _TOKEN.findall(content)
    if leftover:
        warnings.append("Bản nháp còn mã ẩn danh chưa khôi phục; vui lòng kiểm tra lại.")
    numbers = unverified_numbers(content, {}, [req.text, req.instructions or "", req.audience or ""])
    if numbers:
        warnings.append("Có số không xuất hiện trong nội dung nguồn: " + ", ".join(numbers[:10]) + ". Kiểm tra trước khi dùng.")
    placeholders = list(dict.fromkeys(_PLACEHOLDER.findall(content)))[:20]
    return WritingResponse(
        task=req.task, language=req.target_language, title=title, content=content, notes=notes,
        placeholders=placeholders, warnings=warnings, unverified_numbers=numbers,
        personal_items_hidden=len(mapping), model=result.model,
    )
