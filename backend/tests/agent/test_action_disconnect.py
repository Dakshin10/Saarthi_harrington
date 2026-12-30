"""A closed HTTP connection must cancel queued and running decisions."""
import asyncio

import pytest
from fastapi import HTTPException, Request

from app.api.v1 import sessions


@pytest.mark.asyncio
@pytest.mark.parametrize("queued", [True, False])
async def test_lost_phone_cancels_turn(monkeypatch: pytest.MonkeyPatch, queued: bool) -> None:
    started = asyncio.Event()
    cancelled = asyncio.Event()
    lock = asyncio.Lock()
    if queued:
        await lock.acquire()
    monkeypatch.setitem(sessions._ACTION_TURNS, "test", lock)

    async def work(*args: object) -> None:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    async def lost() -> dict[str, str]:
        if not queued:
            await started.wait()
        return {"type": "http.disconnect"}

    monkeypatch.setattr(sessions, "_action_turn", work)
    request = Request({"type": "http"}, receive=lost)
    with pytest.raises(HTTPException) as exc:
        await asyncio.wait_for(sessions.handle_action_event(request, "test", {}, "device", None), 2)
    assert exc.value.status_code == 499
    assert started.is_set() == cancelled.is_set() == (not queued)
    assert lock.locked() == queued
