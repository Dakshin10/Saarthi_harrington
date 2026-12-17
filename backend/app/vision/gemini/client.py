"""Grounding providers: Gemini 4 Hydrogen via the official Google Gen AI SDK, plus a keyless mock.

A provider returns raw model text plus usage, or raises `GroundingProviderError(reason)`.
The API key is read from settings on the server only and is never logged or returned.
Transient failures (5xx, network) get at most `gemini_transient_retries` extra attempts inside
one overall deadline; timeouts, 4xx and bad model output are never retried.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.vision.gemini.schemas import ModelGrounding

log = get_logger(__name__)

TRANSIENT_REASONS = frozenset({"provider_http_error", "network_error"})

# The SDK sends its HTTP timeout to Google as the request deadline, and the Gemini API rejects
# any deadline under 10 s with 400 INVALID_ARGUMENT ("Minimum allowed deadline is 10s", seen
# live on 2026-12-13). Our own overall deadline (`gemini_timeout_seconds`, enforced in `_call`)
# can be shorter: we stop waiting locally, and the server just sees a valid deadline.
MIN_SERVER_DEADLINE_MS = 10_000


def sdk_timeout_ms(settings: Settings) -> int:
    return max(MIN_SERVER_DEADLINE_MS, int(settings.gemini_timeout_seconds * 1000))


class GroundingProviderError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


JPEG_MIME = "image/jpeg"
_JPEG_SOI = b"\xff\xd8\xff"


def require_jpeg(image_jpeg: bytes) -> None:
    """Raise `image_missing` unless [image_jpeg] holds JPEG bytes (start-of-image marker)."""
    if not image_jpeg or not image_jpeg.startswith(_JPEG_SOI):
        raise GroundingProviderError("image_missing")


@dataclass(frozen=True)
class GroundingReply:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class ResearchReply:
    text: str
    model: str
    sources: list[tuple[str, str]] = field(default_factory=list)  # (title, uri)
    queries: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class GroundingProvider(Protocol):
    name: str

    async def ground(self, prompt: str, image_jpeg: bytes) -> GroundingReply: ...

    async def research(self, prompt: str) -> ResearchReply: ...


def map_sdk_error(exc: BaseException) -> str:
    """Reason code for an SDK / transport exception. Never includes the message (may echo input)."""
    try:
        from google.genai import errors as genai_errors
    except ImportError:  # pragma: no cover - SDK present in all supported installs
        genai_errors = None  # type: ignore[assignment]
    if genai_errors is not None and isinstance(exc, genai_errors.APIError):
        code = int(getattr(exc, "code", 0) or 0)
        if code in (401, 403):
            return "auth_failed"
        if code == 429:
            return "rate_limited"
        if code == 404:
            return "model_unavailable"
        if 400 <= code < 500:
            return "provider_bad_request"
        return "provider_http_error"
    if isinstance(exc, TimeoutError | httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.HTTPError | ConnectionError):
        return "network_error"
    return "provider_unavailable"


def _usage(resp: Any) -> tuple[int, int]:
    meta = getattr(resp, "usage_metadata", None)
    if meta is None:
        return 0, 0
    prompt = int(getattr(meta, "prompt_token_count", 0) or 0)
    out = int(getattr(meta, "candidates_token_count", 0) or 0)
    thoughts = int(getattr(meta, "thoughts_token_count", 0) or 0)
    return prompt, out + thoughts


def _grounding_sources(resp: Any) -> tuple[list[tuple[str, str]], list[str]]:
    candidates = getattr(resp, "candidates", None) or []
    meta = getattr(candidates[0], "grounding_metadata", None) if candidates else None
    if meta is None:
        return [], []
    sources: list[tuple[str, str]] = []
    for chunk in getattr(meta, "grounding_chunks", None) or []:
        web = getattr(chunk, "web", None)
        uri = getattr(web, "uri", None) if web is not None else None
        if uri:
            sources.append((str(getattr(web, "title", "") or ""), str(uri)))
    queries = [str(q) for q in (getattr(meta, "web_search_queries", None) or [])]
    return sources, queries


class GeminiHydrogenProvider:
    """`gemini-4-hydrogen` via `google-genai` (GenerateContent). One client per provider."""

    name = "gemini"

    def __init__(self, settings: Settings | None = None, client: Any | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = client

    def _sdk_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise GroundingProviderError("sdk_missing") from exc
        s = self._settings
        http = types.HttpOptions(
            timeout=sdk_timeout_ms(s),
            retry_options=types.HttpRetryOptions(attempts=1),  # retries are ours, bounded
        )
        kwargs: dict[str, Any] = {"http_options": http}
        if s.gemini_use_enterprise:
            kwargs["enterprise"] = True
            if s.gemini_project:
                kwargs["project"] = s.gemini_project
                kwargs["location"] = s.gemini_location
            if s.gemini_api_key:
                kwargs["api_key"] = s.gemini_api_key
        else:
            if not s.gemini_api_key:
                raise GroundingProviderError("provider_not_configured")
            kwargs["api_key"] = s.gemini_api_key
        try:
            self._client = genai.Client(**kwargs)
        except ValueError as exc:
            raise GroundingProviderError("provider_not_configured") from exc
        return self._client

    def _thinking(self, types: Any) -> Any:
        level = self._settings.gemini_thinking_level.upper()
        if level not in {"LOW", "MEDIUM", "HIGH", "XHIGH"}:
            level = "LOW"  # MINIMAL and thinking_budget are rejected by Hydrogen
        return types.ThinkingConfig(thinking_level=level)

    async def _call(self, build: Any) -> Any:
        s = self._settings
        deadline = time.monotonic() + s.gemini_timeout_seconds
        attempts = 1 + max(0, s.gemini_transient_retries)
        last = "provider_unavailable"
        for attempt in range(attempts):
            remaining = deadline - time.monotonic()
            if remaining <= 0.2:
                raise GroundingProviderError("timeout" if attempt else last)
            try:
                return await asyncio.wait_for(build(), timeout=remaining)
            except GroundingProviderError:
                raise
            except Exception as exc:  # mapped to a reason code; message never logged
                last = map_sdk_error(exc)
                log.info("gemini_call_failed", reason=last, attempt=attempt + 1)
                if last not in TRANSIENT_REASONS:
                    raise GroundingProviderError(last) from exc
        raise GroundingProviderError(last)

    async def ground(self, prompt: str, image_jpeg: bytes) -> GroundingReply:
        # Visual grounding without the screenshot is not grounding: never fall back to text-only.
        require_jpeg(image_jpeg)
        from google.genai import types

        client = self._sdk_client()
        s = self._settings
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ModelGrounding,
            thinking_config=self._thinking(types),
            media_resolution=types.MediaResolution(s.gemini_media_resolution),
            max_output_tokens=s.gemini_max_output_tokens,
        )
        contents = [types.Part.from_bytes(data=image_jpeg, mime_type=JPEG_MIME), prompt]
        resp = await self._call(
            lambda: client.aio.models.generate_content(
                model=s.gemini_model, contents=contents, config=config
            )
        )
        text = getattr(resp, "text", None) or ""
        tin, tout = _usage(resp)
        return GroundingReply(text, s.gemini_model, tin, tout)

    async def research(self, prompt: str) -> ResearchReply:
        """Search grounding in its own text-only request; never mixed with the image or schema."""
        from google.genai import types

        client = self._sdk_client()
        s = self._settings
        config = types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            thinking_config=self._thinking(types),
            max_output_tokens=min(1024, s.gemini_max_output_tokens),
        )
        resp = await self._call(
            lambda: client.aio.models.generate_content(
                model=s.gemini_model, contents=prompt, config=config
            )
        )
        sources, queries = _grounding_sources(resp)
        tin, tout = _usage(resp)
        text = getattr(resp, "text", None) or ""
        return ResearchReply(text, s.gemini_model, sources, queries, tin, tout)


class MockGroundMode(StrEnum):
    NOT_FOUND = "not_found"  # keyless default: never invents a box
    REPLY = "reply"  # returns the given payload verbatim
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    AUTH = "auth"
    NETWORK = "network"
    SERVER = "server"


class MockGroundingProvider:
    """Deterministic, keyless; never touches the network. Counts calls for tests."""

    name = "mock"

    def __init__(
        self,
        mode: MockGroundMode = MockGroundMode.NOT_FOUND,
        payload: dict[str, Any] | str | None = None,
        research_text: str = "",
        research_sources: list[tuple[str, str]] | None = None,
    ) -> None:
        self.mode = mode
        self.payload = payload
        self.research_text = research_text
        self.research_sources = research_sources or []
        self.calls = 0
        self.research_calls = 0
        self.last_prompt = ""
        # SHA-256 and size of the last image received (tests prove the image reached the provider).
        self.last_image_sha256: str | None = None
        self.last_image_bytes = 0

    def _raise_for_mode(self) -> None:
        errors = {
            MockGroundMode.TIMEOUT: "timeout",
            MockGroundMode.RATE_LIMIT: "rate_limited",
            MockGroundMode.AUTH: "auth_failed",
            MockGroundMode.NETWORK: "network_error",
            MockGroundMode.SERVER: "provider_http_error",
        }
        if self.mode in errors:
            raise GroundingProviderError(errors[self.mode])

    async def ground(self, prompt: str, image_jpeg: bytes) -> GroundingReply:
        require_jpeg(image_jpeg)  # same contract as the real provider
        self.calls += 1
        self.last_prompt = prompt
        self.last_image_sha256 = hashlib.sha256(image_jpeg).hexdigest()
        self.last_image_bytes = len(image_jpeg)
        self._raise_for_mode()
        if self.mode == MockGroundMode.REPLY and self.payload is not None:
            text = self.payload if isinstance(self.payload, str) else json.dumps(self.payload)
        else:
            text = json.dumps({"status": "target_not_found", "screen_summary": "mock"})
        return GroundingReply(
            text=text, model="mock-grounding", input_tokens=1200, output_tokens=80
        )

    async def research(self, prompt: str) -> ResearchReply:
        self.research_calls += 1
        self.last_prompt = prompt
        self._raise_for_mode()
        return ResearchReply(self.research_text, "mock-grounding", list(self.research_sources))


_override: GroundingProvider | None = None


def set_grounding_provider(provider: GroundingProvider | None) -> None:
    """Test hook: force a provider (None restores the default choice)."""
    global _override
    _override = provider


def provider_configured(settings: Settings) -> bool:
    if settings.gemini_use_enterprise:
        return bool(settings.gemini_api_key or settings.gemini_project)
    return bool(settings.gemini_api_key.strip())


def get_grounding_provider() -> GroundingProvider | None:
    """None without Gemini credentials: callers report it and local perception carries on."""
    if _override is not None:
        return _override
    settings = get_settings()
    if settings.saarthi_mock:
        return MockGroundingProvider()
    if not provider_configured(settings):
        return None
    return GeminiHydrogenProvider(settings)
