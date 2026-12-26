"""A named button that its app does not mark as clickable is still a right answer."""
from __future__ import annotations

import pytest

from app.agent.nodes.action_agent import validate_action_decision
from app.agent.schemas import ScreenSnapshot
from tests.agent.test_crowded_pages import _el


def _check(**kw: object) -> str | None:
    snap = ScreenSnapshot(snapshot_id="s", package="in.ride", elements=[_el(0, **kw)])  # type: ignore[arg-type]
    raw = {"action": "tap", "element_id": "e0", "risk": "none", "say": "Tap it"}
    _, steps, err = validate_action_decision(raw, snap, vision_ok=False)
    assert (err is None) == bool(steps)
    return err


@pytest.mark.parametrize("role", ["button", "image_button", "edit_text"])
def test_a_named_button_may_be_tapped(role: str) -> None:
    assert _check(text="Where do you want to go?", role=role) is None


def test_plain_text_and_nameless_buttons_are_still_rejected() -> None:
    assert _check(text="Explore", role="text") is not None
    assert _check(role="button") is not None


def _type(**kw: object) -> tuple[list, str | None]:
    snap = ScreenSnapshot(snapshot_id="s", package="in.ride", elements=[_el(0, **kw)])  # type: ignore[arg-type]
    raw = {"action": "type_text", "element_id": "e0", "text": "Airport", "say": "x",
           "then": [{"action": "scroll_down"}]}
    _, steps, err = validate_action_decision(raw, snap, vision_ok=False)
    return steps, err


def test_a_drawn_field_may_be_tapped() -> None:
    assert _check(desc="Enter drop location", role="other") is None
    assert _check(desc="Rate your last trip", role="other") is not None
    assert _check(text="Enter drop location", role="text") is not None
    assert _check(desc="Enter drop location", role="other", bounds_norm=[0, 0.1, 1, 0.9]) is not None


def test_typing_into_a_drawn_field_opens_it_first() -> None:
    steps, err = _type(text="Where do you want to go?", role="button")
    assert err is None and [s.action for s in steps] == ["tap"]
    steps, err = _type(text="Rate us", role="button")
    assert not steps and err is not None


@pytest.mark.parametrize(("name", "allowed"), [
    ("Back", True), ("Navigate up", True), ("Close button", True), ("Search", True),
    ("Go back to payment", False), ("Close account", False), ("Pay", False),
])
def test_an_unmarked_item_that_only_moves_through_pages_may_be_tapped(name: str, allowed: bool) -> None:
    assert (_check(desc=name, role="other") is None) == allowed
