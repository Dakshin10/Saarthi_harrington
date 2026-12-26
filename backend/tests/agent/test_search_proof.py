"""A search is done when the page shows what was asked for, not when the words were sent."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.action_schemas import ActionRun
from app.agent.action_understanding import unfaithful
from app.agent.guide_checks import results_shown
from app.agent.nodes import action_agent as aa
from app.agent.schemas import ScreenSnapshot
from app.agent.search_proof import (
    classify,
    goes_past_results,
    loses_the_words,
    search_subject,
)
from tests.agent.test_action_mode import new_state, result, scripted, start
from tests.agent.test_crowded_pages import _el

SHOP = "com.some.shop"


def _page(*labels: Any, keyboard: bool = False, query: str | None = None) -> ScreenSnapshot:
    """A header with the search words, and one row for each label."""
    rows = [_el(i + 1, t, bounds_norm=[0.0, 0.2 + i * 0.05, 1.0, 0.24 + i * 0.05])
            for i, t in enumerate(labels)]
    head = [_el(0, query, bounds_norm=[0.1, 0.05, 0.9, 0.1])] if query else []
    return ScreenSnapshot(snapshot_id="s", package=SHOP, elements=[*head, *rows],
                          keyboard_visible=keyboard, screen_signature="|".join(map(str, labels)))


@pytest.mark.parametrize(("goal", "subject"), [
    ("Find the Zorblax 9000 phone on Flipkart", "Zorblax 9000 phone"),
    ("Show me t-shirts in The Souled Store", "t-shirts"),
    ("Open Zepto and search for filter coffee", "filter coffee"),
    ("search for a table lamp", "table lamp"),
    ("Turn on dark mode", None), ("Show my orders on Zomato", None),
    ("Show the battery usage in Settings", "battery usage"),
])
def test_what_a_search_is_about(goal: str, subject: str | None) -> None:
    assert search_subject(goal) == subject


@pytest.mark.parametrize(("subject", "labels", "found"), [
    ("table lamp", ["Wooden Table Lamp, ₹499", "Desk Light"], "exact"),
    ("t-shirts", ["Men's Cotton T-Shirt", "Hoodie"], "exact"),
    ("5 kg rice", ["Basmati Rice 5kg", "Atta 1 kg"], "exact"),
    ("phone under 15000", ["Lava Phone, ₹8,299"], "exact"),
    ("Dune", ["Dune", "Arrival"], "exact"),
    ("Zorblax 9000 phone", ["LAVA Bold N4 Lite", "Ai+ Pulse 2 (Green)", "BOLTT EVO"], "unrelated"),
    ("Galaxy S24 case", ["Galaxy S23 Case", "Galaxy A15 Case"], "similar"),
    ("Zorblax 9000 phone", ["No results found for zorblax 9000 phone"], "none"),
    ("Zorblax 9000 phone", ["Sorry, we couldn't find any matches"], "none"),
])
def test_exact_similar_unrelated_and_no_results(subject: str, labels: list[str], found: str) -> None:
    assert classify(subject, _page(*labels, query=subject)).kind == found


def test_the_search_words_themselves_are_no_result() -> None:
    page = _page("Showing results for", '"9000 phone"', "Search instead for zorblax 9000 phone",
                 "LAVA Bold N4 Lite", query="zorblax 9000 phone")
    assert classify("Zorblax 9000 phone", page).kind != "exact"
    beside = ScreenSnapshot(snapshot_id="s", package=SHOP, elements=[
        _el(0, "Search instead for", bounds_norm=[0.04, 0.21, 0.31, 0.23]),
        _el(1, "zorblax 9000 phone", bounds_norm=[0.31, 0.21, 0.6, 0.23]),
        _el(2, "LAVA Bold N4 Lite", bounds_norm=[0.0, 0.3, 1.0, 0.5])])
    assert classify("Zorblax 9000 phone", beside).kind != "exact"


async def _searched(monkeypatch: pytest.MonkeyPatch, goal: str, words: str, page: ScreenSnapshot,
                    *answers: dict[str, Any], mode: str = "action") -> tuple[Any, list[str]]:
    field = ScreenSnapshot(snapshot_id="f", package=SHOP, screen_signature="field", elements=[
        _el(0, "Search", role="edit_text", clickable=True), _el(1, "Offers for you")])
    prompts = scripted(monkeypatch, {"action": "type_text", "element_id": "e0", "text": words},
                       *answers)
    state = await start(new_state(), goal, field.model_dump(), mode=mode)
    return await result(state, page.model_dump()), prompts


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_an_invented_product_is_never_done(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    page = _page("LAVA Bold N4 Lite", "Ai+ Pulse 2", "BOLTT EVO", "Nord", "Edge", "Moto G",
                 query="Zorblax 9000 phone")
    done = {"action": "done", "element_id": "e0", "say": "Here it is"}
    state, _ = await _searched(monkeypatch, "do find the Zorblax 9000 phone", "Zorblax 9000 phone",
                               page, done, done, done, done, mode=mode)
    end = state.directive or {}
    assert end["type"] == "ACTION_DONE" and end["outcome"] == "stopped"
    assert end["reason_code"] == "no_exact_match" and "Zorblax 9000 phone" in end["speech_text"]


async def test_no_results_is_said_as_such(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page("No results found", query="Zorblax lamp")
    state, _ = await _searched(monkeypatch, "find the Zorblax lamp", "Zorblax lamp", page,
                               {"action": "done", "element_id": "e1"})
    assert (state.directive or {})["reason_code"] == "no_results"


async def test_another_name_for_the_same_thing_is_asked_once_and_then_accepted(
        monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page("Oversized Tee: Blue", "Relaxed Tee: Black", query="t-shirts")
    done = {"action": "done", "element_id": "e1", "match": "exact"}
    state, prompts = await _searched(monkeypatch, "find t-shirts", "t-shirts", page, done, done)
    assert (state.directive or {})["outcome"] == "done"
    assert "names 't-shirts'" in prompts[-1]


async def test_a_name_that_is_not_there_is_not_done_when_the_model_says_similar(
        monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page(*[f"{c} teapot" for c in ("Steel", "Glass", "Clay", "Tin", "Red", "Blue")], query="Florbit teapot")
    state, _ = await _searched(
        monkeypatch, "find the Florbit teapot", "Florbit teapot", page,
        {"action": "done", "element_id": "e1", "match": "exact"},
        {"action": "done", "element_id": "e1", "match": "similar"})
    assert (state.directive or {})["reason_code"] == "no_exact_match"


async def test_the_words_in_the_header_are_never_the_proof(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page("Oversized Tee: Blue", query="t-shirts")
    done = {"action": "done", "element_id": "e0", "match": "exact"}
    state, _ = await _searched(monkeypatch, "find t-shirts", "t-shirts", page, done, done, done, done)
    assert (state.directive or {}).get("outcome") != "done"


async def test_a_found_product_is_done_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page("Wooden Table Lamp", "Desk Light", query="table lamp")
    state, prompts = await _searched(monkeypatch, "find a table lamp", "table lamp", page,
                                     {"action": "done", "element_id": "e1"})
    assert (state.directive or {})["outcome"] == "done" and len(prompts) == 2


async def test_suggestions_under_the_keyboard_are_not_the_results(
        monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page("table lamp", "table lamp for study", query="table lamp", keyboard=True)
    state, _ = await _searched(monkeypatch, "find a table lamp", "table lamp", page,
                               {"action": "done", "element_id": "e1"},
                               {"action": "tap", "element_id": "e1"})
    assert (state.directive or {})["type"] == "ACT_STEP" or "clickable" in str(state.directive)


@pytest.mark.parametrize(("typed", "lost"), [
    ("Zorblax 9000 phone", False), ("zorblax 9000", False), ("phone", True), ("Zorblax phone", True)])
def test_the_words_of_the_request_are_kept_when_typing(typed: str, lost: bool) -> None:
    assert loses_the_words("Find the Zorblax 9000 phone on Flipkart", typed) == lost


def test_a_restatement_keeps_what_is_searched_for() -> None:
    said = "Find the Zorblax 9000 phone on Flipkart"
    assert unfaithful(said, "Search for phones on Flipkart") == "search_words_lost"
    assert unfaithful(said, "Search for Zorblax 9000 phone on Flipkart") is None


def test_guide_does_not_end_on_the_words_in_the_search_box() -> None:
    run = ActionRun(run_id="r", goal="search for Zorblax 9000 on Some Shop", mode="guide",
                    executed=[{"action": "type_text", "label": "Search", "rung": "tree"}])
    assert not results_shown(run, _page("LAVA Bold N4", query="Zorblax 9000"))
    assert results_shown(run, _page("Zorblax 9000 Pro", query="Zorblax 9000"))


def test_the_model_may_say_how_well_it_fits() -> None:
    raw = {"action": "done", "element_id": "e0", "match": "similar"}
    decision, _, err = aa.validate_action_decision(raw, _page("x"), vision_ok=False)
    assert err is None and decision is not None and decision.match == "similar"


async def test_a_search_that_an_intent_opened_is_read_first(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.agent.action_lookups import YOUTUBE
    from tests.agent.test_action_mode import LAUNCHER_PAGE

    scripted(monkeypatch)

    async def ends(*labels: str) -> dict[str, Any]:
        st = await start(new_state(), "Search for old Tamil songs on YouTube", LAUNCHER_PAGE)
        page = _page(*labels, query="old Tamil songs").model_copy(update={"package": YOUTUBE})
        return dict((await result(st, page.model_dump())).directive or {})

    assert (await ends("Old Tamil Songs Jukebox, 1 hour"))["reason_code"] == "intent_done"
    assert (await ends("No results found"))["reason_code"] == "no_results"
    assert (await ends("Shorts"))["steps"][0]["action"] == "wait"


@pytest.mark.parametrize("goal", [
    "Look for a steel bottle on Some Shop and open the first one",
    "Search for rain sounds on Some App, then play the first video"])
def test_a_request_that_goes_past_the_results_is_not_judged_by_them(goal: str) -> None:
    assert goes_past_results(goal) and search_subject(goal) in ("steel bottle", "rain sounds")
    assert not goes_past_results("Find a steel bottle and a lid on Some Shop")


def test_an_app_said_without_a_capital_is_not_searched_for() -> None:
    assert search_subject("find a table lamp on flipkart") == "table lamp"


async def test_results_that_are_only_pictures_are_not_called_done(monkeypatch: pytest.MonkeyPatch) -> None:
    page = _page("Home", "Saved", query="kolam designs")
    done = {"action": "done", "element_id": "e0", "match": "exact"}
    state, _ = await _searched(monkeypatch, "find kolam designs", "kolam designs", page, *[done] * 9)
    assert (state.directive or {})["steps"][0]["action"] == "wait", "they may still load"
    state = await result(state, page.model_dump())
    end = state.directive or {}
    assert (end["outcome"], end["reason_code"]) == ("stopped", "results_not_read")


async def test_a_page_that_is_still_loading_is_not_no_match(monkeypatch: pytest.MonkeyPatch) -> None:
    done = {"action": "done", "element_id": "e1", "match": "similar"}
    state, _ = await _searched(monkeypatch, "find the Zorblax 9000 phone", "Zorblax 9000 phone",
                               _page("Home", "Offers", query="Zorblax 9000 phone"), *[done] * 6)
    assert (state.directive or {})["steps"][0]["action"] == "wait"
    full = _page(*[f"Other phone {c}" for c in "abcdefg"], query="Zorblax 9000 phone")
    assert ((await result(state, full.model_dump())).directive or {})["reason_code"] == "no_exact_match"
