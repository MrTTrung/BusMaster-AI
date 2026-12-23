"""Schemas for the TASK 24 multimodal Copilot (voice, documents, writing, tools)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator


class VoiceCapabilities(BaseModel):
    browser_stt: str = "web-speech"
    server_stt_enabled: bool
    max_seconds: int
    languages: list[str]


class DocumentCapabilities(BaseModel):
    enabled: bool
    max_bytes: int
    max_pages: int
    max_rows: int
    max_per_user: int
    ttl_seconds: int
    extensions: list[str]


class CopilotCapabilities(BaseModel):
    role: str
    ai_enabled: bool
    voice: VoiceCapabilities
    documents: DocumentCapabilities
    writing_enabled: bool
    tools: list[str]


class TranscriptionResponse(BaseModel):
    text: str
    language: str
    unclear: bool
    seconds: float
    model: Optional[str] = None


# --- documents (phase 4) -----------------------------------------------------

DocumentTask = Literal["qa", "summarize", "extract", "explain_table", "compare", "find", "report"]


class DocumentColumnStat(BaseModel):
    sheet: str
    column: str
    numeric_count: int
    total_count: int
    minimum: Optional[float] = None
    maximum: Optional[float] = None
    total: Optional[float] = None
    mean: Optional[float] = None


class DocumentInfo(BaseModel):
    id: str
    name: str
    kind: str
    size: int
    pages: Optional[int] = None
    sheets: list[str] = []
    rows: Optional[int] = None
    chars: int
    chunks: int
    width: Optional[int] = None
    height: Optional[int] = None
    warnings: list[str] = []
    stats: list[DocumentColumnStat] = []
    personal_data_found: int
    # TASK 26: items masked per kind (email, phone, id_number, name, address).
    personal_data_kinds: dict[str, int] = {}
    expires_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentInfo]


class DocumentSearchHit(BaseModel):
    chunk_id: str
    label: str
    snippet: str
    score: float


class DocumentSearchResponse(BaseModel):
    document_id: str
    query: str
    hits: list[DocumentSearchHit]


class DocumentQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_ids: list[str] = Field(..., min_length=1, max_length=2)
    question: str = Field(..., min_length=3, max_length=1000)
    task: DocumentTask = "qa"
    # The user must agree, for every question, to send masked excerpts (or the
    # image) to the AI provider.
    consent: bool = False
    # TASK 26 (ISSUE-03): rules cannot recognise every name or address. When the
    # excerpts still contain phrases that may be personal data (or the document
    # is an image the server cannot read), the request is refused with 409
    # "pii_review_required" and the phrases; it is sent only if the user has
    # looked at them and sets this flag.
    allow_unmasked_personal_data: bool = False

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Câu hỏi quá ngắn")
        return value


class DocumentCitation(BaseModel):
    document_id: str
    document_name: str
    source_id: str
    label: str
    quote: str
    verified: bool


class DocumentAnswer(BaseModel):
    answer: str
    key_points: list[str]
    citations: list[DocumentCitation]
    dropped_citations: int = 0
    insufficient_information: bool
    missing: list[str]
    unverified_numbers: list[str]
    excerpts_sent: int
    total_excerpts: int
    masked_items: int
    masked_by_kind: dict[str, int] = {}
    # Phrases the user confirmed to send unmasked (empty when nothing was flagged).
    unmasked_phrases_confirmed: int = 0
    coverage_note: Optional[str] = None
    model: Optional[str] = None


# --- writing (phase 5) ---------------------------------------------------------

WritingTask = Literal[
    "email", "report", "notice", "customer_message", "summarize", "translate", "proofread", "rewrite_professional",
]


class WritingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: WritingTask
    text: str = Field(..., min_length=1, max_length=8000)
    instructions: Optional[str] = Field(None, max_length=1000)
    audience: Optional[str] = Field(None, max_length=120)
    target_language: Literal["vi", "en", "ko"] = "vi"
    tone: Literal["formal", "friendly", "neutral"] = "formal"

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Nội dung không được để trống")
        return value


class WritingResponse(BaseModel):
    task: str
    language: str
    title: str
    content: str
    notes: list[str]
    placeholders: list[str]
    warnings: list[str]
    unverified_numbers: list[str]
    personal_items_hidden: int
    model: Optional[str] = None


# --- orchestrator (phases 6–8) ---------------------------------------------------

PAGE_PATTERN = r"^[a-z0-9\-/]{1,60}$"


class CopilotMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(None, max_length=64)
    # Where the user is working (e.g. "admin/trips"); a hint for the AI only.
    page: Optional[str] = Field(None, pattern=PAGE_PATTERN)

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tin nhắn không được để trống")
        return value


class CopilotToolResult(BaseModel):
    tool: str
    kind: str
    ok: bool
    title: str
    summary: str
    error: Optional[str] = None
    columns: list[str] = []
    rows: list[list[str]] = []
    notes: list[str] = []
    link: Optional[str] = None
    draft: Optional[WritingResponse] = None


class RejectedToolCall(BaseModel):
    tool: str
    reason: str


class PendingActionOut(BaseModel):
    id: str
    tool: str
    title: str
    impact: list[str]
    fields: list[list[str]]
    warnings: list[str] = []
    expires_at: datetime
    status: str


class CopilotRefusal(BaseModel):
    """Why the copilot could not answer, worded by the backend (TASK 26, ISSUE-09).

    kind: permission | not_approved | no_data. A system error is an HTTP 5xx, not a reply.
    """

    kind: str
    code: Optional[str] = None  # business decision code for not_approved, e.g. P-01
    message: str


class BusinessDecisionOut(BaseModel):
    code: str
    title: str
    status: str
    effect: str


class BusinessDecisionListResponse(BaseModel):
    items: list[BusinessDecisionOut]


class CopilotReply(BaseModel):
    conversation_id: str
    mode: str
    answer: str
    tool_results: list[CopilotToolResult] = []
    rejected_calls: list[RejectedToolCall] = []
    pending_actions: list[PendingActionOut] = []
    follow_up: list[str] = []
    unverified_numbers: list[str] = []
    refs: dict[str, str] = {}
    model: Optional[str] = None
    refusal: Optional[CopilotRefusal] = None


class ToolInfo(BaseModel):
    name: str
    description: str
    kind: str
    api: str
    confirmation: str
    result: str


class ToolListResponse(BaseModel):
    role: str
    tools: list[ToolInfo]


class ConversationTurnOut(BaseModel):
    role: str
    text: str
    at: datetime
    tools: list[str] = []


class ConversationSummary(BaseModel):
    id: str
    title: str
    turns: int
    updated_at: datetime
    expires_at: datetime


class ConversationDetail(ConversationSummary):
    items: list[ConversationTurnOut]
    refs: dict[str, str] = {}


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]
    ttl_seconds: int
    max_turns: int


# --- confirmed actions (phase 7) ---------------------------------------------------

class ActionConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Must be the JSON boolean true: an explicit user decision, never a default.
    # StrictBool + the check below (TASK 25): Literal[True] alone also accepted
    # 1 and 1.0, because 1 == True in Python.
    confirm: StrictBool

    @field_validator("confirm")
    @classmethod
    def _must_be_true(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("confirm must be true")
        return value


class ActionResultOut(BaseModel):
    id: str
    tool: str
    status: str
    already_executed: bool = False
    message: Optional[str] = None
    record: list[list[str]] = []
    link: Optional[str] = None


class PendingActionListResponse(BaseModel):
    items: list[PendingActionOut]
