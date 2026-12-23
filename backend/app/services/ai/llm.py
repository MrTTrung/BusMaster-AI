"""LLM provider adapter for the AI assistant (TASK 17).

Only Google Gemini is implemented, as chosen by the project owner. The rest of
the AI module talks to the small ``LLMClient`` protocol, so the provider stays
interchangeable behind the module (ARCHITECTURE.md §6).

Security:
- The API key travels in the ``x-goog-api-key`` header, never in the URL, so it
  cannot leak through access logs or exception messages that echo the URL.
- Provider error bodies are reduced to a status string before they reach a
  client response.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Optional, Protocol

import httpx
from fastapi import HTTPException, status as http_status

from app.core.config import settings

logger = logging.getLogger(__name__)

TRANSIENT_STATUSES = (500, 503)
RETRIES_ON_TRANSIENT = 1
RETRY_DELAY_SECONDS = 1.5


@dataclass
class LLMResult:
    data: dict[str, Any]
    model: str
    usage: Optional[dict[str, Any]] = None


class LLMClient(Protocol):
    model: str

    def generate_json(
        self, system: str, prompt: str, schema: dict[str, Any]
    ) -> LLMResult: ...


@dataclass(frozen=True)
class MediaPart:
    """Inline audio or image bytes for a multimodal call (TASK 24)."""

    mime_type: str
    data: bytes


class MediaLLMClient(Protocol):
    """Optional capability: a provider that also reads audio or images."""

    model: str

    def generate_json_media(
        self, system: str, prompt: str, schema: dict[str, Any], media: list[MediaPart]
    ) -> LLMResult: ...


class MediaNotSupportedError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=http_status.HTTP_501_NOT_IMPLEMENTED,
            detail="Nhà cung cấp AI hiện tại không hỗ trợ âm thanh hoặc hình ảnh",
        )


class AINotConfiguredError(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI chưa được cấu hình: thiếu AI_API_KEY trong backend/.env",
        )


class AIProviderError(HTTPException):
    def __init__(self, detail: str, status_code: int = http_status.HTTP_502_BAD_GATEWAY) -> None:
        super().__init__(status_code=status_code, detail=detail)


class GeminiClient:
    """Structured-output (JSON schema) calls to the Gemini generateContent API."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str,
        timeout: float,
        transport: Optional[httpx.BaseTransport] = None,
        sleep=time.sleep,
        max_output_tokens: int = 2048,
        thinking_budget: int = 512,
    ) -> None:
        if not api_key:
            raise AINotConfiguredError()
        self._max_output_tokens = max_output_tokens
        self._thinking_budget = thinking_budget
        self._sleep = sleep
        self._api_key = api_key
        self.model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport

    def _generation_config(self, schema: dict[str, Any]) -> dict[str, Any]:
        """Structured output with capped output and thinking tokens (TASK 23).

        maxOutputTokens is the visible-answer cap plus the thinking budget, so a
        model that thinks up to its budget still has room for the JSON.
        """
        # No temperature (TASK 26): current Gemini models ignore it and Google
        # asks clients to remove it, as later models may reject it with HTTP 400.
        config: dict[str, Any] = {
            "responseMimeType": "application/json",
            "responseSchema": schema,
        }
        output_cap = max(1, int(self._max_output_tokens))
        budget = int(self._thinking_budget)
        if budget >= 0:
            config["thinkingConfig"] = {"thinkingBudget": budget}
            output_cap += budget
        config["maxOutputTokens"] = output_cap
        return config

    def generate_json(
        self, system: str, prompt: str, schema: dict[str, Any]
    ) -> LLMResult:
        return self._generate(system, [{"text": prompt}], schema)

    def generate_json_media(
        self, system: str, prompt: str, schema: dict[str, Any], media: list[MediaPart]
    ) -> LLMResult:
        """Audio/image parts first, then the text instruction (TASK 24)."""
        parts: list[dict[str, Any]] = [
            {"inlineData": {"mimeType": part.mime_type, "data": base64.b64encode(part.data).decode("ascii")}}
            for part in media
        ]
        parts.append({"text": prompt})
        return self._generate(system, parts, schema)

    def _generate(
        self, system: str, parts: list[dict[str, Any]], schema: dict[str, Any]
    ) -> LLMResult:
        url =f"{self._base_url}/models/{self.model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": self._generation_config(schema),
        }
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        response = None
        for attempt in range(1 + RETRIES_ON_TRANSIENT):
            try:
                with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                    response = client.post(url, json=body, headers=headers)
            except httpx.TimeoutException as exc:
                raise AIProviderError(
                    "Dịch vụ AI không phản hồi kịp (timeout)",
                    status_code=http_status.HTTP_504_GATEWAY_TIMEOUT,
                ) from exc
            except httpx.HTTPError as exc:
                raise AIProviderError(f"Không kết nối được dịch vụ AI ({type(exc).__name__})") from exc
            if response.status_code in TRANSIENT_STATUSES and attempt < RETRIES_ON_TRANSIENT:
                logger.warning("Gemini HTTP %s, retrying once", response.status_code)
                self._sleep(RETRY_DELAY_SECONDS)
                continue
            break

        if response.status_code != 200:
            raise _map_provider_error(response)

        payload = response.json()
        feedback = payload.get("promptFeedback") or {}
        if feedback.get("blockReason"):
            raise AIProviderError(f"AI từ chối xử lý yêu cầu ({feedback['blockReason']})")

        candidates = payload.get("candidates") or []
        if not candidates:
            raise AIProviderError("AI không trả về kết quả")
        if candidates[0].get("finishReason") == "MAX_TOKENS":
            # The JSON is cut off; never try to use a partial answer.
            logger.warning("Gemini output reached the token limit (AI_MAX_OUTPUT_TOKENS)")
            raise AIProviderError("AI trả lời quá dài nên bị cắt (vượt giới hạn token đầu ra). Vui lòng thử câu ngắn hơn.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            logger.warning("Gemini returned non-JSON output (finishReason=%s)", candidates[0].get("finishReason"))
            raise AIProviderError("AI trả về dữ liệu không đúng định dạng JSON") from exc
        if not isinstance(data, dict):
            raise AIProviderError("AI trả về dữ liệu không đúng định dạng")
        return LLMResult(
            data=data,
            model=payload.get("modelVersion") or self.model,
            usage=payload.get("usageMetadata"),
        )


def _map_provider_error(response: httpx.Response) -> AIProviderError:
    """Translate a Gemini error into a safe client error (never the request or key)."""
    code = response.status_code
    summary = _provider_error_status(response)
    if code in (401, 403) or (code == 400 and "API_KEY" in summary.upper().replace(" ", "_")):
        return AIProviderError(
            "AI_API_KEY không hợp lệ hoặc không có quyền gọi Gemini; kiểm tra lại backend/.env "
            f"(HTTP {code}: {summary})"
        )
    if code == 429:
        return AIProviderError(
            f"Đã vượt giới hạn request của Gemini, vui lòng thử lại sau (HTTP 429: {summary})",
            status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
        )
    if code == 404:
        return AIProviderError(f"Model AI '{settings.AI_MODEL}' không tồn tại hoặc không được hỗ trợ (HTTP 404: {summary})")
    if code in TRANSIENT_STATUSES:
        return AIProviderError(
            f"Gemini tạm thời không khả dụng, vui lòng thử lại (HTTP {code}: {summary})",
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return AIProviderError(f"Dịch vụ AI trả lỗi HTTP {code}: {summary}")


def _provider_error_status(response: httpx.Response) -> str:
    """Return the provider's short error status/message; never the request."""
    try:
        error = response.json().get("error") or {}
    except ValueError:
        return "không rõ"
    message = str(error.get("message") or "")[:200]
    return " - ".join(part for part in (str(error.get("status") or ""), message) if part) or "không rõ"


def get_llm_client() -> LLMClient:
    """FastAPI dependency. Tests override it; production builds the configured provider."""
    provider = (settings.AI_PROVIDER or "").strip().lower()
    if provider == "disabled":
        raise AIProviderError(
            "AI đang tắt (AI_PROVIDER=disabled trong cấu hình backend)",
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    if provider != "gemini":
        raise AIProviderError(
            f"AI_PROVIDER '{settings.AI_PROVIDER}' chưa được hỗ trợ (chỉ có 'gemini')",
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return GeminiClient(
        api_key=(settings.AI_API_KEY or "").strip(),
        model=settings.AI_MODEL,
        base_url=settings.AI_API_BASE_URL,
        timeout=settings.AI_TIMEOUT_SECONDS,
        max_output_tokens=settings.AI_MAX_OUTPUT_TOKENS,
        thinking_budget=settings.AI_THINKING_BUDGET,
    )
