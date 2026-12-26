"""The app a request names opens at once; the rest is worked out meanwhile."""
from __future__ import annotations

import asyncio

import pytest

from app.agent.nodes import action_agent
from tests.agent.test_action_mode import new_state, result, scripted, start
from tests.agent.test_action_shortcuts import HOME

GMAIL = {"package": "com.google.android.gm", "name": "Gmail"}
RAPIDO = {"package": "com.rapido.passenger", "name": "Rapido"}


def _page(package: str) -> dict:
    return {**HOME, "snapshot_id": "app", "package": package}


@pytest.fixture
def slow_model(monkeypatch: pytest.MonkeyPatch) -> asyncio.Event:
    """The model answers only when the event is set."""
    ready = asyncio.Event()

    async def understand(goal: str, _language: str) -> str:
        await ready.wait()
        return goal

    monkeypatch.setattr(action_agent, "understand", understand)
    return ready


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_the_named_app_opens_before_the_model_answers(
        slow_model: asyncio.Event, mode: str) -> None:
    st = await asyncio.wait_for(
        start(new_state(), "Book a taxi to Gandhipuram on Rapido", HOME, mode=mode, app=RAPIDO), 2)
    d = st.directive or {}
    assert [(s["action"], s["package"]) for s in d["steps"]] == [("open_app", RAPIDO["package"])]
    assert "Rapido" in (d["speech_text"] or "")
    slow_model.set()


async def test_open_gmail_needs_no_model_at_all(slow_model: asyncio.Event) -> None:
    st = await asyncio.wait_for(start(new_state(), "Open Gmail", HOME, app=GMAIL), 2)
    assert (st.directive or {})["steps"][0]["package"] == GMAIL["package"]
    st = await asyncio.wait_for(result(st, _page(GMAIL["package"])), 2)
    d = st.directive or {}
    assert (d["type"], d["outcome"], d["reason_code"]) == ("ACTION_DONE", "done", "app_opened")


async def test_the_rest_goes_on_in_the_open_app(monkeypatch: pytest.MonkeyPatch) -> None:
    async def understand(goal: str, _language: str) -> str:
        return goal

    monkeypatch.setattr(action_agent, "understand", understand)
    scripted(monkeypatch, {"action": "wait", "say": "x"})
    st = await start(new_state(), "Open Gmail and tap Compose", HOME, app=GMAIL)
    st = await result(st, _page(GMAIL["package"]))
    d = st.directive or {}
    assert (d["type"], d["steps"][0]["action"]) == ("ACT_STEP", "wait")


async def test_an_intent_is_still_used_once_the_request_is_understood(
        monkeypatch: pytest.MonkeyPatch) -> None:
    async def understand(_goal: str, _language: str) -> str:
        return "Search for old songs on YouTube"

    monkeypatch.setattr(action_agent, "understand", understand)
    app = {"package": "com.google.android.youtube", "name": "YouTube"}
    st = await start(new_state(), "I feel like hearing old songs in YouTube", HOME, app=app)
    st = await result(st, _page(app["package"]))
    step = (st.directive or {})["steps"][0]
    assert (step["action"], step["intent"]["query"]) == ("open_intent", "old songs")


@pytest.mark.parametrize(("goal", "app"), [
    ("Open PhonePe", {"package": "com.phonepe.app", "name": "PhonePe"}),
    ("Uninstall Rapido", RAPIDO),
    ("Turn off notifications for Gmail", GMAIL),
])
async def test_a_denied_app_or_a_request_about_the_app_is_not_opened(
        monkeypatch: pytest.MonkeyPatch, goal: str, app: dict) -> None:
    scripted(monkeypatch, {"action": "wait", "say": "x"})

    async def understand(said: str, _language: str) -> str:
        return said

    monkeypatch.setattr(action_agent, "understand", understand)
    st = await start(new_state(), goal, HOME, app=app)
    assert all(s.get("package") != app["package"] for s in (st.directive or {}).get("steps") or [])
