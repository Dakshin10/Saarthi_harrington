"""Bottom tabs on a crowded page, and history pages that end a Guide run."""
from __future__ import annotations

from app.agent.action_schemas import ActionDecision, ActionRun
from app.agent.nodes.action_agent import validate_action_decision
from app.agent.outcome_proof import not_proven
from app.agent.prompts.sanitization import shortlist_elements
from app.agent.schemas import Element, ScreenSnapshot
from tests.agent.test_crowded_pages import _el


def _low(el: Element) -> Element:
    return el.model_copy(update={"bounds_norm": [0.5, 0.9, 0.7, 0.95]})


def _page(*els: Element, package: str = "com.x.zomato") -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id="s", package=package, elements=list(els))


TAB = (_low(_el(56, clickable=True, role="other")),
       _low(_el(57, "Activity", clickable_ancestor_id="e56")))


def _tap(element_id: str, page: ScreenSnapshot, *, guided: bool = False) -> tuple:
    raw = {"action": "tap", "element_id": element_id, "say": "x"}
    return validate_action_decision(raw, page, vision_ok=False, guided=guided)


def test_the_tabs_reach_the_model_on_a_crowded_page() -> None:
    feed = [_el(i, f"Offer {i}", clickable=True) for i in range(56)]
    kept = shortlist_elements([*feed, *TAB], goal="Show my past trips", max_items=40)
    assert "e57" in [e.id for e in kept]


def test_the_box_of_a_tab_stands_for_its_name() -> None:
    _, steps, err = _tap("e56", _page(*TAB))
    assert err is None
    assert (steps[0].element_id, steps[0].label) == ("e56", "Activity")


def test_a_box_with_two_names_is_still_refused() -> None:
    two = _page(*TAB, _el(58, "Pay ₹50", clickable_ancestor_id="e56"))
    assert _tap("e56", two)[2] is not None


def test_a_row_with_a_name_and_an_address_goes_by_its_name() -> None:
    row = _el(5, clickable=True, bounds_norm=[0.0, 0.28, 1.0, 0.36])
    address = _el(6, "Example Road, Sample Nagar", clickable_ancestor_id="e5",
                  bounds_norm=[0.1, 0.32, 0.9, 0.35])
    name = _el(7, "Central Station", clickable_ancestor_id="e5", bounds_norm=[0.1, 0.29, 0.9, 0.31])
    _, steps, err = _tap("e5", _page(row, address, name))
    assert err is None
    assert (steps[0].element_id, steps[0].label) == ("e5", "Central Station")


def test_a_whole_card_with_many_names_is_still_refused() -> None:
    card = _el(5, clickable=True, bounds_norm=[0.0, 0.1, 1.0, 0.6])
    names = [_el(i, f"Dish {i}", clickable_ancestor_id="e5") for i in (6, 7)]
    assert _tap("e5", _page(card, *names))[2] is not None


def test_a_ride_with_a_spoken_name_can_be_shown_to_the_user() -> None:
    page = _page(_el(0, desc="Scooty ride. Estimated fare ₹90", role="other"))
    assert _tap("e0", page, guided=True)[2] is None
    assert _tap("e0", page)[2] is not None


def test_on_an_app_is_not_switching_on() -> None:
    page = _page(_el(0, "Ride History"), _el(1, "Bluetooth"))
    done = ActionDecision.model_validate({"action": "done", "element_id": "e0", "say": "x"})

    def why(goal: str) -> str | None:
        run = ActionRun(run_id="r", goal=goal, language="en", mode="guide")
        return not_proven(run, done, page)

    assert why("Show my past orders on Zomato") is None
    assert why("Turn on Bluetooth") is not None
    assert why("Bluetooth on") is not None
