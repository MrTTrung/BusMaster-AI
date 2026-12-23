"""TASK 24 multimodal Copilot endpoints: voice, documents, writing, tools.

Same order of checks as the TASK 17–23 AI endpoints (see ``ai.py``):
authentication and role first, then the per-user and per-IP AI limits, then
the provider. Uploads are read from the raw request body with a hard byte
limit, so an oversized body is refused before it is buffered or parsed, and
nothing is written to disk.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status as http_status
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps.auth import require_roles
from app.api.v1.endpoints.ai import _customer_safe, rate_limited, tracked
from app.api.deps.db import get_db
from app.core.config import settings
from app.models.user import User
from app.schemas.ai_copilot import (
    ActionConfirmRequest,
    ActionResultOut,
    BusinessDecisionListResponse,
    BusinessDecisionOut,
    PendingActionListResponse,
    CopilotCapabilities,
    CopilotMessage,
    CopilotReply,
    ConversationDetail,
    ConversationListResponse,
    ConversationSummary,
    ConversationTurnOut,
    DocumentAnswer,
    DocumentCapabilities,
    DocumentColumnStat,
    DocumentInfo,
    DocumentListResponse,
    DocumentQuestion,
    DocumentSearchResponse,
    ToolInfo,
    ToolListResponse,
    TranscriptionResponse,
    VoiceCapabilities,
    WritingRequest,
    WritingResponse,
)
from app.services.ai.copilot.actions import action_store, cancel_action, confirm_action, prepare_action
from app.services.ai.copilot.conversation import conversation_store
from app.services.ai.business_decisions import DECISIONS, detect
from app.services.ai.copilot.orchestrator import business_reply, handle_message
from app.services.ai.copilot.tools import tools_for
from app.services.ai.documents.assistant import answer_document_question, search
from app.services.ai.documents.parsers import SUPPORTED_EXTENSIONS, parse_document
from app.services.ai.documents.store import StoredDocument, document_store, find, owner_key, upload_limiter
from app.services.ai.llm import LLMClient, get_llm_client
from app.services.ai.writing import write_draft
from app.services.ai.voice import VoiceLanguage, max_wav_bytes, too_long, transcribe

router = APIRouter()

ALL_ROLES = ("ADMIN", "STAFF", "DRIVER", "CUSTOMER")
# Documents and writing are internal tools: staff only for now (least privilege,
# higher cost). Customers and drivers keep voice and the role-scoped Copilot.
DOCUMENT_ROLES = ("ADMIN", "STAFF")


def ai_configured() -> bool:
    provider = (settings.AI_PROVIDER or "").strip().lower()
    return provider == "gemini" and bool((settings.AI_API_KEY or "").strip())


async def read_body_limited(request: Request, limit: int, on_too_large: HTTPException) -> bytes:
    """Read the raw body, refusing as soon as it passes ``limit`` bytes."""
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            if int(declared) > limit:
                raise on_too_large
        except ValueError:
            raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="Content-Length không hợp lệ")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise on_too_large
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/copilot/capabilities", response_model=CopilotCapabilities)
def capabilities(user: User = Depends(require_roles(*ALL_ROLES))) -> CopilotCapabilities:
    """What this user can use right now, so the UI never shows a dead control."""
    return CopilotCapabilities(
        role=user.role,
        ai_enabled=ai_configured(),
        voice=VoiceCapabilities(
            server_stt_enabled=bool(settings.AI_VOICE_SERVER_STT_ENABLED) and ai_configured(),
            max_seconds=settings.AI_VOICE_MAX_SECONDS,
            languages=["vi", "en", "ko"],
        ),
        documents=DocumentCapabilities(
            enabled=(user.role or "").upper() in DOCUMENT_ROLES,
            max_bytes=settings.AI_DOC_MAX_BYTES,
            max_pages=settings.AI_DOC_MAX_PAGES,
            max_rows=settings.AI_DOC_MAX_ROWS,
            max_per_user=settings.AI_DOC_MAX_PER_USER,
            ttl_seconds=settings.AI_DOC_TTL_SECONDS,
            extensions=SUPPORTED_EXTENSIONS,
        ),
        writing_enabled=(user.role or "").upper() in DOCUMENT_ROLES,
        tools=[t.name for t in tools_for(user.role)],
    )


def _stt_disabled() -> HTTPException:
    return HTTPException(
        status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Chép lời phía máy chủ đang tắt (AI_VOICE_SERVER_STT_ENABLED=false). Vui lòng gõ nội dung.",
    )


@router.post("/voice/transcribe", response_model=TranscriptionResponse)
async def transcribe_voice(
    request: Request,
    language: VoiceLanguage = Query("vi"),
    user: User = Depends(rate_limited(*ALL_ROLES)),
) -> TranscriptionResponse:
    """Body: ``audio/wav`` (PCM 16-bit mono). Optional fallback, off by default."""
    if not settings.AI_VOICE_SERVER_STT_ENABLED:
        raise _stt_disabled()
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if content_type not in ("audio/wav", "audio/x-wav", "audio/wave"):
        raise HTTPException(
            status_code=http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Chỉ nhận âm thanh WAV (Content-Type: audio/wav)",
        )
    data = await read_body_limited(request, max_wav_bytes(), too_long())
    factory = request.app.dependency_overrides.get(get_llm_client, get_llm_client)
    llm: LLMClient = factory()
    result = await run_in_threadpool(transcribe, tracked(llm, "voice_transcribe", user), data, language)
    return TranscriptionResponse(**result)


# --- documents (phase 4) -------------------------------------------------------

def _info(stored: StoredDocument) -> DocumentInfo:
    doc = stored.doc
    return DocumentInfo(
        id=stored.id, name=doc.name, kind=doc.kind, size=doc.size, pages=doc.pages, sheets=doc.sheets, rows=doc.rows,
        chars=doc.chars, chunks=len(doc.chunks), width=doc.width, height=doc.height, warnings=doc.warnings,
        stats=[DocumentColumnStat(**vars(s)) for s in doc.stats[:40]],
        personal_data_found=stored.personal_data_found, personal_data_kinds=stored.personal_data_kinds,
        expires_at=datetime.fromtimestamp(stored.expires_at, tz=timezone.utc),
    )


def _too_large_doc() -> HTTPException:
    return HTTPException(
        status_code=http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        detail=f"Tệp lớn hơn {settings.AI_DOC_MAX_BYTES // (1024 * 1024)} MB",
    )


@router.post("/documents", response_model=DocumentInfo, status_code=201)
async def upload_document(
    request: Request,
    filename: str = Query(..., min_length=1, max_length=255),
    user: User = Depends(require_roles(*DOCUMENT_ROLES)),
) -> DocumentInfo:
    """Body: the raw file; Content-Type: its MIME type. Parsed locally, no AI call."""
    retry_after = upload_limiter.hit(str(user.id))
    if retry_after is not None:
        raise HTTPException(
            status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Bạn đã tải lên quá nhiều tệp. Vui lòng thử lại sau {retry_after} giây.",
            headers={"Retry-After": str(retry_after)},
        )
    data = await read_body_limited(request, settings.AI_DOC_MAX_BYTES, _too_large_doc())
    doc = await run_in_threadpool(parse_document, filename, request.headers.get("content-type") or "", data)
    return _info(document_store.put(owner_key(user), doc))


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(user: User = Depends(require_roles(*DOCUMENT_ROLES))) -> DocumentListResponse:
    return DocumentListResponse(items=[_info(d) for d in document_store.list(owner_key(user))])


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str, user: User = Depends(require_roles(*DOCUMENT_ROLES))) -> Response:
    document_store.delete(owner_key(user), document_id)
    return Response(status_code=204)


@router.get("/documents/{document_id}/search", response_model=DocumentSearchResponse)
def search_document(
    document_id: str,
    q: str = Query(..., min_length=2, max_length=200),
    user: User = Depends(require_roles(*DOCUMENT_ROLES)),
) -> DocumentSearchResponse:
    """Keyword search inside the user's own document: no AI call."""
    stored = document_store.get(owner_key(user), document_id)
    return DocumentSearchResponse(document_id=document_id, query=q, hits=search(stored, q))


