"""The hint in a search box changes every few seconds: Guide names the box, never the hint."""
from __future__ import annotations

from app.agent.guide_wording import guide_sentence
from app.agent.schemas import ScreenSnapshot
from tests.agent.test_crowded_pages import _el


def test_a_changing_hint_is_called_the_search_box() -> None:
    page = [_el(0, clickable=True, role="button"), _el(1, "Try 'Pizza'", clickable_ancestor_id="e0"),
            _el(2, "Search", clickable=True), _el(3, "Search history", clickable=True),
            _el(4, 'Search "game night"', clickable=True)]
    snap = ScreenSnapshot(snapshot_id="s", package="in.food", elements=page)
    said = [guide_sentence({"action": "tap", "element_id": i}, snap, "en") for i in ("e1", "e2", "e3", "e4")]
    assert said == ["Tap the search box.", "Tap Search.", "Tap Search history.",
                    "Tap the search box."]


def test_screen_reader_words_are_not_read_out() -> None:
    page = [_el(0, clickable=True, role="edit_text", desc="Double tap to open search page"),
            _el(1, desc="Double tap to book Cab Economy", clickable=True, role="button"),
            _el(2, "Where are you going?", clickable=True, role="button"),
            _el(3, desc="Type to search restaurants or dishes", clickable=True),
            _el(4, desc="Scooty ride. Estimated fare ₹97in 3 mins", clickable=True)]
    snap = ScreenSnapshot(snapshot_id="s", package="in.food", elements=page)
    said = [guide_sentence({"action": "tap", "element_id": f"e{i}"}, snap, "en") for i in range(5)]
    assert said == ["Tap the search box.", "Tap Book Cab Economy.", "Tap Where are you going.",
                    "Tap the search box.", "Tap Scooty ride."]


def test_a_changing_hint_that_the_model_calls_the_search_bar_is_not_named() -> None:
    snap = ScreenSnapshot(snapshot_id="s", package="shop", elements=[
        _el(0, desc="shoes", clickable=True, bounds_norm=[0.15, 0.18, 0.78, 0.2]),
        _el(1, desc="Shoes", clickable=True, bounds_norm=[0.1, 0.3, 0.3, 0.36])])
    said = [guide_sentence({"action": "tap", "element_id": i}, snap, "en", "Tap the search bar at the top.")
            for i in ("e0", "e1")]
    assert said == ["Tap the search box.", "Tap Shoes."]
