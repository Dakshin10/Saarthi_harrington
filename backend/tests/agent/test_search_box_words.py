"""The hint in a search box changes every few seconds: Guide names the box, never the hint."""
from __future__ import annotations

from app.agent.guide_wording import guide_sentence
from app.agent.schemas import ScreenSnapshot
from tests.agent.test_crowded_pages import _el


def test_a_changing_hint_is_called_the_search_box() -> None:
    page = [_el(0, clickable=True, role="button"), _el(1, "Try 'Pizza'", clickable_ancestor_id="e0"),
            _el(2, "Search", clickable=True), _el(3, "Search history", clickable=True)]
    snap = ScreenSnapshot(snapshot_id="s", package="in.food", elements=page)
    said = [guide_sentence({"action": "tap", "element_id": i}, snap, "en") for i in ("e1", "e2", "e3")]
    assert said == ["Tap the search box.", "Tap Search.", "Tap Search history."]
