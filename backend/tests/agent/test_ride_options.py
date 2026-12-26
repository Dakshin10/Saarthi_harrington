"""Rides with their fares end an Action run; a finished search ends a Guide run in any app."""
from __future__ import annotations

import pytest

from app.agent.action_lookups import words_searched_in_app
from app.agent.action_rides import ride_options_shown
from app.agent.action_schemas import ActionDecision, ActionRun
from app.agent.guide_checks import results_shown
from app.agent.nodes.action_agent import _asks_to_book
from app.agent.schemas import Element, ScreenSnapshot
from tests.agent.test_crowded_pages import _el

TAXI = "Book a taxi to Gandhipuram on Rapido"


def _page(*els: Element, package: str = "in.some.app", keyboard: bool = False) -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id="s", package=package, elements=list(els),
                          keyboard_visible=keyboard)


RIDES = _page(_el(0, desc="Auto ride. Estimated fare ₹272"),
              _el(1, desc="selected,Uber Go,Fare   ₹239.47,estimated drop-off 8:24pm"))


def test_rides_with_fares_are_the_end_of_a_booking() -> None:
    assert ride_options_shown(TAXI, RIDES)
    assert ride_options_shown("Get me an auto to the station", RIDES)


@pytest.mark.parametrize("goal", ["Book an Uber to Gandhipuram", "Take me to Gandhipuram on Uber",
                                  "I need to go to Gandhipuram on Rapido"])
def test_a_ride_asked_for_without_the_word_taxi_stops_at_the_fares(goal: str) -> None:
    assert ride_options_shown(goal, RIDES)


@pytest.mark.parametrize("goal", ["Show my ride history on Rapido", "Cancel my ride", "Open Uber",
                                  "Search for biryani on Zomato", "Book a car service"])
def test_other_goals_go_on(goal: str) -> None:
    assert not ride_options_shown(goal, RIDES)


def test_adverts_and_one_chosen_ride_are_not_the_list() -> None:
    assert not ride_options_shown(TAXI, _page(_el(0, "Bike"), _el(1, "₹60 off"), _el(2, "Auto")))
    assert not ride_options_shown(TAXI, _page(_el(0, desc="Auto ride. Estimated fare ₹272")))


@pytest.mark.parametrize(("goal", "words"), [
    ("Search for biryani on Swiggy", "biryani"),
    ("find chicken in black pepper on Zomato", "chicken in black pepper"),
    ("Search for my orders on Zomato", None),
    ("Open Zomato", None),
])
def test_the_words_of_a_search(goal: str, words: str | None) -> None:
    assert words_searched_in_app(goal) == words


def _run(goal: str, action: str, label: str, mode: str = "guide") -> ActionRun:
    run = ActionRun(run_id="r", goal=goal, language="en", mode=mode)  # type: ignore[arg-type]
    run.executed = [{"action": action, "label": label}]
    return run


def test_a_search_in_any_app_ends_when_its_page_is_open() -> None:
    page = _page(_el(0, "Biryani"), _el(1, "Most ordered for biryani"))
    goal = "Search for biryani on Zomato"
    assert results_shown(_run(goal, "tap", "Biryani"), page)
    assert not results_shown(_run(goal, "tap", "Search"), page)
    assert not results_shown(_run(goal, "tap", "Biryani"),
                             _page(_el(0, "Biryani"), keyboard=True))
    assert not results_shown(_run(goal, "type_text", "biryani"),
                             _page(_el(0, "Biryani"), package="com.x.launcher"))


def test_action_does_not_offer_to_book() -> None:
    ask = ActionDecision.model_validate({
        "action": "ask_user", "say": "Cab Economy is ₹298. Should I book it?",
        "options": ["Book Cab Economy (₹298)", "Cancel"]})
    which = ActionDecision.model_validate({
        "action": "ask_user", "say": "Which address?", "options": ["Home", "Work"]})
    assert _asks_to_book(_run(TAXI, "tap", "Auto", "action"), ask)
    assert not _asks_to_book(_run(TAXI, "tap", "Auto", "action"), which)
