"""`LLM_PROVIDER=sico`: Sico looks, Android's facts help it, and Saarthi's checks decide."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.agent import sico_step
from app.agent.action_schemas import ActionRun
from app.agent.schemas import Element, ElementRole, ScreenSnapshot
from app.agent.state import SessionState
from app.core.config import get_settings
from app.llm import factory
from app.llm.cloud_guard import CloudModelForbiddenError
from app.llm.gemini import GeminiLLMClient
from app.llm.sico import SicoLLMClient
from tests.agent.test_action_mode import el, screen, start

Sent = list[dict[str, Any]]


@pytest.fixture(autouse=True)
def sico(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    s = get_settings()
    monkeypatch.setattr(s, "llm_provider", "sico")
    monkeypatch.setattr(s, "local_model_log_path", str(tmp_path / "steps.jsonl"))
    monkeypatch.setattr(sico_step, "take_picture", lambda: b"jpeg")
    monkeypatch.setattr(sico_step, "own_cards", list)
    monkeypatch.setattr(s, "sico_planner", "off")
    factory.set_llm_client(None)
    yield
    factory.set_llm_client(None)


def answers(action: dict[str, Any], command: str = "", sent: Sent | None = None) -> None:
    """A llama-server that gives [action] for a picture and [command] for a rewrite."""

    def reply(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if sent is not None:
            sent.append(body)
        look = isinstance(body["messages"][-1]["content"], list)
        call = f"<tool_call>{json.dumps(action)}</tool_call>"
        text = f"I see it.</think>\n<summary>Next.</summary>\n{call}" if look else command
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    factory.set_llm_client(SicoLLMClient(httpx.MockTransport(reply)))


def tap(x: int, y: int) -> dict[str, Any]:
    return {"action_type": "click", "coordinate": [x, y]}


def at(item: Element, top: float, bottom: float, left: float = 0.0, right: float = 1.0) -> Element:
    return item.model_copy(update={"bounds_norm": [left, top, right, bottom]})


async def go(goal: str, page: dict[str, Any], mode: str = "action") -> dict[str, Any]:
    state = await start(
        SessionState(session_id="s", install_id="i", mode="action"), goal, page, mode=mode
    )
    return dict(state.directive or {})


CHATS = (
    "com.example.chat",
    at(el("e0", "Archived"), 0.05, 0.1),
    at(el("e1", "Mohan Garden Club"), 0.65, 0.72),
    at(el("e2", "Kavitha Garden Club"), 0.74, 0.8),
)


def the_step(directive: dict[str, Any]) -> dict[str, Any]:
    return dict(directive["steps"][0])


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_sico_is_told_the_full_name_and_its_tap_becomes_a_saarthi_step(mode: str) -> None:
    sent: Sent = []
    answers(tap(400, 770), "Open the chat with Kavitha", sent)
    done = await go("kavitha oda chat open pannu", screen("chats", *CHATS), mode)
    looked = next(b for b in sent if isinstance(b["messages"][-1]["content"], list))
    told = looked["messages"][-1]["content"][0]["text"]
    assert '"Kavitha Garden Club"' in told and "Mohan" not in told
    assert told.startswith("Task:\n") and "\n\nHistory:" in told
    assert done["type"] == "ACT_STEP" and the_step(done)["element_id"] == "e2"


async def test_the_question_has_plain_history_and_nothing_about_saarthi_itself() -> None:
    """With raw steps, waits and a note about Saarthi's card, Sico tried to close the card."""
    run = ActionRun(run_id="r", goal="Open the chat with Kavitha", mode="guide")
    run.executed = [
        {"action": "open_app", "label": "Chats", "rung": "intent"},
        {"action": "wait", "label": "", "rung": "recipe"},
        {"action": "tap", "label": "Search", "rung": "tree"},
        {"action": "scroll_down", "label": "", "rung": "tree"},
    ]
    told = sico_step.question(run, ScreenSnapshot.model_validate(screen("chats", *CHATS)))
    assert told.endswith('History:\n1. Opened Chats.\n2. Tapped "Search".\n3. Scrolled down.')
    assert "Saarthi" not in told and "wait" not in told


def wake(on: bool) -> dict[str, Any]:
    return screen(
        "wake",
        "com.android.settings",
        at(el("e0", "Raise to wake"), 0.2, 0.24, 0, 0.6),
        at(el("e1", None, role=ElementRole.switch, checked=on), 0.21, 0.25, 0.8, 0.95),
    )


async def test_a_switch_that_is_already_on_is_never_pressed() -> None:
    sent: Sent = []
    answers(tap(870, 230), "Turn on Raise to wake", sent)
    done = await go("Put on raise to wake", wake(True))
    assert done["type"] == "ACTION_DONE" and done["reason_code"] == "model_done"
    told = sent[-1]["messages"][-1]["content"][0]["text"]
    assert 'The switch "Raise to wake" is already ON.' in told