@router.post("/documents/ask", response_model=DocumentAnswer)
def ask_document(
    body: DocumentQuestion,
    user: User = Depends(rate_limited(*DOCUMENT_ROLES)),
    llm: LLMClient = Depends(get_llm_client),
) -> DocumentAnswer:
    docs = find(owner_key(user), body.document_ids)
    return answer_document_question(tracked(llm, "document_qa", user), docs, body)


# --- writing (phase 5) -----------------------------------------------------------

@router.post("/writing", response_model=WritingResponse)
def write(
    body: WritingRequest,
    user: User = Depends(rate_limited(*DOCUMENT_ROLES)),
    llm: LLMClient = Depends(get_llm_client),
) -> WritingResponse:
    """A draft to preview, edit, copy or download. Nothing is sent to anyone."""
    return write_draft(tracked(llm, "writing", user), body)


# --- orchestrator (phases 6–8) ---------------------------------------------------

@router.get("/copilot/business-decisions", response_model=BusinessDecisionListResponse)
def business_decisions(user: User = Depends(require_roles(*ALL_ROLES))) -> BusinessDecisionListResponse:
    """Open business decisions the assistant does not answer around (TASK 26)."""
    return BusinessDecisionListResponse(items=[
        BusinessDecisionOut(code=d.code, title=d.title, status=d.status, effect=d.effect) for d in DECISIONS
    ])


@router.get("/copilot/tools", response_model=ToolListResponse)
def list_tools(user: User = Depends(require_roles(*ALL_ROLES))) -> ToolListResponse:
    """The tool registry as this user's role sees it."""
    return ToolListResponse(
        role=user.role,
        tools=[ToolInfo(name=t.name, description=t.description, kind=t.kind, api=t.api, confirmation=t.confirmation, result=t.result)
               for t in tools_for(user.role)],
    )


