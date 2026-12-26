"""One time budget for everything one request asks of a model.

The request handler opens the budget; every Gemini call below it (app/llm/gemini_retry.py) may use
only the time that is left, however many layers call one after another. The deadline travels in a
context variable, so parallel tasks started by the request share it and no signature changes.
Work that outlives the request (background exploring) must run under [no_budget].
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

# With less than this left, another layer cannot finish: answer now instead.
LOW_SECONDS = 1.5

_deadline: ContextVar[float | None] = ContextVar("llm_request_deadline", default=None)


@contextmanager
def request_budget(seconds: float) -> Iterator[None]:
    """All model calls inside end within [seconds]. An inner budget only shortens an outer one."""
    end = time.monotonic() + seconds
    outer = _deadline.get()
    token = _deadline.set(end if outer is None else min(end, outer))
    try:
        yield
    finally:
        _deadline.reset(token)


@contextmanager
def no_budget() -> Iterator[None]:
    token = _deadline.set(None)
    try:
        yield
    finally:
        _deadline.reset(token)


def remaining() -> float | None:
    """Seconds left, never negative, or None outside a request."""
    end = _deadline.get()
    return None if end is None else max(0.0, end - time.monotonic())


def is_low() -> bool:
    left = remaining()
    return left is not None and left < LOW_SECONDS
