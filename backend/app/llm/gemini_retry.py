"""One bounded retry policy for every Gemini call, text and vision.

Order inside ONE overall time limit:
1. the main model, with a growing, jittered wait after each transient failure (5xx, network);
2. the other Gemini model, when the main one keeps failing or used up its share of the time.

After one timeout the main model rests for `gemini_main_rest_seconds`: the other model goes first,
so the next calls do not wait for a slow model again. The request's own budget (app/llm/budget.py)
can only shorten the limit.

A 4xx, a bad key or a quota error (429) fails at once. No other provider is ever called.
Logs carry the model, the attempt number and a reason code only.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.core import debug_trace
from app.core.config import Settings
from app.core.logging import get_logger
from app.llm import budget

log = get_logger(__name__)

TRANSIENT_REASONS = frozenset({"provider_http_error", "network_error"})
# Too little time left for a useful answer: stop instead of starting another call.
_MIN_ATTEMPT_SECONDS = 1.0

_clock = time.monotonic  # replaced in tests
_resting_until: dict[str, float] = {}


def rest_model(model: str, seconds: float) -> None:
    """Put [model] second for a while. Kept per process: a restart tries it again."""
    _resting_until[model] = _clock() + seconds


def reset_rests() -> None:
    _resting_until.clear()


class GeminiCallError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def backoff_seconds(retry: int, settings: Settings) -> float:
    """Wait before retry number [retry] (0-based): doubles each time, +/- 50 % jitter."""
    base = settings.gemini_retry_base_seconds * float(2**retry)
    wait = base * random.uniform(0.5, 1.5)  # noqa: S311 - load spreading, not security
    return min(wait, settings.gemini_retry_max_wait_seconds)


def _models(settings: Settings) -> list[str]:
    main, other = settings.gemini_model, settings.gemini_fallback_model.strip()
    if not other or other == main:
        return [main]
    return [other, main] if _clock() < _resting_until.get(main, 0.0) else [main, other]


def _trace_attempt(
    model: str, backup: bool, attempt: int, called: float, reason: str, code: object
) -> None:
    debug_trace.record(
        "gemini_attempt",
        model=model,
        backup_model=backup,
        attempt=attempt + 1,
        result=reason,
        http_code=code,
        ms=round((time.monotonic() - called) * 1000, 1),
    )


async def call_gemini(
    build: Callable[[str], Awaitable[Any]],
    settings: Settings,
    *,
    limit_seconds: float,
) -> tuple[Any, str]:
    """(response, model that answered), or `GeminiCallError(reason)` within [limit_seconds]."""
    from app.vision.gemini.client import map_sdk_error

    left_in_request = budget.remaining()
    if left_in_request is not None:
        limit_seconds = min(limit_seconds, left_in_request)
        if limit_seconds < _MIN_ATTEMPT_SECONDS:
            raise GeminiCallError("budget")
    start = time.monotonic()
    end = start + limit_seconds
    models = _models(settings)
    reason = "timeout"
    for index, model in enumerate(models):
        is_last = index == len(models) - 1
        backup = model != settings.gemini_model
        model_end = end if is_last else start + limit_seconds * settings.gemini_main_model_share
        for attempt in range(1 + max(0, settings.gemini_transient_retries)):
            wait = backoff_seconds(attempt - 1, settings) if attempt else 0.0
            if model_end - time.monotonic() - wait < _MIN_ATTEMPT_SECONDS:
                break
            if wait:
                await asyncio.sleep(wait)
            called = time.monotonic()
            code: object = None
            try:
                left = model_end - called
                resp = await asyncio.wait_for(build(model), timeout=left)
                _trace_attempt(model, backup, attempt, called, "ok", None)
                return resp, model
            except Exception as exc:  # mapped to a reason code; message never logged
                reason = map_sdk_error(exc)
                code = getattr(exc, "code", None)
            _trace_attempt(model, backup, attempt, called, reason, code)
            log.info("gemini_call_failed", model=model, reason=reason, attempt=attempt + 1)
            if reason == "timeout":
                if not backup and not is_last:
                    rest_model(model, settings.gemini_main_rest_seconds)
                break  # this model is slow now: use the time left on the other one
            if reason not in TRANSIENT_REASONS:
                raise GeminiCallError(reason)
    raise GeminiCallError(reason)
