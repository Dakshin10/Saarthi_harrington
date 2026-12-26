"""Bounded retries and the model switch, shared by Gemini text and vision calls."""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors

from app.core.config import Settings
from app.llm.gemini import GeminiLLMClient
from app.llm.gemini_retry import GeminiCallError, backoff_seconds, call_gemini

MAIN, OTHER = "gemini-helium", "gemini-4-hydrogen"


def _settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {
        "gemini_api_key": "test",
        "gemini_model": MAIN,
        "gemini_fallback_model": OTHER,
        "gemini_transient_retries": 2,
        "gemini_retry_base_seconds": 0.01,
    }
    return Settings(**{**base, **kw})


def _error(code: int) -> errors.APIError:
    return errors.APIError(code, {"error": {"code": code, "status": "X", "message": "m"}})


class Script:
    """Per model: a list of outcomes (int = HTTP error, float = seconds to answer)."""

    def __init__(self, **by_model: list[float | int]) -> None:
        self.plan = {MAIN: by_model.get("main", []), OTHER: by_model.get("other", [])}
        self.seen: list[str] = []

    async def __call__(self, model: str) -> str:
        self.seen.append(model)
        step = self.plan[model].pop(0)
        if isinstance(step, int):
            raise _error(step)
        await asyncio.sleep(step)
        return "answer"


async def test_503_is_retried_on_the_same_model_first() -> None:
    call = Script(main=[503, 0.0])
    assert await call_gemini(call, _settings(), limit_seconds=5) == ("answer", MAIN)
    assert call.seen == [MAIN, MAIN]


async def test_repeated_503_switches_to_the_other_gemini_model() -> None:
    call = Script(main=[503, 503, 503], other=[0.0])
    assert await call_gemini(call, _settings(), limit_seconds=5) == ("answer", OTHER)
    assert call.seen == [MAIN, MAIN, MAIN, OTHER]


async def test_healthy_backup_goes_first_until_cooldown_expires(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 100.0
    monkeypatch.setattr("app.llm.gemini_retry._clock", lambda: now)
    settings = _settings(gemini_main_rest_seconds=10)
    call = Script(main=[503] * 6 + [0.0], other=[0.0] * 3)
    for expected in (OTHER, OTHER, OTHER, MAIN):
        assert await call_gemini(call, settings, limit_seconds=5) == ("answer", expected)
        now += 6
    assert call.seen == [MAIN, MAIN, MAIN, OTHER] * 2 + [OTHER, MAIN]


async def test_slow_main_model_leaves_time_for_the_other() -> None:
    call = Script(main=[60.0], other=[0.0])
    started = time.monotonic()
    assert await call_gemini(call, _settings(), limit_seconds=3) == ("answer", OTHER)
    assert time.monotonic() - started < 2.5


async def test_the_backup_starts_while_the_main_model_is_still_thinking() -> None:
    call = Script(main=[10.0], other=[0.1])
    started = time.monotonic()
    settings = _settings(ai_hedging_enabled=True, gemini_backup_after_seconds=0.3)
    assert await call_gemini(call, settings, limit_seconds=12) == ("answer", OTHER)
    assert time.monotonic() - started < 1.0
    assert call.seen == [MAIN, OTHER]


async def test_the_main_answer_still_wins_when_it_comes_first() -> None:
    call = Script(main=[0.5], other=[5.0])
    settings = _settings(ai_hedging_enabled=True, gemini_backup_after_seconds=0.2)
    assert await call_gemini(call, settings, limit_seconds=12) == ("answer", MAIN)


async def test_a_failing_backup_does_not_lose_the_main_answer() -> None:
    call = Script(main=[0.6], other=[429])
    settings = _settings(ai_hedging_enabled=True, gemini_backup_after_seconds=0.2)
    assert await call_gemini(call, settings, limit_seconds=12) == ("answer", MAIN)


async def test_the_slower_call_is_cancelled() -> None:
    cancelled: list[str] = []

    async def call(model: str) -> str:
        try:
            await asyncio.sleep(5.0 if model == MAIN else 0.0)
        except asyncio.CancelledError:
            cancelled.append(model)
            raise
        return "answer"

    settings = _settings(ai_hedging_enabled=True, gemini_backup_after_seconds=0.1)
    assert await call_gemini(call, settings, limit_seconds=12) == ("answer", OTHER)
    assert cancelled == [MAIN]


def test_the_backup_starts_after_three_seconds_by_default() -> None:
    assert Settings.model_fields["gemini_backup_after_seconds"].default == 3.0


async def test_total_time_never_passes_the_limit() -> None:
    call = Script(main=[60.0], other=[60.0])
    started = time.monotonic()
    with pytest.raises(GeminiCallError, match="timeout"):
        await call_gemini(call, _settings(), limit_seconds=3)
    assert time.monotonic() - started < 3.5


@pytest.mark.parametrize(
    ("code", "reason"), [(400, "provider_bad_request"), (401, "auth_failed"), (429, "rate_limited")]
)
async def test_permanent_errors_fail_at_once(code: int, reason: str) -> None:
    call = Script(main=[code])
    with pytest.raises(GeminiCallError, match=reason):
        await call_gemini(call, _settings(), limit_seconds=5)
    assert call.seen == [MAIN]


async def test_no_switch_when_no_other_model_is_set() -> None:
    call = Script(main=[503, 503, 503])
    with pytest.raises(GeminiCallError, match="provider_http_error"):
        await call_gemini(call, _settings(gemini_fallback_model=""), limit_seconds=5)
    assert call.seen == [MAIN] * 3


def test_waits_grow_and_are_capped() -> None:
    s = _settings(gemini_retry_base_seconds=0.4, gemini_retry_max_wait_seconds=2.0)
    first = [backoff_seconds(0, s) for _ in range(200)]
    second = [backoff_seconds(1, s) for _ in range(200)]
    assert min(first) >= 0.2 and max(first) <= 0.6 and len(set(first)) > 1
    assert min(second) >= 0.4 and max(second) <= 1.2
    assert backoff_seconds(9, s) == 2.0


async def test_text_calls_use_the_retry_policy() -> None:
    call = Script(main=[503, 503, 503], other=[0.0])

    async def generate_content(*, model: str, contents: Any, config: Any) -> Any:
        await call(model)
        return SimpleNamespace(text="hello", usage_metadata=None)

    client = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    )
    assert await GeminiLLMClient(_settings(), client).text("hi") == "hello"
    assert call.seen[-1] == OTHER


def test_gemini_is_the_default_provider() -> None:
    assert Settings.model_fields["llm_provider"].default == "gemini"
