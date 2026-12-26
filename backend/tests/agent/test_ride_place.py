"""The user is told when the page with the fares does not show the place that was asked for."""
from __future__ import annotations

import pytest

from app.agent.action_rides import place_not_seen
from app.agent.schemas import ScreenSnapshot


def _page(*texts: str) -> ScreenSnapshot:
    return ScreenSnapshot.model_validate({
        "snapshot_id": "s", "package": "in.ride", "screen_signature": "x", "elements": [
            {"id": f"e{i}", "role": "text", "text": t, "clickable": False, "visible": True, "region": "top_center",
             "bounds_norm": [0, i / 10, 1, (i + 1) / 10]} for i, t in enumerate(texts)]})


@pytest.mark.parametrize(("goal", "place"), [
    ("Book a cab to Central Station", "Central Station"),
    ("book an auto to the airport in Uber", "airport"),
    ("I want to book a ride to Egmore from here", "Egmore"),
    ("Book a cab", None),
    ("Book a cab to சென்னை", None),
    ("Book a cab to go home", None),
    ("Book a cab to home", None),
])
def test_a_place_that_is_not_on_the_page_is_named(goal: str, place: str | None) -> None:
    assert place_not_seen(goal, _page("Auto ₹90 fare", "Cab ₹200 fare")) == place


def test_a_place_that_is_on_the_page_is_not_mentioned() -> None:
    page = _page("Puratchi Thalaivar Central Railway Station", "Cab ₹200 fare")
    assert place_not_seen("Book a cab to Central Station", page) is None
