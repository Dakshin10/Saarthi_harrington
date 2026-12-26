"""The same question is not paid for twice.

- Asked again while the first one is still being answered (the phone repeats a message, or two
  screen events arrive together): both get the one answer.
- Said again soon in the same session, when the caller allows it with [seconds]: the same answer.

The second is for the restatement of a request only, never for a step on the screen. The same page
asked about again usually means that the last step was wrong or did nothing, and then the old answer
is exactly the one not to give (measured: 1 of 395 calls was a harmless repeat).

The key is the whole question and always holds the run or session, so nothing is shared between
users. Only the model's words are kept, in memory.
"""
from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import Awaitable, Callable
from typing import Any

_MOST = 256

_clock = time.monotonic  # replaced in tests
_kept: dict[str, tuple[float, dict[str, Any]]] = {}
_asking: dict[str, asyncio.Future[dict[str, Any] | None]] = {}
counts = {"asked": 0, "reused": 0, "joined": 0}


def reset() -> None:
    _kept.clear()
    _asking.clear()
    counts.update(asked=0, reused=0, joined=0)


def key(owner: str, *parts: object) -> str:
    return owner + ":" + hashlib.sha256(repr(parts).encode()).hexdigest()


async def ask_once(
    name: str,
    ask: Callable[[], Awaitable[dict[str, Any] | None]],
    *,
    seconds: float = 0.0,
    keep: Callable[[dict[str, Any]], bool] = bool,
) -> tuple[dict[str, Any] | None, bool]:
    """(answer, was it asked now). [seconds] = 0 only joins questions that are still open."""
    now = _clock()
    held = _kept.get(name)
    if held is not None and seconds > 0 and now - held[0] <= seconds:
        counts["reused"] += 1
        return dict(held[1]), False
    running = _asking.get(name)
    if running is not None:
        answer = await asyncio.shield(running)
        if answer is not None:
            counts["joined"] += 1
            return dict(answer), False
    future: asyncio.Future[dict[str, Any] | None] = asyncio.get_running_loop().create_future()
    _asking[name] = future
    answer = None
    try:
        counts["asked"] += 1
        answer = await ask()
        if answer is not None and seconds > 0 and keep(answer):
            while len(_kept) >= _MOST:
                _kept.pop(next(iter(_kept)))
            _kept[name] = (_clock(), dict(answer))
        return answer, True
    finally:
        if not future.done():
            future.set_result(answer)
        if _asking.get(name) is future:
            del _asking[name]