async def test_a_switch_that_is_off_is_pressed() -> None:
    answers(tap(870, 230), "Turn on Raise to wake")
    done = await go("Put on raise to wake", wake(False))
    assert done["type"] == "ACT_STEP" and the_step(done)["element_id"] == "e1"


async def test_what_saarthi_knows_needs_no_model() -> None:
    sent: Sent = []
    answers(tap(870, 230), "", sent)
    done = await go("Put on Do Not Disturb", wake(False))
    assert not sent and the_step(done)["action"] == "open_intent"


async def test_it_does_not_start_what_nobody_asked_for() -> None:
    answers(tap(500, 850), "Show the stopwatch page")
    page = screen(
        "watch",
        "com.example.clock",
        at(el("e0", "Laps"), 0.05, 0.1),
        at(el("e1", "Start"), 0.8, 0.9),
    )
    done = await go("Show the stopwatch page", page)
    assert done["type"] != "ACT_STEP"


async def test_a_private_page_gets_no_picture(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: Sent = []
    taken: list[int] = []
    monkeypatch.setattr(sico_step, "take_picture", lambda: taken.append(1))
    answers(tap(500, 500), "Open the order page", sent)
    page = screen(
        "pin",
        "com.example.shop",
        at(el("e0", "Enter UPI PIN"), 0.1, 0.2),
        at(el("e1", "Orders"), 0.4, 0.6),
    )
    done = await go("Open the order page", page)
    assert not taken and done["reason_code"] == "veto:sensitive_screen"
    assert not any(isinstance(b["messages"][-1]["content"], list) for b in sent)


async def test_without_a_phone_on_the_cable_it_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sico_step, "take_picture", lambda: None)
    answers(tap(400, 770), "Open the chat with Kavitha")
    done = await go("Open the chat with Kavitha", screen("chats", *CHATS))
    assert done["type"] == "ACTION_DONE" and done["reason_code"] == "model_unavailable"


def test_no_cloud_model_and_only_this_computer(monkeypatch: pytest.MonkeyPatch) -> None:
    assert factory.llm_provider() == "sico" and factory.llm_configured()
    with pytest.raises(CloudModelForbiddenError):
        GeminiLLMClient()
    monkeypatch.setattr(get_settings(), "sico_base_url", "http://example.com:8080")
    with pytest.raises(ValueError, match="this computer"):
        SicoLLMClient()


def word_row(state: str) -> dict[str, Any]:
    """MIUI: the row says "On" or "Off" in words, and every text comes with checked=False."""
    row = [
        at(el("e0", None, role=ElementRole.other, clickable=True), 0.34, 0.45),
        at(el("e1", "Raise to wake", role=ElementRole.text, clickable=False), 0.34, 0.45),
        at(el("e2", state, role=ElementRole.text, clickable=False), 0.34, 0.45),
        at(el("e3", "Haptic feedback", role=ElementRole.text, clickable=False), 0.6, 0.7),
    ]
    inside = {"e1": "e0", "e2": "e0"}
    parts = [
        e.model_copy(update={"checked": False, "clickable_ancestor_id": inside.get(e.id)})
        for e in row
    ]
    return screen("words", "com.android.settings", *parts)


@pytest.mark.parametrize("mode", ["action", "guide"])
@pytest.mark.parametrize(
    ("goal", "state", "proven"),
    [
        ("Put on raise to wake", "On", True),
        ("Put on raise to wake", "Off", False),
        ("Put off raise to wake", "Off", True),
        ("Put off raise to wake", "On", False),
    ],
)
async def test_a_state_written_in_words_is_read_from_its_own_row(
    goal: str, state: str, proven: bool, mode: str
) -> None:
    answers({"action_type": "status", "goal_status": "complete"}, goal.replace("Put", "Turn"))
    done = await go(goal, word_row(state), mode)
    assert (done.get("reason_code") == "model_done") is proven


@pytest.mark.parametrize(("more", "then"), [(True, "scroll_down"), (False, None)])
async def test_a_wait_on_a_finished_page_is_not_waited_for(more: bool, then: str | None) -> None:
    """The next picture would be the same one: Saarthi scrolls on when there is more to see."""
    answers({"action_type": "wait"}, "Open the notes about trees")
    page = screen("p", "com.example.box", *(el(f"e{n}", f"Item {n}") for n in range(5)))
    page["can_scroll_down"] = more
    done = await go("open the notes about trees", page)
    assert (the_step(done)["action"] if done.get("steps") else None) == then


async def test_sico_retry_uses_refusal_and_blocks_same_choice() -> None:
    sent: Sent = []
    answers(tap(870, 230), sent=sent)
    page = ScreenSnapshot.model_validate(wake(False))
    run = ActionRun(run_id="r", goal="Turn on Raise to wake")
    old = [{"action": "tap", "element_id": "e1"}]
    assert await sico_step.decide(run, page, old, refusal="no effect") is None
    assert "previous target" in sent[-1]["messages"][-1]["content"][0]["text"]
    assert run.point is None
