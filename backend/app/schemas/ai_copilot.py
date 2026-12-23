"""Schemas for the TASK 24 multimodal Copilot (voice, documents, writing, tools)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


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
