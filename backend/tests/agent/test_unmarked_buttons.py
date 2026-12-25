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
