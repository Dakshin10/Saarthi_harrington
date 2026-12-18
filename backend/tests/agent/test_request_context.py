"""What carries over between two requests: last task, offered buttons, one question per request."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.agent.nodes.intent import intent_node
from app.agent.request_context import (
    make_previous_task,
    match_pending_choice,
    previous_task_block,
    seed_turns,
)
from app.agent.schemas import Preferences
from app.agent.session_store import InMemorySessionStore, set_session_store
from app.agent.state import SessionState
from app.agent.symptoms import Interpretation
from app.agent.understanding_policy import decide_understanding
from app.main import app

CLOSE_CHOICES = {
    "intent_class": "task",
    "app": None,
    "goal": "increase font size",
    "confidence": 0.6,
    "interpretations": [
        {"app": "WhatsApp", "goal": "increase font size", "label": "வாட்ஸ்அப் எழுத்து", "confidence": 0.6},
        {"app": "Settings", "goal": "increase display font size", "label": "முழு போன்", "confidence": 0.55},
    ],
}


def _groq(value: Any) -> Any:
    return patch("app.agent.nodes.intent.call_groq_structured", new=AsyncMock(return_value=value))


async def _turn(state: SessionState, text: str) -> tuple[SessionState, dict[str, Any]]:
    current = state.model_copy(update={"transcript": text})
    out = await intent_node(current)
    return current.model_copy(update=out), out


@pytest.mark.asyncio
async def test_localized_button_starts_exactly_what_it_stood_for() -> None:
    state = SessionState(prefs=Preferences(language="ta"))
    with _groq(CLOSE_CHOICES):
        state, asked = await _turn(state, "எழுத்து சின்னதா இருக்கு")
    assert asked["directive"]["chips"] == ["வாட்ஸ்அப் எழுத்து", "முழு போன்"]

    with _groq(None) as mock:
        _, started = await _turn(state, "முழு போன்.")
        mock.assert_not_awaited()
    assert started["directive"] is None
    assert (started["app"], started["goal"]) == ("Settings", "increase display font size")
    assert started["needs_confirmation"] is False
    assert started["pending_choices"] == []
    assert started["previous_task"]["goal"] == "increase display font size"


@pytest.mark.asyncio
async def test_question_limit_applies_to_one_request_not_the_whole_session() -> None:
    state = SessionState(prefs=Preferences(language="en"))
    with _groq(CLOSE_CHOICES):
        state, _ = await _turn(state, "letters are too small")
        assert state.clarifications_asked == 1
        state, second = await _turn(state, "the letters you know")
        assert second["directive"] is None, "never a second question for the same request"
        assert state.clarifications_asked == 0
        _, third = await _turn(state, "letters are too small")
    assert third["directive"]["type"] == "ASK"


@pytest.mark.asyncio
async def test_bigger_follows_the_previous_task_when_the_model_is_down() -> None:
    state = SessionState(
        prefs=Preferences(language="en"),
        previous_task=make_previous_task("WhatsApp", "increase font size"),
    )
    with _groq(None):
        _, out = await _turn(state, "bigger")
    assert out["app"] == "WhatsApp"
    assert "font size" in out["goal"]


@pytest.mark.asyncio
async def test_previous_task_reaches_the_model_prompt() -> None:
    state = SessionState(
        prefs=Preferences(language="en"),
        previous_task=make_previous_task("WhatsApp", "increase font size"),
    )
    with _groq(None) as mock:
        await _turn(state, "bigger")
    assert "increase font size in WhatsApp" in mock.await_args.args[0]


def test_context_is_masked_short_and_limited() -> None:
    turns = seed_turns(["one", "", "my otp is 482913", "x" * 500, "last"])
    assert len(turns) == 3
    assert all("482913" not in t["text"] and len(t["text"]) <= 120 for t in turns)
    task = make_previous_task("Phone", "call 9876543210")
    assert task is not None and "9876543210" not in task["goal"]
    assert make_previous_task("WhatsApp", "  ") is None
    assert previous_task_block(None) == ""


def test_unrelated_words_do_not_match_a_button() -> None:
    state = SessionState(
        transcript="open whatsapp status",
        pending_choices=[{"label": "WhatsApp", "app": "WhatsApp", "goal": "x"}],
    )
    assert match_pending_choice(state) is None
    assert match_pending_choice(state.model_copy(update={"transcript": "whatsapp"})) is not None


@pytest.mark.parametrize("lang", ["ta", "hi", "kn", "te", "ml"])
def test_yes_no_question_has_no_english_goal_inside_it(lang: str) -> None:
    decision = decide_understanding(
        [Interpretation(app="WhatsApp", goal="delete chat", label="x", confidence=0.9)],
        transcript="delete chat",
        goal="delete chat",
        language=lang,
        clarifications_asked=0,
        installed_apps=[],
    )
    assert decision.action == "ASK_YES_NO"
    assert "delete" not in (decision.prompt_caption or "")
    assert "WhatsApp" in (decision.prompt_caption or "")


@pytest.mark.asyncio
async def test_new_session_accepts_context_and_old_clients_still_work() -> None:
    store = InMemorySessionStore()
    set_session_store(store)
    try:
        with TestClient(app) as client:
            reg = client.post(
                "/v1/devices/register",
                json={"app_version": "0.1.0", "android_sdk": 34, "device_model": "x", "locale": "en-IN"},
            )
            headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}
            old = client.post("/v1/sessions", json={"ui_locale": "en-IN"}, headers=headers)
            new = client.post(
                "/v1/sessions",
                json={
                    "ui_locale": "en-IN",
                    "recent_requests": ["make letters bigger in whatsapp"],
                    "previous_goal": "increase font size",
                    "previous_app": "WhatsApp",
                },
                headers=headers,
            )
        assert (old.status_code, new.status_code) == (201, 201)
        old_state = await store.get(old.json()["session_id"])
        new_state = await store.get(new.json()["session_id"])
        assert old_state is not None and old_state.previous_task is None and old_state.turns == []
        assert new_state is not None
        assert new_state.previous_task == {"app": "WhatsApp", "goal": "increase font size"}
        assert new_state.turns[0]["text"] == "make letters bigger in whatsapp"
    finally:
        set_session_store(None)  # type: ignore[arg-type]
