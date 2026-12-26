"""F9: a visible word must never end a guide. Only the phone's own state may."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.agent.nodes import plan as plan_module
from app.agent.schemas import (
    ElementStateSpec,
    PostconditionAnyOf,
    PostconditionAnyOfLabels,
    PostconditionElementState,
    PostconditionInPlace,
    PostconditionPackage,
    PostconditionRowSubtitle,
    RowSubtitleSpec,
)
from app.agent.state import SessionState
from app.nav.goal_post import device_goal, goal_post_for

SETTINGS = "com.android.settings"
WORDS = PostconditionAnyOfLabels(any_of_labels=["Screen timeout", "2 minutes"], package=SETTINGS)
SWITCH_ON = PostconditionElementState(
    element_state=ElementStateSpec(label_any=["Dark mode"], role="switch", checked=True)
)


@pytest.mark.parametrize(
    "check",
    [
        WORDS,
        PostconditionPackage(package=SETTINGS),
        PostconditionRowSubtitle(
            row_subtitle=RowSubtitleSpec(row_label_any=["Font size"], subtitle_any=["Large"])
        ),
        PostconditionElementState(element_state=ElementStateSpec(label_any=["Dark mode"])),
        PostconditionInPlace(),
        PostconditionAnyOf(any_of=[SWITCH_ON, WORDS]),
        None,
    ],
)
def test_words_and_open_screens_are_never_a_goal(check: object) -> None:
    assert goal_post_for(check, "make the text bigger") is None


def test_a_switch_position_stays_a_goal() -> None:
    assert goal_post_for(SWITCH_ON, "turn on dark mode") == SWITCH_ON


@pytest.mark.parametrize(
    ("request_text", "device", "want", "seconds"),
    [
        ("Turn on Wi-Fi", "wifi", "on", None),
        ("please switch the wifi off", "wifi", "off", None),
        ("How do I turn on Bluetooth?", "bluetooth", "on", None),
        ("disable bluetooth", "bluetooth", "off", None),
        ("turn on the flashlight", "torch", "on", None),
        ("torch off", "torch", "off", None),
        ("change the screen timeout", "screen_timeout", "changed", None),
        ("set screen timeout to 2 minutes", "screen_timeout", "changed", 120),
        ("change screen time out to 30 seconds", "screen_timeout", "changed", 30),
    ],
)
def test_the_phone_state_the_user_asked_for(
    request_text: str, device: str, want: str, seconds: int | None
) -> None:
    goal = device_goal(request_text)
    assert goal is not None
    assert (goal.device, goal.want, goal.seconds) == (device, want, seconds)


@pytest.mark.parametrize(
    "request_text",
    [
        "turn on wifi hotspot",
        "turn on wifi calling",
        "connect to wifi",
        "why is my wifi not working",
        "turn on bluetooth tethering",
        "do not turn on wifi",
        "turn on wifi and bluetooth",
        "make the screen timeout longer",
        "change the font size",
        "",
    ],
)
def test_anything_less_than_a_plain_request_names_no_phone_state(request_text: str) -> None:
    assert device_goal(request_text) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("layer", ["nav_kb", "intent_planner", "contact_guide"])
async def test_every_plan_leaves_the_planner_without_a_word_goal(layer: str) -> None:
    out = {"plan": {"goal": "change font size", "goal_post": WORDS.model_dump()}, "plan_layer": layer}
    state = SessionState(session_id="s", device_id="d", transcript="change the font size")
    with patch.object(plan_module, "_plan_for", AsyncMock(return_value=out)):
        result = await plan_module.plan_node(state)
    assert result["plan"]["goal_post"] is None


@pytest.mark.asyncio
async def test_a_plan_carries_the_phone_state_from_the_users_words() -> None:
    out = {"plan": {"goal": "Settings > Display", "goal_post": WORDS.model_dump()}}
    state = SessionState(session_id="s", device_id="d", transcript="change the screen timeout")
    with patch.object(plan_module, "_plan_for", AsyncMock(return_value=out)):
        result = await plan_module.plan_node(state)
    assert result["plan"]["goal_post"] == {
        "type": "DEVICE_STATE", "device": "screen_timeout", "want": "changed", "seconds": None,
    }
