"""The button that books or orders: Action stops before it, Guide warns, "Confirm location" asks."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.action_schemas import ActionRun
from app.agent.nodes.action_agent import validate_action_decision
from app.agent.nodes.safety import _action_veto
from app.agent.schemas import ScreenSnapshot
from app.agent.state import SessionState
from app.safety.policy import action_step_verdict
from tests.agent.test_crowded_pages import _el

FINAL = ["Book Bike", "Book ride", "Request ride", "Confirm booking", "Place order", "Book now",
         "Double tap to book Scooty"]


def _verdict(label: str) -> tuple[str, str]:
    return action_step_verdict(action="tap", label=label, role="button", package="in.ride")


@pytest.mark.parametrize("label", FINAL)
def test_a_final_button_is_refused(label: str) -> None:
    assert _verdict(label) == ("refuse", "final_button")


def test_other_confirm_buttons_ask_first() -> None:
    assert _verdict("Confirm location") == ("confirm", "irreversible_label")
    assert _verdict("Confirm payment") == ("refuse", "banned_label")


@pytest.mark.parametrize("label", ["Bookmarks", "Bike", "Your orders", "Facebook", "Order history"])
def test_ordinary_buttons_are_not_held(label: str) -> None:
    assert _verdict(label)[0] == "allow"


def _veto(mode: str) -> dict[str, Any]:
    state = SessionState(session_id="s", mode="action", event_type="ACTION_RESULT")
    run = ActionRun(run_id="r", goal="book a taxi", language="en", mode=mode)  # type: ignore[arg-type]
    state.action_run = run.model_dump()
    state.directive = {"type": "ACT_STEP", "steps": [{"action": "tap", "element_id": "e0"}]}
    state.snapshot = {"snapshot_id": "s", "package": "in.ride", "elements": [
        {"id": "e0", "role": "button", "text": "Book Bike", "clickable": True, "visible": True,
         "region": "bottom_center", "bounds_norm": [0.0, 0.9, 1.0, 1.0]}]}
    return _action_veto(state)["directive"]


def test_action_stops_and_says_so() -> None:
    said = _veto("action")
    assert (said["type"], said["reason_code"]) == ("ACTION_DONE", "veto:final_button")
    assert "press the last button yourself" in said["speech_text"]


def test_guide_rings_it_with_a_warning() -> None:
    said = _veto("guide")
    assert said["warning"] is True
    assert "tap Book Bike yourself" in said["speech_text"]


@pytest.mark.parametrize("answer", [
    {"element_id": "e0"},  # drawn by the app: no role, not marked clickable
    {"element_id": None, "target_description": "Book Cab Economy button at the bottom"},
])
def test_an_unmarked_final_button_reaches_the_safety_check(answer: dict[str, Any]) -> None:
    snap = ScreenSnapshot(snapshot_id="s", package="in.ride", elements=[
        _el(0, desc="Double tap to book Cab Economy", role="other")])
    _, steps, err = validate_action_decision(
        {"action": "tap", "risk": "medium", **answer}, snap, vision_ok=False)
    assert err is None
    assert _verdict(steps[0].label or "") == ("refuse", "final_button")
