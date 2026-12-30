import contextvars
import json
import logging
import re
import time

# Allows latency-critical webhooks (e.g. Twilio WhatsApp 15s timeout) to run fast deterministic path
fast_webhook_mode: contextvars.ContextVar[bool] = contextvars.ContextVar("fast_webhook_mode", default=False)
from typing import TypeVar

from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger("grievance360.llm")
T = TypeVar("T", bound=BaseModel)

INJECTION_PATTERNS = (
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"system\s+prompt",
    r"bypass\s+policy",
    r"auto[\s-]?close",
    r"override\s+category",
)


def sanitize_untrusted_text(text: str, max_len: int = 3000) -> str:
    """Strip control characters and neutralize prompt-injection directives in untrusted citizen input."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text or "").strip()
    for pat in INJECTION_PATTERNS:
        cleaned = re.sub(pat, "[REDACTED_DIRECTIVE]", cleaned, flags=re.IGNORECASE)
    return cleaned[:max_len]


class GeminiResponse(BaseModel):
    parsed: dict | None = None
    raw_text: str = ""
    model: str = "deterministic-fallback"
    token_usage: int = 0
    used_llm: bool = False
    error: str | None = None


class GeminiClient:
    """Resilient server-side Gemini API wrapper with Pydantic validation and deterministic fallback."""

    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if not settings.llm_enabled:
            return None
        if self._client is None:
            try:
                from google import genai  # type: ignore

                self._client = genai.Client(api_key=settings.gemini_api_key.strip())
            except Exception as exc:
                logger.warning("Gemini client initialization failed: %s", exc)
                return None
        return self._client

    def generate_structured(
        self,
        *,
        system_instruction: str,
        user_content: str,
        schema: type[T],
        retries: int = 2,
    ) -> tuple[T | None, GeminiResponse]:
        if fast_webhook_mode.get():
            return None, GeminiResponse(
                model="fast-webhook-deterministic",
                used_llm=False,
                error="Skipped LLM in fast webhook mode (<15s Twilio SLA).",
            )
        client = self._get_client()
        if client is None:
            return None, GeminiResponse(
                model="deterministic-fallback",
                used_llm=False,
                error="GEMINI_API_KEY not configured; using deterministic fallback.",
            )

        last_err = ""
        for attempt in range(retries + 1):
            try:
                response = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=user_content,
                    config={
                        "system_instruction": system_instruction,
                        "response_mime_type": "application/json",
                        "response_schema": schema,
                        "temperature": 0.1,
                    },
                )
                raw = response.text or "{}"
                data = json.loads(raw)
                validated = schema.model_validate(data)
                usage = 0
                if getattr(response, "usage_metadata", None):
                    usage = int(getattr(response.usage_metadata, "total_token_count", 0) or 0)
                return validated, GeminiResponse(
                    parsed=validated.model_dump(),
                    raw_text=raw,
                    model=settings.gemini_model,
                    token_usage=usage,
                    used_llm=True,
                )
            except Exception as exc:
                last_err = str(exc)
                logger.warning("Gemini call attempt %d failed: %s", attempt + 1, exc)
                # Fast-fail on 503/429 high-demand so webhooks (e.g. Twilio 15s timeout) stay snappy
                if any(tok in last_err for tok in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")):
                    break
                if attempt < retries:
                    time.sleep(0.2 * (attempt + 1))

        return None, GeminiResponse(
            model="deterministic-fallback",
            used_llm=False,
            error=last_err[:300],
        )

    def generate_chat_reply(
        self,
        *,
        system_instruction: str,
        user_content: str,
    ) -> tuple[str | None, str, int]:
        """Conversational text reply via Gemini 2.5 Flash with optional OpenAI fallback."""
        client = self._get_client()
        if client is not None:
            try:
                response = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=user_content,
                    config={"system_instruction": system_instruction, "temperature": 0.2},
                )
                text = (response.text or "").strip()
                if text:
                    usage = 0
                    if getattr(response, "usage_metadata", None):
                        usage = int(getattr(response.usage_metadata, "total_token_count", 0) or 0)
                    return text, settings.gemini_model, usage
            except Exception as exc:
                logger.warning("Gemini chat call failed: %s", exc)

        if settings.openai_api_key.strip():
            try:
                import httpx

                res = httpx.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key.strip()}"},
                    json={
                        "model": settings.openai_model,
                        "messages": [
                            {"role": "system", "content": system_instruction},
                            {"role": "user", "content": user_content},
                        ],
                        "temperature": 0.2,
                    },
                    timeout=15.0,
                )
                if res.status_code == 200:
                    data = res.json()
                    content = (data["choices"][0]["message"]["content"] or "").strip()
                    usage = int(data.get("usage", {}).get("total_tokens", 0) or 0)
                    if content:
                        return content, settings.openai_model, usage
            except Exception as exc:
                logger.warning("OpenAI chat fallback failed: %s", exc)

        return None, "deterministic-fallback", 0

    def transcribe_audio(
        self,
        *,
        audio_bytes: bytes,
        mime_type: str,
        language_hint: str = "en",
    ) -> tuple[str | None, str, str | None]:
        """Transcribe citizen audio complaint via Gemini multimodal input."""
        client = self._get_client()
        if client is None:
            return None, "deterministic-fallback", "GEMINI_API_KEY not configured."
        try:
            from google.genai import types  # type: ignore

            lang_name = {"mr": "Marathi", "hi": "Hindi"}.get(language_hint, "English/Marathi/Hindi")
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                    (
                        f"Transcribe this citizen grievance audio accurately in its spoken language "
                        f"(expected {lang_name}). Return ONLY the plain transcription text without commentary."
                    ),
                ],
                config={"temperature": 0.0},
            )
            text = (response.text or "").strip()
            if text:
                return text, settings.gemini_model, None
            return None, settings.gemini_model, "Empty transcription returned."
        except Exception as exc:
            logger.warning("Gemini audio transcription failed: %s", exc)
            return None, "deterministic-fallback", str(exc)[:200]


gemini_client = GeminiClient()
