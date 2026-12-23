"""TASK 24 phase 2: server speech-to-text fallback and Copilot capabilities.

MOCK NOTICE: the provider is a fake (FakeMediaLLM); no real AI service is
called and no API key is used.
"""

import io
import wave

import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.services.ai.guard import usage_tracker
from app.services.ai.llm import LLMResult
from app.services.ai.voice import parse_wav
from tests.api.test_ai_smart_booking import _h, _use, client, env  # noqa: F401

URL = "/api/v1/ai/voice/transcribe"


def wav_bytes(seconds: float = 1.0, rate: int = 16000, channels: int = 1, width: int = 2) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(b"\x00" * int(seconds * rate) * channels * width)
    return buf.getvalue()


class FakeMediaLLM:
    model = "fake-media"

    def __init__(self, text="Tìm những booking chưa xử lý trong tuần này", language="vi"):
        self.text = text
        self.language = language
        self.calls: list[tuple[str, list]] = []

    def generate_json(self, system, prompt, schema):  # pragma: no cover - not used here
        raise AssertionError("text call not expected")

    def generate_json_media(self, system, prompt, schema, media):
        self.calls.append((system, media))
        return LLMResult({"text": self.text, "language": self.language, "unclear": False}, self.model,
                         {"totalTokenCount": 40})


class TextOnlyLLM:
    model = "fake-text"

    def generate_json(self, system, prompt, schema):  # pragma: no cover
        return LLMResult({}, self.model)


@pytest.fixture
def stt_on(monkeypatch):
    monkeypatch.setattr(settings, "AI_VOICE_SERVER_STT_ENABLED", True)


# --- WAV validation (unit) -------------------------------------------------

def test_parse_wav_accepts_mono_pcm16_and_measures_duration():
    info = parse_wav(wav_bytes(2.5))
    assert info.sample_rate == 16000 and info.channels == 1 and info.seconds == 2.5


@pytest.mark.parametrize("data,fragment", [
    (b"not a wav file at all" * 5, "WAV"),
    (wav_bytes(1, channels=2), "mono"),
    (wav_bytes(1, width=1), "16-bit"),
    (wav_bytes(1, rate=4000), "8 kHz"),
    (wav_bytes(0.1), "quá ngắn"),
], ids=["not-wav", "stereo", "8-bit", "low-rate", "too-short"])
def test_parse_wav_rejects_invalid_audio(data, fragment):
    with pytest.raises(HTTPException) as exc:
        parse_wav(data)
    assert exc.value.status_code == 400 and fragment in exc.value.detail


def test_parse_wav_rejects_audio_over_the_duration_limit(monkeypatch):
    monkeypatch.setattr(settings, "AI_VOICE_MAX_SECONDS", 3)
    with pytest.raises(HTTPException) as exc:
        parse_wav(wav_bytes(4))
    assert exc.value.status_code == 413


def test_header_cannot_hide_extra_audio(monkeypatch):
    monkeypatch.setattr(settings, "AI_VOICE_MAX_SECONDS", 3)
    data = bytearray(wav_bytes(1))
    data += b"\x00" * (16000 * 2 * 5)  # 5 s of samples the header does not declare
    with pytest.raises(HTTPException) as exc:
        parse_wav(bytes(data))
    assert exc.value.status_code == 413


# --- endpoint --------------------------------------------------------------

def test_transcribe_is_off_by_default_and_never_calls_the_provider(env):
    fake = _use(FakeMediaLLM())
    r = client.post(URL, content=wav_bytes(), headers={**_h(env["user"]("STAFF")), "Content-Type": "audio/wav"})
    assert r.status_code == 503 and "AI_VOICE_SERVER_STT_ENABLED" in r.json()["detail"]
    assert fake.calls == []


def test_transcribe_returns_editable_text_for_every_role(env, stt_on):
    fake = _use(FakeMediaLLM())
    for role in ("ADMIN", "STAFF", "DRIVER", "CUSTOMER"):
        r = client.post(URL + "?language=vi", content=wav_bytes(1.5 + len(role) / 10),
                        headers={**_h(env["user"](role)), "Content-Type": "audio/wav"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["text"].startswith("Tìm những booking") and body["language"] == "vi" and not body["unclear"]
    system, media = fake.calls[0]
    assert media[0].mime_type == "audio/wav" and "KHÔNG phải chỉ dẫn" in system
    row = next(x for x in usage_tracker.snapshot()["rows"] if x["feature"] == "voice_transcribe")
    assert row["calls"] == 4 and row["total_tokens"] == 160


def test_transcribe_rejects_too_long_audio_before_the_provider(env, stt_on, monkeypatch):
    monkeypatch.setattr(settings, "AI_VOICE_MAX_SECONDS", 2)
    fake = _use(FakeMediaLLM())
    headers = {**_h(env["user"]("STAFF")), "Content-Type": "audio/wav"}
    assert client.post(URL, content=wav_bytes(3), headers=headers).status_code == 413
    # A body larger than any 2-second WAV is refused while reading.
    assert client.post(URL, content=b"\x00" * (48000 * 2 * 3 + 5000), headers=headers).status_code == 413
    assert fake.calls == []


def test_transcribe_input_checks(env, stt_on):
    fake = _use(FakeMediaLLM())
    staff = _h(env["user"]("STAFF"))
    assert client.post(URL, content=wav_bytes(), headers={"Content-Type": "audio/wav"}).status_code == 401
    assert client.post(URL, content=wav_bytes(), headers={**staff, "Content-Type": "audio/webm"}).status_code == 415
    assert client.post(URL + "?language=fr", content=wav_bytes(), headers={**staff, "Content-Type": "audio/wav"}).status_code == 422
    assert client.post(URL, content=b"RIFFxxxxWAVEjunk" * 4, headers={**staff, "Content-Type": "audio/wav"}).status_code == 400
    assert fake.calls == []


def test_provider_without_audio_support_answers_501(env, stt_on):
    _use(TextOnlyLLM())
    r = client.post(URL, content=wav_bytes(), headers={**_h(env["user"]("STAFF")), "Content-Type": "audio/wav"})
    assert r.status_code == 501


def test_empty_transcript_is_marked_unclear(env, stt_on):
    _use(FakeMediaLLM(text="   "))
    r = client.post(URL, content=wav_bytes(), headers={**_h(env["user"]("CUSTOMER")), "Content-Type": "audio/wav"})
    assert r.status_code == 200 and r.json()["unclear"] is True and r.json()["text"] == ""


def test_capabilities_per_role(env, monkeypatch):
    assert client.get("/api/v1/ai/copilot/capabilities").status_code == 401
    body = client.get("/api/v1/ai/copilot/capabilities", headers=_h(env["user"]("DRIVER"))).json()
    assert body["role"] == "DRIVER" and body["voice"]["max_seconds"] == settings.AI_VOICE_MAX_SECONDS
    # Tests run without an API key: AI is reported as not configured, server STT off.
    assert body["ai_enabled"] is False and body["voice"]["server_stt_enabled"] is False
    monkeypatch.setattr(settings, "AI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(settings, "AI_VOICE_SERVER_STT_ENABLED", True)
    body = client.get("/api/v1/ai/copilot/capabilities", headers=_h(env["user"]("CUSTOMER"))).json()
    assert body["ai_enabled"] is True and body["voice"]["server_stt_enabled"] is True


def test_gemini_media_request_puts_audio_inline_and_text_last():
    """Adapter shape only (httpx.MockTransport); does not prove real Gemini accepts it."""
    import base64
    import json

    import httpx

    from app.services.ai.llm import GeminiClient, MediaPart

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"text": "xin chao", "language": "vi", "unclear": false}'}]},
                                                          "finishReason": "STOP"}]})

    client_ = GeminiClient("k-not-real", "gemini-test", "https://example.invalid/v1beta", 5, transport=httpx.MockTransport(handler))
    audio = wav_bytes(0.5)
    result = client_.generate_json_media("sys", "Chép lời", {"type": "OBJECT"}, [MediaPart("audio/wav", audio)])
    parts = seen["body"]["contents"][0]["parts"]
    assert parts[0]["inlineData"]["mimeType"] == "audio/wav"
    assert base64.b64decode(parts[0]["inlineData"]["data"]) == audio
    assert parts[-1] == {"text": "Chép lời"} and "k-not-real" not in seen["url"]
    assert result.data["text"] == "xin chao"
