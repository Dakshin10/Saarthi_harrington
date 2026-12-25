"""Action mode: the torch, and sliders such as screen brightness."""
from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from app.agent.action_brightness import match_brightness
from app.agent.action_intents import match_intent
from app.agent.action_known import rung_knows
from app.agent.nodes import action_agent as aa
from app.agent.schemas import ElementRole, ScreenSnapshot
from app.safety.policy import action_step_verdict
from tests.agent.test_action_mode import (
    LAUNCHER_PAGE,
    el,
    new_state,
    result,
    screen,
    scripted,
    start,
)

TODAY = date(2026, 12, 25)
DISPLAY = screen(
    "display", "com.android.settings",
    el("e0", "Dark"),
    el("e1", None, role=ElementRole.other, clickable=False).model_copy(
        update={"desc": "Brightness"}),
    el("e2", "Brightness", role=ElementRole.text, clickable=False).model_copy(
        update={"bounds_norm": [0.1, 0.2, 0.3, 0.22]}),
)


def steps(state: Any) -> list[dict[str, Any]]:
    return list((state.directive or {}).get("steps") or [])


@pytest.fixture
def silent_model(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    return scripted(monkeypatch)


@pytest.mark.parametrize(("goal", "on"), [
    ("turn on the torch", True),
    ("switch the flashlight off", False),
    ("torch on pannu", True),
    ("டார்ச் ஆன் பண்ணு", True),
    ("टॉर्च बंद करो", False),
])
def test_a_torch_request_needs_no_model(goal: str, on: bool) -> None:
    match = match_intent(goal, TODAY)
    assert match is not None and match.spec == {"kind": "SET_TORCH", "on": on}
    assert rung_knows(goal, TODAY, "en")


@pytest.mark.parametrize("goal", [
    "torch", "is the torch on in the kitchen", "buy a torch", "turn on the torch and call ravi",
])
def test_other_words_about_a_torch_are_left_to_the_model(goal: str) -> None:
    assert match_intent(goal, TODAY) is None


async def test_the_torch_is_done_only_after_the_phone_saw_it_change(
    silent_model: list[str],
) -> None:
    state = await start(new_state(), "turn on the torch", LAUNCHER_PAGE)
    assert steps(state)[0]["intent"] == {"kind": "SET_TORCH", "on": True}
    assert state.directive["speech_text"] == "Turning on Torch."
    ended = await result(state, LAUNCHER_PAGE)
    assert ended.action_run["outcome"] == "done"
    assert silent_model == []


async def test_a_torch_that_did_not_change_is_not_called_done(silent_model: list[str]) -> None:
    state = await start(new_state(), "turn on the torch", LAUNCHER_PAGE)
    ended = await result(state, LAUNCHER_PAGE, outcome="REFUSED", executed=0,
                         reason_code="torch_not_confirmed")
    assert ended.action_run["outcome"] == "failed"


async def test_guide_never_switches_the_torch_itself(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "wait"}, {"action": "wait"})
    state = await start(new_state(), "turn on the torch", LAUNCHER_PAGE, mode="guide")
    assert all(s["action"] != "open_intent" for s in steps(state))


@pytest.mark.parametrize(("goal", "way"), [
    ("make the screen brighter", "up"),
    ("increase the brightness", "up"),
    ("reduce screen brightness", "down"),
    ("make my phone screen dimmer please", "down"),
    ("make the text brighter", None),
    ("increase the volume", None),
    ("make the screen brighter and open whatsapp", None),
    ("brightness", None),
    # A complaint is the opposite of the request; the model reads those.
    ("the screen is dim", None),
    ("my screen dim", None),
    ("brightness is less", None),
    ("brightness less", None),
    ("dim the screen", "down"),
])
def test_brightness_requests(goal: str, way: str | None) -> None:
    assert match_brightness(goal) == way


async def test_brighter_moves_the_slider_of_the_brightness_row(silent_model: list[str]) -> None:
    state = await start(new_state(), "make the screen brighter", LAUNCHER_PAGE)
    assert steps(state)[0]["intent"]["action"] == "android.settings.DISPLAY_SETTINGS"
    state = await result(state, DISPLAY)
    assert (steps(state)[0]["action"], steps(state)[0]["element_id"]) == ("slider_up", "e1")
    ended = await result(state, DISPLAY)
    assert ended.action_run["outcome"] == "done"
    assert silent_model == []


async def test_a_slider_that_did_not_move_is_not_called_done(silent_model: list[str]) -> None:
    state = await start(new_state(), "make the screen brighter", LAUNCHER_PAGE)
    state = await result(state, DISPLAY)
    ended = await result(state, DISPLAY, outcome="REFUSED", executed=0,
                         reason_code="slider_not_moved")
    assert ended.action_run["outcome"] == "failed"


def test_the_model_may_move_a_named_slider_but_not_an_unnamed_one() -> None:
    snap = ScreenSnapshot.model_validate(DISPLAY)
    raw = {"action": "slider_down", "element_id": "e1"}
    _, wire, err = aa.validate_action_decision(raw, snap, vision_ok=False)
    assert err is None and wire[0].action == "slider_down" and wire[0].label == "Brightness"
    bare = ScreenSnapshot.model_validate(
        screen("bare", "com.android.settings", el("e0", None, role=ElementRole.other)))
    _, wire, err = aa.validate_action_decision(
        {"action": "slider_up", "element_id": "e0"}, bare, vision_ok=False)
    assert wire == [] and err is not None


def test_a_slider_is_never_moved_in_a_blocked_app() -> None:
    verdict, _ = action_step_verdict(action="slider_up", label="Amount", role="other",
                                     package="com.phonepe.app")
    assert verdict == "refuse"
