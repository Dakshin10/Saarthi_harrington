"""One row for every request that really went to Gemini, and the spending limits built on it.

Rows hold ids, counts, categories, times and cost. Never a goal, a prompt, an answer, screen text, a
package name or a key. A row says how sure its cost is:
- measured: the provider reported the tokens;
- not_billed: an HTTP error, which Google does not charge;
- unknown: cancelled, timed out, or answered without token counts. It may have been charged, so its
  largest possible cost is kept apart in `possible_usd` and counts towards the limits.

The caller describes the work with [bind] (task, session, mode ...) and [decision] (one logical
question, however many attempts it needs). Both travel in context variables, so parallel requests
never mix.
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import pricing

log = get_logger(__name__)

Billing = Literal["measured", "not_billed", "unknown"]

# Request size to tokens, on the high side: measured prompts were at most 0.66 tokens a character.
_TOKENS_PER_CHAR = 0.7
_FIXED_TOKENS = 500  # the answer schema
_TOKENS_PER_IMAGE = 1_600
_HTTP_ERRORS = frozenset({"provider_http_error", "provider_bad_request", "auth_failed",
                          "payment_required", "rate_limited", "model_unavailable"})
_TOTALS_KEPT = 2_000

_scope: ContextVar[dict[str, Any] | None] = ContextVar("ai_cost_scope", default=None)


@dataclass
class Decision:
    """One logical question to a model."""

    stage: str
    reason: str = "default"
    id: str = field(default_factory=lambda: f"dec_{uuid.uuid4().hex[:12]}")
    attempts: int = 0
    model: str | None = None  # the one that answered


_decision: ContextVar[Decision | None] = ContextVar("ai_cost_decision", default=None)


def anonymous(value: str) -> str:
    """A stable short code for an id that must not be written down itself."""
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def bind(**fields: Any) -> None:
    """Describe the work of the current request. Later values replace earlier ones."""
    _scope.set({**(_scope.get() or {}), **fields})


def scope() -> dict[str, Any]:
    return dict(_scope.get() or {})


@contextmanager
def decision(stage: str, reason: str | None = None) -> Iterator[Decision]:
    """All attempts inside belong to one question. An inner one joins the outer one."""
    outer = _decision.get()
    if outer is not None:
        yield outer
        return
    made = Decision(stage, reason or str(scope().get("route_reason") or "default"))
    token = _decision.set(made)
    try:
        yield made
    finally:
        _decision.reset(token)


def current_decision() -> Decision | None:
    return _decision.get()


# --- Spending so far ---------------------------------------------------------------------------


class CostLimitError(Exception):
    """The next request could pass a limit, so it is not sent."""


class _Totals:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.day = ""
        self.loaded_from: str | None = None
        self.spent: dict[str, float] = {}
        self.reserved: dict[str, float] = {}

    def clear(self) -> None:
        with self.lock:
            self.day, self.loaded_from = "", None
            self.spent, self.reserved = {}, {}


_totals = _Totals()


def reset() -> None:
    """For tests: forget what was spent."""
    _totals.clear()
    _scope.set(None)


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def _path() -> Path | None:
    name = get_settings().ai_cost_ledger_path.strip()
    return Path(name) if name else None


def _roll_day() -> None:
    """Start of a day, or of the process: today's rows on disk count again. Lock held."""
    path = _path()
    today, source = _today(), str(path or "")
    if _totals.day == today and _totals.loaded_from == source:
        return
    new_process = _totals.loaded_from != source
    _totals.day, _totals.loaded_from = today, source
    _totals.spent["day"] = 0.0
    if path is None or not path.exists() or not new_process:
        return
    for row in read_rows(path):
        if row.get("kind") == "attempt" and str(row.get("at", "")).startswith(today):
            amount = float(row.get("cost_usd") or 0) + float(row.get("possible_usd") or 0)
            for key in ("day", _key("task", row.get("task_id")),
                        _key("session", row.get("session_ref"))):
                if key:
                    _totals.spent[key] = _totals.spent.get(key, 0.0) + amount


def _key(kind: str, value: Any) -> str:
    return f"{kind}:{value}" if value else ""


def _limits() -> list[tuple[str, float]]:
    s, about = get_settings(), scope()
    pairs = [
        ("day", s.ai_cost_daily_limit_usd),
        (_key("session", about.get("session_ref")), s.ai_cost_session_limit_usd),
        (_key("task", about.get("task_id")), s.ai_cost_task_limit_usd),
        ("benchmark" if about.get("benchmark") else "", s.ai_benchmark_limit_usd),
    ]
    return [(key, limit) for key, limit in pairs if key]


def spent(key: str = "day") -> float:
    with _totals.lock:
        _roll_day()
        return _totals.spent.get(key, 0.0)


@dataclass
class Attempt:
    """A request that is about to be sent, with the money set aside for it."""

    id: str
    model: str
    most_usd: float
    keys: list[str]
    number: int
    backup: bool
    started: float
    closed: bool = False


def reserve(model: str, *, chars: int, images: int = 0, max_output_tokens: int = 2048,
            backup: bool = False) -> Attempt:
    """Set the largest possible cost aside, or raise [CostLimitError]. Nothing was sent yet."""
    rates = pricing.current()
    most = rates.cost(
        model, output_tokens=max_output_tokens,
        input_tokens=int(chars * _TOKENS_PER_CHAR) + _FIXED_TOKENS + images * _TOKENS_PER_IMAGE)
    limits = _limits()
    with _totals.lock:
        _roll_day()
        for key, limit in limits:
            used = _totals.spent.get(key, 0.0) + _totals.reserved.get(key, 0.0)
            if limit > 0 and used + most > limit:
                log.warning("ai_cost_limit", limit=key.split(":")[0], used_usd=round(used, 5))
                raise CostLimitError(key.split(":")[0])
        for key, _ in limits:
            _totals.reserved[key] = _totals.reserved.get(key, 0.0) + most
    asked = current_decision()
    if asked is not None:
        asked.attempts += 1
    return Attempt(f"att_{uuid.uuid4().hex[:12]}", model, most, [k for k, _ in limits],
                   asked.attempts if asked else 1, backup, time.monotonic())