def _staff(user: User) -> bool:
    return (user.role or "").upper() in DOCUMENT_ROLES


@router.post("/copilot/ask", response_model=CopilotReply)
def copilot_ask(
    body: CopilotMessage,
    request: Request,
    user: User = Depends(rate_limited(*ALL_ROLES)),
    db: Session = Depends(get_db),
) -> CopilotReply:
    """One message: at most two AI calls (plan, answer). Writes nothing by
    itself; WRITE tools only return a pending action to confirm."""
    owner = owner_key(user)
    conv = conversation_store.get_or_create(owner, body.conversation_id)
    if not conv.busy.acquire(blocking=False):
        raise HTTPException(status_code=http_status.HTTP_409_CONFLICT, detail="Tin nhắn trước vẫn đang được xử lý. Vui lòng chờ.")
    try:
        # TASK 26 (ISSUE-09): an unapproved business definition gets the
        # backend's fixed answer before any provider is built (no cost, works with AI off).
        decision = detect(body.message)
        if decision is not None:
            reply = business_reply(conv, body, decision)
            conversation_store.touch(conv)
            return reply
        factory = request.app.dependency_overrides.get(get_llm_client, get_llm_client)
        try:
            llm: LLMClient = factory()
            writer = (lambda req: write_draft(tracked(llm, "copilot_draft", user), req)) if _staff(user) else None
            reply = handle_message(
                db, user, conv, body,
                plan_llm=tracked(llm, "copilot_plan", user), answer_llm=tracked(llm, "copilot_answer", user),
                writer=writer, doc_owner=owner, prepare_action=prepare_action,
            )
        except HTTPException as exc:
            # Customers and drivers never see provider or configuration details.
            raise (exc if _staff(user) else _customer_safe(exc)) from None
        conversation_store.touch(conv)
        return reply
    finally:
        conv.busy.release()


# --- confirmed actions (phase 7) ---------------------------------------------------

@router.get("/copilot/actions", response_model=PendingActionListResponse)
def list_actions(user: User = Depends(require_roles(*ALL_ROLES))) -> PendingActionListResponse:
    return PendingActionListResponse(items=[a.out() for a in action_store.list(owner_key(user))])


@router.post("/copilot/actions/{action_id}/confirm", response_model=ActionResultOut)
def confirm(
    action_id: str,
    body: ActionConfirmRequest,
    user: User = Depends(require_roles(*ALL_ROLES)),
    db: Session = Depends(get_db),
) -> ActionResultOut:
    """The user's explicit confirmation. No AI call; the backend re-checks
    role, ownership, expiry and data, then writes once and audits it."""
    result = confirm_action(db, user, action_id)
    action = result.action
    outcome = action.outcome or {}
    return ActionResultOut(
        id=action.id, tool=action.tool, status=action.status, already_executed=result.already_executed,
        message=outcome.get("message"), record=outcome.get("record") or [], link=outcome.get("link"),
    )


@router.post("/copilot/actions/{action_id}/cancel", response_model=ActionResultOut)
def cancel(action_id: str, user: User = Depends(require_roles(*ALL_ROLES))) -> ActionResultOut:
    action = cancel_action(user, action_id)
    return ActionResultOut(id=action.id, tool=action.tool, status=action.status, message="Đã huỷ, không có gì được ghi.")


# --- conversations (phase 8) -------------------------------------------------------

def _ts(value: float) -> datetime:
    return datetime.fromtimestamp(value, tz=timezone.utc)


def _summary(conv) -> ConversationSummary:
    return ConversationSummary(
        id=conv.id, title=conv.title(), turns=len(conv.turns), updated_at=_ts(conv.updated_at),
        expires_at=_ts(conv.updated_at + max(60, settings.AI_CONVERSATION_TTL_SECONDS)),
    )


@router.get("/copilot/conversations", response_model=ConversationListResponse)
def list_conversations(user: User = Depends(require_roles(*ALL_ROLES))) -> ConversationListResponse:
    return ConversationListResponse(
        items=[_summary(c) for c in conversation_store.list(owner_key(user))],
        ttl_seconds=max(60, settings.AI_CONVERSATION_TTL_SECONDS), max_turns=settings.AI_CONVERSATION_MAX_TURNS,
    )


@router.get("/copilot/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, user: User = Depends(require_roles(*ALL_ROLES))) -> ConversationDetail:
    conv = conversation_store.get(owner_key(user), conversation_id)
    summary = _summary(conv)
    return ConversationDetail(
        **summary.model_dump(),
        items=[ConversationTurnOut(role=t.role, text=t.text, at=_ts(t.at), tools=t.tools) for t in conv.turns],
        refs=dict(conv.refs.labels),
    )


@router.delete("/copilot/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, user: User = Depends(require_roles(*ALL_ROLES))) -> Response:
    conversation_store.delete(owner_key(user), conversation_id)
    return Response(status_code=204)
