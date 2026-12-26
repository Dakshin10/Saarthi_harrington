"""One bounded retry policy for every Gemini call, text and vision.

Order inside ONE overall time limit:
1. the main model, with a growing, jittered wait after each transient failure (5xx, network);
2. the other Gemini model, when the main one keeps failing or used up its share of the time.

With `ai_hedging_enabled` the other model starts beside a main one that is silent for
`gemini_backup_after_seconds`; the first answer wins and the other call is cancelled. That is
faster on a bad day, but the losing call may be charged, so it is off by default.

After the other model had to answer for a silent main one, or twice within a minute for a failing
one, the main model rests for `gemini_main_rest_seconds`: the other model goes first, so the next
calls do not wait for it again. The request's own budget (app/llm/budget.py) can only shorten the
limit.

A 4xx, a bad key, an empty account (402) or a quota error (429) fails at once. After a 401, 402 or
403 nothing is sent for `_ACCOUNT_REST_SECONDS`; after a 429 the model is left alone for as long as
the provider asked. No other provider is ever called. Every request sent is one row of
app/llm/cost_ledger.py. Logs carry the model, the attempt number and a reason code only.
"""

from __future__ import annotations

import asyncio
import random
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.core import debug_trace
from app.core.config import Settings
from app.core.logging import get_logger
from app.llm import budget, cost_ledger
from app.llm.groq import _bump_turn_usage

log = get_logger(__name__)

TRANSIENT_REASONS = frozenset({"provider_http_error", "network_error"})
_TRY_THE_OTHER = TRANSIENT_REASONS | {"timeout"}
_ACCOUNT_REASONS = frozenset({"auth_failed", "payment_required"})
# Too little time left for a useful answer: stop instead of starting another call.
_MIN_ATTEMPT_SECONDS = 1.0
_ACCOUNT_REST_SECONDS = 60.0
_LONGEST_QUOTA_REST = 60.0
_FAILOVER_WINDOW = 60.0

_clock = time.monotonic  # replaced in tests
_resting_until: dict[str, float] = {}
_last_failover: dict[tuple[str, str], float] = {}
_closed_until: dict[str, tuple[float, str]] = {}  # account or model: until when, and why


def rest_model(model: str, seconds: float) -> None:
    """Put [model] second for a while. Kept per process: a restart tries it again."""
    _resting_until[model] = _clock() + seconds


def reset_rests() -> None:
    _resting_until.clear()
    _last_failover.clear()
    _closed_until.clear()


class GeminiCallError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class RequestSize:
    """What is known about a request before it is sent, to set its cost aside."""

    chars: int = 0
    images: int = 0
    max_output_tokens: int = 2048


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


def _account(settings: Settings) -> str:
    return "account:" + cost_ledger.anonymous(settings.gemini_api_key or settings.gemini_project)


def _refuse_when_closed(settings: Settings, model: str) -> None:
    for key in (_account(settings), f"model:{model}"):
        until, reason = _closed_until.get(key, (0.0, ""))
        if _clock() < until:
            raise GeminiCallError(reason)


def retry_after_seconds(exc: BaseException) -> float | None:
    """How long a 429 asks to wait: the Retry-After header, or retryDelay in the error body."""
    headers = getattr(getattr(exc, "response", None), "headers", None)
    try:
        said = headers.get("retry-after") if headers is not None else None
        if said:
            return max(0.0, float(said))
    except (TypeError, ValueError, AttributeError):
        pass
    found = re.search(r"retryDelay\W+(\d+(?:\.\d+)?)s", str(getattr(exc, "details", "") or ""))
    return float(found.group(1)) if found else None


def _remember_refusal(settings: Settings, model: str, reason: str, exc: BaseException) -> None:
    if reason in _ACCOUNT_REASONS:
        _closed_until[_account(settings)] = (_clock() + _ACCOUNT_REST_SECONDS, reason)
    elif reason == "rate_limited" and (wait := retry_after_seconds(exc)):
        _closed_until[f"model:{model}"] = (_clock() + min(wait, _LONGEST_QUOTA_REST), reason)


async def _send(
    build: Callable[[str], Awaitable[Any]], settings: Settings, model: str, seconds: float,
    size: RequestSize,
) -> Any:
    """One request, with its row in the cost ledger. Raises what the SDK raises."""
    from app.vision.gemini.client import map_sdk_error

    asked = cost_ledger.current_decision()
    if asked is not None and asked.attempts >= settings.ai_max_provider_attempts_per_decision:
        raise GeminiCallError("attempt_limit")
    try:
        row = cost_ledger.reserve(model, chars=size.chars, images=size.images,
                                  max_output_tokens=size.max_output_tokens,
                                  backup=model != settings.gemini_model)
    except cost_ledger.CostLimitError as exc:
        raise GeminiCallError("cost_limit") from exc
    _bump_turn_usage(f"gemini.{model}.attempts", 1)
    try:
        resp = await asyncio.wait_for(build(model), timeout=seconds)
    except asyncio.CancelledError:
        cost_ledger.settle(row, "cancelled")
        raise
    except Exception as exc:
        cost_ledger.settle(row, map_sdk_error(exc), http_status=getattr(exc, "code", None))
        raise
    cost_ledger.settle(row, "ok", resp=resp)
    return resp