def usage_of(resp: Any) -> dict[str, int | None]:
    """Token counts as reported. None means "not reported", which is not zero."""
    meta = getattr(resp, "usage_metadata", None)

    def count(name: str) -> int | None:
        value = getattr(meta, name, None) if meta is not None else None
        return int(value) if isinstance(value, int | float) else None

    known = count("prompt_token_count")
    zero = 0 if known else None  # the API leaves out counts that are zero
    return {
        "input_tokens": known or None,
        "output_tokens": count("candidates_token_count") if known else None,
        "thinking_tokens": count("thoughts_token_count") or zero,
        "cached_tokens": count("cached_content_token_count") or zero,
        "total_tokens": count("total_token_count") if known else None,
    }


def settle(attempt: Attempt, result: str, *, resp: Any = None, http_status: Any = None) -> None:
    """Replace the money set aside by the real cost, and write the row. Never raises."""
    if attempt.closed:
        return
    attempt.closed = True
    rates = pricing.current()
    counts = usage_of(resp) if result == "ok" else dict.fromkeys(
        ("input_tokens", "output_tokens", "thinking_tokens", "cached_tokens", "total_tokens"))
    billing: Billing
    cost: float | None = None
    possible = 0.0
    if result == "ok" and counts["input_tokens"] is not None:
        billing = "measured"
        cost = rates.cost(attempt.model, input_tokens=counts["input_tokens"],
                          cached_tokens=counts["cached_tokens"] or 0,
                          output_tokens=counts["output_tokens"] or 0,
                          thinking_tokens=counts["thinking_tokens"] or 0)
    elif result in _HTTP_ERRORS:
        billing, cost = "not_billed", 0.0
    else:
        billing, possible = "unknown", attempt.most_usd
    with _totals.lock:
        _roll_day()
        for key in attempt.keys:
            left = _totals.reserved.get(key, 0.0) - attempt.most_usd
            if left > 1e-12:
                _totals.reserved[key] = left
            else:
                _totals.reserved.pop(key, None)
            _totals.spent[key] = _totals.spent.get(key, 0.0) + (cost or 0.0) + possible
        while len(_totals.spent) > _TOTALS_KEPT:
            _totals.spent.pop(next(k for k in _totals.spent if ":" in k))
    asked = current_decision()
    if asked is not None and result == "ok":
        asked.model = attempt.model
    _write({
        "kind": "attempt", "attempt_id": attempt.id, "attempt": attempt.number,
        "backup": attempt.backup, "model": attempt.model, "result": result,
        "http_status": http_status if isinstance(http_status, int) else None,
        "ms": round((time.monotonic() - attempt.started) * 1000, 1), **counts,
        "billing": billing, "cost_usd": cost, "possible_usd": round(possible, 8),
        "pricing": rates.version, "priced": rates.knows(attempt.model),
    })


def note_local(model: str, result: str, *, input_tokens: int, output_tokens: int,
               ms: float) -> None:
    """A question to a model on this computer: written down like the others, and free."""
    asked = current_decision()
    if asked is not None:
        asked.attempts += 1
        if result == "ok":
            asked.model = model
    _write({
        "kind": "attempt", "attempt_id": f"att_{uuid.uuid4().hex[:12]}",
        "attempt": asked.attempts if asked else 1, "backup": False, "model": model,
        "result": result, "http_status": None, "ms": ms, "input_tokens": input_tokens,
        "output_tokens": output_tokens, "thinking_tokens": 0, "cached_tokens": 0,
        "total_tokens": input_tokens + output_tokens, "billing": "local", "cost_usd": 0.0,
        "possible_usd": 0.0, "pricing": "local", "priced": True,
    })


def note_decision(validation: str, *, action: str | None = None,
                  asked: Decision | None = None) -> None:
    """How the answer of the last decision was judged ("valid", "invalid", "no_answer")."""
    _write({"kind": "decision", "validation": validation, "action": action}, asked)


def note_task(outcome: str, reason: str, *, model_calls: int, steps: int) -> None:
    """How the run ended. This is what Saarthi claims; whether it is true is judged elsewhere."""
    _write({"kind": "task", "outcome": outcome, "reason": reason, "model_calls": model_calls,
            "steps": steps})


_WHO = ("task_id", "session_ref", "mode", "language", "task_category", "app_category", "benchmark")
_file_lock = threading.Lock()


def _write(row: dict[str, Any], asked: Decision | None = None) -> None:
    settings = get_settings()
    if not settings.ai_cost_tracking_enabled:
        return
    asked = asked or current_decision()
    about = scope()
    full = {
        "at": datetime.now(UTC).isoformat(timespec="milliseconds"),
        **{k: about.get(k) for k in _WHO},
        "decision_id": asked.id if asked else None,
        "stage": asked.stage if asked else None,
        "route": asked.reason if asked else None,
        **row,
    }
    log.info("ai_cost", **{("row" if k == "kind" else k): v for k, v in full.items() if k != "at"})
    path = _path()
    if path is None:
        return
    try:
        with _file_lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(full, ensure_ascii=False) + "\n")
    except OSError as exc:  # accounting must never break the user's task
        log.warning("ai_cost_ledger_failed", error=type(exc).__name__)


def read_rows(path: Path) -> list[dict[str, Any]]:
    """The rows of a ledger file. A half-written last line is skipped."""
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows
