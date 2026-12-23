"""TASK 24 multimodal Copilot endpoints: voice, documents, writing, tools.

Same order of checks as the TASK 17–23 AI endpoints (see ``ai.py``):
authentication and role first, then the per-user and per-IP AI limits, then
the provider. Uploads are read from the raw request body with a hard byte
limit, so an oversized body is refused before it is buffered or parsed, and
nothing is written to disk.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status as http_status
from starlette.concurrency import run_in_threadpool

from app.api.deps.auth import require_roles
from app.api.v1.endpoints.ai import rate_limited, tracked
from app.core.config import settings
from app.models.user import User
from app.schemas.ai_copilot import (
    CopilotCapabilities,
    DocumentCapabilities,
    TranscriptionResponse,
    VoiceCapabilities,
)
from app.services.ai.llm import LLMClient, get_llm_client
from app.services.ai.voice import VoiceLanguage, max_wav_bytes, too_long, transcribe

router = APIRouter()

ALL_ROLES = ("ADMIN", "STAFF", "DRIVER", "CUSTOMER")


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
            enabled=False,
            max_bytes=settings.AI_DOC_MAX_BYTES,
            max_pages=settings.AI_DOC_MAX_PAGES,
            max_rows=settings.AI_DOC_MAX_ROWS,
            max_per_user=settings.AI_DOC_MAX_PER_USER,
            ttl_seconds=settings.AI_DOC_TTL_SECONDS,
            extensions=[],
        ),
        writing_enabled=False,
        tools=[],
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
