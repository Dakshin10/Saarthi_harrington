"""Gemini text client with optional lower-cost first-pass Action navigation.

Selected with `LLM_PROVIDER=gemini`. Uses the official google-genai SDK and the same API key and
model as visual grounding (app/vision/gemini). There is no provider substitution: a failed call
returns None (structured) or "" (text), exactly like the Groq client, and the callers' existing
deterministic fallbacks decide what to do. Nothing here ever calls Groq.

`vision()` (Groq-style mark selection) is not offered: screen analysis goes through
`/vision/ground`, which sends the real redacted screenshot to Gemini.

Logs carry provider, model, tier, latency, token counts and a reason code only: never the
prompt, the answer or the key.
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from app.core import debug_trace
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.llm import cost_ledger
from app.llm.cloud_guard import forbid_cloud_model
from app.llm.gemini_retry import GeminiCallError, RequestSize, call_gemini
from app.llm.groq import _bump_turn_usage, strip_json_fences
from app.llm.types import LlmHealthState, LlmTier, ReasoningEffort

log = get_logger(__name__)

PROVIDER = "gemini"
_DEFAULT_SYSTEM = (
    "You are Saarthi AI. Respond strictly according to the requested format and rules."
)
# The Gemini API rejects request deadlines under 10 s (see app/vision/gemini/client.py).
_MIN_SERVER_DEADLINE_MS = 10_000
# Only the action loop has no other answer to fall back on.
_ASK_AGAIN = {"action_navigation", "action_decision"}
_THINKING = {"LOW", "MEDIUM", "HIGH"}


def _thinking_level(settings: Settings, effort: ReasoningEffort | None) -> str:
    base = settings.gemini_text_thinking_level.upper()
    if base not in _THINKING:
        base = "LOW"
    # A caller asking for "high" effort may get MEDIUM; latency matters more for voice.
    if effort == "high" and base == "LOW":
        return "MEDIUM"
    return base


def _usage(resp: Any) -> tuple[int, int]:
    meta = getattr(resp, "usage_metadata", None)
    if meta is None:
        return 0, 0
    prompt = int(getattr(meta, "prompt_token_count", 0) or 0)
    out = int(getattr(meta, "candidates_token_count", 0) or 0)
    thoughts = int(getattr(meta, "thoughts_token_count", 0) or 0)
    return prompt, out + thoughts


class GeminiLLMClient:
    """`LLMClient` over google-genai GenerateContent. One SDK client per instance."""

    def __init__(self, settings: Settings | None = None, client: Any | None = None,
                 *, purpose: str = "") -> None:
        forbid_cloud_model("Gemini", purpose)
        self._settings_override = settings
        self._client = client
        self._health: LlmHealthState | None = None
        self.calls = 0
        self.failures = 0

    @property
    def _s(self) -> Settings:
        return self._settings_override or get_settings()

    def _configured(self) -> bool:
        s = self._s
        if s.gemini_use_enterprise:
            return bool(s.gemini_api_key or s.gemini_project)
        return bool(s.gemini_api_key.strip())

    def _sdk(self) -> Any:
        if self._client is not None:
            return self._client
        from google import genai
        from google.genai import types

        s = self._s
        timeout_ms = max(_MIN_SERVER_DEADLINE_MS, int(s.gemini_text_min_timeout_seconds * 1000))
        kwargs: dict[str, Any] = {
            "http_options": types.HttpOptions(
                timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1)
            )
        }
        if s.gemini_use_enterprise:
            kwargs["enterprise"] = True
            if s.gemini_project:
                kwargs["project"] = s.gemini_project
                kwargs["location"] = s.gemini_location
            if s.gemini_api_key:
                kwargs["api_key"] = s.gemini_api_key
        else:
            kwargs["api_key"] = s.gemini_api_key
        self._client = genai.Client(**kwargs)
        return self._client

    def _timeout(self, requested: float | None) -> float:
        return max(requested or 0.0, self._s.gemini_text_min_timeout_seconds)

    async def _generate(
        self,
        prompt: str,
        *,
        tier: LlmTier,
        timeout_seconds: float | None,
        reasoning_effort: ReasoningEffort | None,
        system_prefix: str | None,
        temperature: float | None = None,
        schema: dict[str, Any] | None = None,
        schema_in_prompt: bool = False,
        deadline: float | None = None,
        cheap: str = "",
        stage: str = "text",
    ) -> str | None:
        """Raw text of one call, or None (not configured, timeout, API error). Never raises.

        Retries, the model switch and the schema-in-words retry share one time limit.
        """
        if not self._configured():
            log.info("llm_call", provider=PROVIDER, tier=tier, ok=False, reason="missing_key")
            return None
        from google.genai import types

        s = self._s
        if cheap:
            # One inexpensive attempt, then one attempt on the normal model.
            # Keep the SDK client, API key and original absolute deadline.
            s = s.model_copy(update={
                "gemini_model": cheap,
                "gemini_fallback_model": s.gemini_model,
                "gemini_transient_retries": 0,
            })
        cfg: dict[str, Any] = {
            "system_instruction": (system_prefix or _DEFAULT_SYSTEM).strip(),
            "thinking_config": types.ThinkingConfig(
                thinking_level=types.ThinkingLevel(_thinking_level(s, reasoning_effort))
            ),
            "max_output_tokens": s.gemini_max_output_tokens,
        }
        if temperature is not None:
            cfg["temperature"] = temperature
        contents = prompt
        if schema is not None:
            cfg["response_mime_type"] = "application/json"
            if schema_in_prompt:
                schema_text = json.dumps(schema, separators=(",", ":"), ensure_ascii=False)
                contents = f"{prompt}\n\nReturn ONLY JSON matching this JSON Schema:\n{schema_text}"
            else:
                cfg["response_json_schema"] = schema
        started = time.perf_counter()
        if deadline is None:
            deadline = started + self._timeout(timeout_seconds)
        self.calls += 1
        reason = "ok"
        debug_trace.record(
            "gemini_text_input", system=cfg["system_instruction"], prompt=contents, tier=tier
        )
        try:
            client = self._sdk()
            resp, model = await call_gemini(
                lambda model: client.aio.models.generate_content(
                    model=model, contents=contents, config=types.GenerateContentConfig(**cfg)
                ),
                s,
                limit_seconds=deadline - started,
                size=RequestSize(
                    len(contents) + len(cfg["system_instruction"]), 0,
                    s.gemini_max_output_tokens),
                stage=stage,
            )
        except Exception as exc:  # mapped to a reason code; the message may echo input
            from app.vision.gemini.client import map_sdk_error

            reason = exc.reason if isinstance(exc, GeminiCallError) else map_sdk_error(exc)
            self.failures += 1
            log.info(
                "llm_call",
                provider=PROVIDER,
                model=s.gemini_model,
                tier=tier,
                ok=False,
                reason=reason,
                ms=round((time.perf_counter() - started) * 1000, 1),
            )
            if reason == "cost_limit":
                cost_ledger.bind(cost_limited=True)
            if cheap and reason in ("model_unavailable", "provider_bad_request"):
                return await self._generate(
                    prompt, tier=tier, timeout_seconds=timeout_seconds,
                    reasoning_effort=reasoning_effort, system_prefix=system_prefix,
                    temperature=temperature, schema=schema, deadline=deadline, stage=stage,
                )
            if reason == "provider_bad_request" and schema is not None and not schema_in_prompt:
                # Some JSON Schema features are not accepted as response_json_schema: ask in words.
                return await self._generate(
                    prompt,
                    tier=tier,
                    timeout_seconds=timeout_seconds,
                    reasoning_effort=reasoning_effort,
                    system_prefix=system_prefix,
                    temperature=temperature,
                    schema=schema,
                    schema_in_prompt=True,
                    deadline=deadline,
                    stage=stage,
                )
            return None
        debug_trace.record("gemini_text_reply", raw=getattr(resp, "text", None), model=model)
        tin, tout = _usage(resp)
        _bump_turn_usage("calls", 1)
        _bump_turn_usage("prompt_tokens", tin)
        _bump_turn_usage("completion_tokens", tout)
        _bump_turn_usage("total_tokens", tin + tout)
        _bump_turn_usage(f"gemini.{model}.input_tokens", tin)
        _bump_turn_usage(f"gemini.{model}.output_tokens", tout)
        log.info(
            "llm_call",
            provider=PROVIDER,
            model=model,
            tier=tier,
            ok=True,
            reason=reason,
            input_tokens=tin,
            output_tokens=tout,
            ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return getattr(resp, "text", None) or ""

    async def structured(
        self,
        prompt: str,
        response_schema: dict[str, Any],
        *,
        tier: LlmTier = "fast",
        timeout_seconds: float | None = None,
        reasoning_effort: ReasoningEffort | None = None,
        system_prefix: str | None = None,
        schema_name: str = "response",
    ) -> dict[str, Any] | None:
        deadline = time.perf_counter() + self._timeout(timeout_seconds)
        cheap = self._cheap_model(schema_name)
        with cost_ledger.decision(schema_name):
            # An answer that is no JSON is asked for once more, of the main model.
            for first in (True, False):
                text = await self._generate(
                    prompt,
                    tier=tier,
                    timeout_seconds=timeout_seconds,
                    reasoning_effort=reasoning_effort,
                    system_prefix=system_prefix,
                    schema=response_schema,
                    deadline=deadline,
                    cheap=cheap if first else "",
                    stage=schema_name,
                )
                if not text:
                    return None
                try:
                    data = json.loads(strip_json_fences(text))
                except (ValueError, TypeError):
                    log.info("llm_call_parse", provider=PROVIDER, ok=False,
                             reason="malformed_json")
                    if schema_name not in _ASK_AGAIN:
                        return None
                    continue
                return data if isinstance(data, dict) else None
        return None

    def _cheap_model(self, schema_name: str) -> str:
        """The lower-cost model that may answer first, or "" for the main one."""
        s = self._s
        name = {"action_navigation": s.gemini_navigation_model,
                "action_understanding": s.gemini_understanding_model}.get(schema_name, "").strip()
        pinned = bool(s.action_step_model) and schema_name == "action_navigation"
        return "" if name == s.gemini_model or pinned or s.gemini_use_enterprise else name

    async def text(
        self,
        prompt: str,
        *,
        tier: LlmTier = "fast",
        timeout_seconds: float | None = None,
        temperature: float = 0.2,
        reasoning_effort: ReasoningEffort | None = None,
        system_prefix: str | None = None,
    ) -> str:
        out = await self._generate(
            prompt,
            tier=tier,
            timeout_seconds=timeout_seconds,
            reasoning_effort=reasoning_effort,
            system_prefix=system_prefix,
            temperature=temperature,
        )
        return (out or "").strip()

    async def vision(
        self,
        prompt: str,
        image_bytes: bytes,
        mark_to_element_id: dict[int, str],
        *,
        timeout_seconds: float | None = None,
        system_prefix: str | None = None,
    ) -> dict[str, Any] | None:
        """Not offered: screen analysis is /vision/ground (real screenshot to Gemini)."""
        del prompt, image_bytes, mark_to_element_id, timeout_seconds, system_prefix
        log.info("llm_call", provider=PROVIDER, tier="vision", ok=False, reason="use_vision_ground")
        return None

    def _state(self, status: str) -> LlmHealthState:
        model = self._s.gemini_model
        return LlmHealthState(
            status=status,  # type: ignore[arg-type]
            active_models={"fast": model, "reasoning": model, "vision": None},
            vision_enabled=False,
            last_checked_at=time.time(),
        )

    def health_state(self) -> LlmHealthState:
        if not self._configured():
            return self._state("missing_key")
        return self._health or self._state("ok")

    async def validate_models(self) -> LlmHealthState:
        """One cheap metadata call: is the configured model reachable with this key?"""
        if not self._configured():
            self._health = self._state("missing_key")
            return self._health
        try:
            await asyncio.wait_for(self._sdk().aio.models.get(model=self._s.gemini_model), 8.0)
            self._health = self._state("ok")
        except Exception as exc:
            from app.vision.gemini.client import map_sdk_error

            reason = map_sdk_error(exc)
            status = {
                "auth_failed": "missing_key",
                "model_unavailable": "model_unavailable",
                "rate_limited": "rate_limited",
            }.get(reason, "down")
            self._health = self._state(status)
        return self._health