async def _ask_model(
    build: Callable[[str], Awaitable[Any]], settings: Settings, model: str, end: float,
    size: RequestSize,
) -> Any:
    """One model with its retries, until [end]. Raises `GeminiCallError(reason)`."""
    from app.vision.gemini.client import map_sdk_error

    backup = model != settings.gemini_model
    reason = "timeout"
    for attempt in range(1 + max(0, settings.gemini_transient_retries)):
        wait = backoff_seconds(attempt - 1, settings) if attempt else 0.0
        if end - time.monotonic() - wait < _MIN_ATTEMPT_SECONDS:
            break
        if wait:
            await asyncio.sleep(wait)
        _refuse_when_closed(settings, model)
        called = time.monotonic()
        code: object = None
        try:
            resp = await _send(build, settings, model, end - called, size)
            _trace_attempt(model, backup, attempt, called, "ok", None)
            return resp
        except GeminiCallError:
            raise  # nothing was sent
        except Exception as exc:  # mapped to a reason code; message never logged
            reason = map_sdk_error(exc)
            code = getattr(exc, "code", None)
            _remember_refusal(settings, model, reason, exc)
        _trace_attempt(model, backup, attempt, called, reason, code)
        log.info("gemini_call_failed", model=model, reason=reason, attempt=attempt + 1)
        if reason not in TRANSIENT_REASONS:
            break
    raise GeminiCallError(reason)


async def _first_answer(first: asyncio.Task[Any], second: asyncio.Task[Any]) -> asyncio.Task[Any]:
    """The task that answered first. When both failed, the one that failed last."""
    done, waiting = await asyncio.wait({first, second}, return_when=asyncio.FIRST_COMPLETED)
    for task in (first, second):
        if task in done and task.exception() is None:
            return task
    if waiting:
        await asyncio.wait(waiting)
        return waiting.pop()
    return second


def _note_failover(settings: Settings, first: str, why: str) -> None:
    """The other model answered for [first], because of [why]."""
    if first != settings.gemini_model:
        return
    pair = (settings.gemini_model, settings.gemini_fallback_model.strip())
    previous = _last_failover.pop(pair, None)
    now = _clock()
    if why == "timeout" or (previous is not None and now - previous <= _FAILOVER_WINDOW):
        rest_model(first, settings.gemini_main_rest_seconds)
    else:
        _last_failover[pair] = now


async def _one_after_the_other(
    build: Callable[[str], Awaitable[Any]], settings: Settings, models: list[str], limit: float,
    size: RequestSize,
) -> tuple[Any, str]:
    start = time.monotonic()
    first, second = models
    try:
        resp = await _ask_model(build, settings, first,
                                start + limit * settings.gemini_main_model_share, size)
    except GeminiCallError as failed:
        if failed.reason not in _TRY_THE_OTHER:
            raise
        resp = await _ask_model(build, settings, second, start + limit, size)
        _note_failover(settings, first, failed.reason)
        return resp, second
    _last_failover.pop((first, second), None)
    return resp, first


async def _side_by_side(
    build: Callable[[str], Awaitable[Any]], settings: Settings, models: list[str], limit: float,
    size: RequestSize,
) -> tuple[Any, str]:
    end = time.monotonic() + limit
    first = asyncio.ensure_future(_ask_model(build, settings, models[0], end, size))
    tasks = [first]
    why = "timeout"
    try:
        patience = min(settings.gemini_backup_after_seconds,
                       limit * settings.gemini_main_model_share)
        await asyncio.wait({first}, timeout=patience)
        if first.done():
            failed = first.exception()
            if failed is None:
                return first.result(), models[0]
            if not isinstance(failed, GeminiCallError) or failed.reason not in _TRY_THE_OTHER:
                raise failed
            why = failed.reason
        else:
            log.info("gemini_backup_started", model=models[0])
        second = asyncio.ensure_future(_ask_model(build, settings, models[1], end, size))
        tasks.append(second)
        winner = await _first_answer(first, second)
        if winner is second and winner.exception() is None:
            _note_failover(settings, models[0], why)
        return winner.result(), models[tasks.index(winner)]
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def call_gemini(
    build: Callable[[str], Awaitable[Any]],
    settings: Settings,
    *,
    limit_seconds: float,
    size: RequestSize = RequestSize(),  # noqa: B008 - frozen
    stage: str = "other",
) -> tuple[Any, str]:
    """(response, model that answered), or `GeminiCallError(reason)` within [limit_seconds]."""
    left_in_request = budget.remaining()
    if left_in_request is not None:
        limit_seconds = min(limit_seconds, left_in_request)
        if limit_seconds < _MIN_ATTEMPT_SECONDS:
            raise GeminiCallError("budget")
    models = _models(settings)
    with cost_ledger.decision(stage):
        if len(models) == 1:
            end = time.monotonic() + limit_seconds
            return await _ask_model(build, settings, models[0], end, size), models[0]
        way = _side_by_side if settings.ai_hedging_enabled else _one_after_the_other
        return await way(build, settings, models, limit_seconds, size)
