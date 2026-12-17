"""Gemini-only demo path: attribution, no Groq stand-in, failures reported (mocked; no network)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from app.vision.gemini.client import MockGroundingProvider, MockGroundMode
from app.vision.provider import MockMode, MockVisionProvider, set_vision_provider
from tests.vision import test_vision_ground as base
from tests.vision import test_vision_select as sel
from tests.vision.test_vision_ground import FOUND, ground, ready

client = base.client
settings = base.settings

pytestmark = pytest.mark.asyncio


async def test_reply_carries_provider_and_fallback_flag(client: AsyncClient, settings: Any) -> None:
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.REPLY, FOUND))
    r = await ground(client, headers, sid)
    assert r["status"] == "target_found"
    assert r["provider"] == "mock"
    assert r["fallback_allowed"] is True


async def test_gemini_only_failure_forbids_fallback(client: AsyncClient, settings: Any) -> None:
    settings.vision_groq_fallback_enabled = False
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.TIMEOUT))
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"], r["target"]) == ("analysis_failed", "timeout", None)
    assert r["fallback_allowed"] is False


async def test_select_refuses_when_fallback_disabled(client: AsyncClient, settings: Any) -> None:
    mock = MockVisionProvider(MockMode.FIRST)
    set_vision_provider(mock)
    sel.enable(settings)
    settings.vision_groq_fallback_enabled = False
    headers, sid = await sel.device(client)
    await sel.consent(client, headers)
    r = await sel.post(client, headers, sid)
    assert (r["status"], r["reason"]) == ("refused", "fallback_disabled")
    assert mock.calls == 0
