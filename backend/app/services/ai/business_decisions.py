"""Business decisions the assistant must not answer around (TASK 26, ISSUE-09).

The status of each open decision lives here, in the backend, so a refusal is
never worded by the model. ``detect`` is a deterministic check that runs before
any AI call: a question that depends on an unapproved definition gets a fixed
answer from this module and costs nothing.

Statuses and titles come from docs/ai/AI_SYSTEM_AUDIT.md and
docs/ai/AI_UPGRADE_ROADMAP.md. Nothing here defines a rule: when a decision is
approved its entry is changed or removed together with the code that applies it.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Optional

# Kinds of "cannot answer" the copilot reports, each worded by the backend.
REFUSAL_PERMISSION = "permission"      # the role may not use what the question needs
REFUSAL_NOT_APPROVED = "not_approved"  # the business rule or definition is not approved yet
REFUSAL_NO_DATA = "no_data"            # the lookups ran and found nothing
# A system error is not a reply: it is an HTTP 5xx with a backend message.

PENDING = "PENDING_BUSINESS_APPROVAL"


@dataclass(frozen=True)
class BusinessDecision:
    code: str
    title: str
    status: str
    effect: str          # what the system does meanwhile
    answer: str          # the fixed reply when a question depends on it
    patterns: tuple[str, ...] = ()


DECISIONS: tuple[BusinessDecision, ...] = (
    BusinessDecision(
        code="P-01",
        title="Định nghĩa doanh thu và lợi nhuận",
        status=PENDING,
        effect="Không tính và không gọi bất kỳ số nào là doanh thu hay lợi nhuận.",
        answer=(
            "Tôi chưa trả lời được câu hỏi về doanh thu hoặc lợi nhuận: định nghĩa doanh thu và lợi nhuận "
            "đang chờ phê duyệt nghiệp vụ (P-01), nên hệ thống chưa tính các số này. "
            "Bạn có thể hỏi số đơn hoặc \"tổng giá chốt\" trên đơn (tổng giá nhân viên đã chốt, không phải doanh thu), "
            "hoặc xem trang Phân tích đơn đặt."
        ),
        patterns=(r"doanh thu", r"loi nhuan", r"\blai lo\b", r"\blo lai\b", r"\brevenue", r"\bprofit", r"\bmargin\b",
                  r"\bturnover\b", r"\bearnings?\b"),
    ),
    BusinessDecision(
        code="P-02",
        title="Công thức tính giá vé / báo giá",
        status=PENDING,
        effect="Không tính, không ước tính và không đề xuất giá.",
        answer=(
            "Tôi chưa tính hay ước tính được giá: công thức giá đang chờ phê duyệt nghiệp vụ (P-02), "
            "nên giá chỉ do nhân viên báo trên từng đơn. Bạn có thể xem giá đã báo hoặc đã chốt của một đơn cụ thể."
        ),
        patterns=(r"(cach|cong thuc|quy tac|bang) (tinh )?gia", r"\btinh gia\b", r"\bdinh gia\b",
                  r"\b(uoc tinh|du tinh|de xuat|goi y) (muc )?gia\b",
                  r"\bpricing\b", r"\bfare (formula|calculation)\b", r"\b(estimate|calculate) (the )?(price|fare)\b"),
                  # Not matched on purpose: "giá của đơn DH-12 là bao nhiêu" asks for a price
                  # staff already quoted, which is data, not a formula.
    ),
    BusinessDecision(
        code="D-08/Q6",
        title="Giãn cách, thời gian nghỉ, chặn xếp chuyến khi bảo dưỡng",
        status=PENDING,
        effect="Chỉ cảnh báo \"cần kiểm tra\", không tự loại xe hay tài xế.",
        answer=(
            "Quy tắc giãn cách, thời gian nghỉ và chặn xếp chuyến khi xe bảo dưỡng đang chờ phê duyệt nghiệp vụ (D-08/Q6). "
            "Hệ thống chỉ cảnh báo để bạn kiểm tra, không tự loại xe hay tài xế."
        ),
        # Not detected: questions about maintenance conflicts still get the
        # data, with this decision shown as a note by the tools.
    ),
)

BY_CODE = {d.code: d for d in DECISIONS}


def _fold(text: str) -> str:
    """Lowercase without diacritics, so 'Doanh Thu', 'doanh thu' and 'doanh thu' match alike."""
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


_COMPILED = tuple((d, tuple(re.compile(p) for p in d.patterns)) for d in DECISIONS if d.patterns)


def detect(message: str) -> Optional[BusinessDecision]:
    """The first unapproved decision the message depends on, or None."""
    folded = _fold(message or "")
    for decision, patterns in _COMPILED:
        if any(p.search(folded) for p in patterns):
            return decision
    return None
