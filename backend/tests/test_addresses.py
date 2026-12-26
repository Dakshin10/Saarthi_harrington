"""Postal addresses: recognised, hidden from the model, and never chosen without a yes.

Every address, name and number here is invented.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.agent.action_prompt import build_prompt
from app.agent.action_schemas import ActionRun
from app.agent.schemas import ScreenSnapshot
from app.agent.prompts.sanitization import format_compact_elements
from app.core.debug_trace import clean
from app.safety.addresses import (
    address_choice,
    is_address_page,
    is_one_of,
    mask_address,
    places_named,
)
from tests.agent.test_action_mode import new_state, result, scripted, start
from tests.agent.test_crowded_pages import _el

CASES: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "address_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("raw", "shown"), CASES["masked"])
def test_an_address_is_hidden(raw: str, shown: str) -> None:
    assert mask_address(raw) == shown


@pytest.mark.parametrize("raw", CASES["kept"])
def test_other_words_are_kept(raw: str) -> None:
    assert mask_address(raw) == raw


@pytest.mark.parametrize(("raw", "goal", "shown"), CASES["with_a_goal"])
def test_the_place_that_was_asked_for_is_kept(raw: str, goal: str, shown: str) -> None:
    assert mask_address(raw, goal) == shown


@pytest.mark.parametrize(("page", "shown"), CASES["places_said_twice"])
def test_the_place_of_the_phone_is_hidden_wherever_it_stands(page: list[str], shown: list[str]) -> None:
    places = places_named(page)
    assert ["[address]" if is_one_of(t, places) else mask_address(t) for t in page] == shown
    els = [_el(i, t) for i, t in enumerate(page)]
    assert "Sample Estate" not in format_compact_elements(els) or not places


@pytest.mark.parametrize("page", CASES["choosers"])
def test_a_page_that_asks_for_an_address(page: list[str]) -> None:
    assert is_address_page(page)


@pytest.mark.parametrize("page", CASES["not_choosers"])
def test_a_page_that_only_shows_one(page: list[str]) -> None:
    assert not is_address_page(page)


def _chooser() -> ScreenSnapshot:
    row = {"clickable": True, "bounds_norm": [0.03, 0.73, 0.97, 0.80]}
    inside = {"clickable_ancestor_id": "e1", "bounds_norm": [0.03, 0.73, 0.97, 0.80]}
    return ScreenSnapshot(snapshot_id="s", package="com.some.food", screen_signature="chooser", elements=[
        _el(0, "Select a saved address", bounds_norm=[0.04, 0.69, 0.84, 0.71]),
        _el(1, **row), _el(2, "temp", **inside),
        _el(3, "14/1, Example Colony, Sample Post, Test Housing Unit", **inside),
        _el(4, "Search location manually", clickable=True, bounds_norm=[0.03, 0.91, 0.97, 0.96]),
        _el(5, "Close", clickable=True, role="image_button", bounds_norm=[0.9, 0.6, 0.97, 0.64]),
        _el(6, "Offers", clickable=True, bounds_norm=[0.0, 0.2, 1.0, 0.3])])


def test_a_saved_address_is_known_by_its_row_not_by_its_name() -> None:
    page = [e.model_dump() for e in _chooser().elements]
    assert address_choice("e1", "temp", page) and address_choice("e2", "temp", page)
    assert address_choice("e4", "Search location manually", page)
    assert not address_choice("e5", "Close", page) and not address_choice("e6", "Offers", page)


@pytest.mark.parametrize("label", CASES["choosing_buttons"])
def test_buttons_that_choose_an_address(label: str) -> None:
    assert address_choice("e0", label, [_el(0, label, clickable=True, checked=False).model_dump()])


def test_a_switch_for_location_in_the_settings_is_not_a_delivery_address() -> None:
    label = "Use device location"
    assert not address_choice("e0", label, [_el(0, label, role="switch", checked=False).model_dump()])


def test_the_address_in_a_header_is_only_shown() -> None:
    page = [_el(0, "Home, 12 Example Street, Sample Nagar", clickable=True).model_dump(),
            _el(1, "Offers for you").model_dump()]
    assert not address_choice("e0", "Home", page)


async def test_action_asks_before_it_chooses_an_address(monkeypatch: pytest.MonkeyPatch) -> None:
    tap = {"action": "tap", "element_id": "e2", "say": "Selecting your address"}
    prompts = scripted(monkeypatch, tap, tap)
    state = await start(new_state(), "find masala dosa", _chooser().model_dump())
    step = state.directive or {}
    assert "belongs to the user" in prompts[1]
    assert step["type"] == "CONFIRM_ACTION" and step["reason"] == "address_choice"
    assert "address" in step["speech_text"]
    stopped = await result(state, _chooser().model_dump(), outcome="REFUSED", executed=0, confirm="denied")
    assert (stopped.directive or {})["outcome"] == "stopped"


async def test_action_may_close_the_sheet_instead(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e2"}, {"action": "tap", "element_id": "e5"})
    state = await start(new_state(), "find masala dosa", _chooser().model_dump())
    assert (state.directive or {})["type"] == "ACT_STEP"
    assert (state.directive or {})["steps"][0]["element_id"] == "e5"


async def test_guide_leaves_the_choice_to_the_user(monkeypatch: pytest.MonkeyPatch) -> None:
    tap = {"action": "tap", "element_id": "e2"}
    scripted(monkeypatch, tap, tap)
    state = await start(new_state(), "find masala dosa", _chooser().model_dump(), mode="guide")
    step = state.directive or {}
    assert step["warning"] is True and "address" in step["speech_text"]
    assert "temp" not in step["speech_text"]


def test_no_part_of_an_address_is_in_the_prompt() -> None:
    page = _chooser()
    run = ActionRun(run_id="r", goal="find masala dosa", executed=[
        {"action": "tap", "label": "Address Name is Home, Address Description is 14/1, Example Colony",
         "rung": "tree"}])
    prompt = build_prompt(run, page, None)
    assert "Example Colony" not in prompt and "14/1" not in prompt and "[address]" in prompt


def test_no_address_is_in_a_trace() -> None:
    kept = json.dumps(clean({"body": {"screen": {"elements": [
        {"text": "14/1, Example Colony, Sample Post", "desc": "Call 98765 43210"}]},
        "prompt": "e1|text|14/1, Example Colony, Sample Post|C|[0,0,1,1]\ne2|text|Offers|-|[0,0,1,1]"}}))
    assert "Example Colony" not in kept and "43210" not in kept and "e2|text|Offers" in kept


async def test_the_sheet_is_closed_once_before_the_user_is_asked_for_an_address(
        monkeypatch: pytest.MonkeyPatch) -> None:
    ask = {"action": "ask_user", "say": "Which delivery address should I use?"}
    prompts = scripted(monkeypatch, ask, {"action": "back"}, ask)
    state = await start(new_state(), "find masala dosa", _chooser().model_dump())
    assert "belongs to the user" in prompts[1]
    assert (state.directive or {})["steps"][0]["action"] == "back"
    state = await result(state, _chooser().model_dump())
    assert (state.directive or {})["outcome"] == "ask_user", "it came back: now the user is asked"


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_an_app_that_insists_on_an_address_ends_with_the_users_choice(
        monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    prompts = scripted(monkeypatch, *[{"action": "back"}] * 5)
    state = await start(new_state(), "find masala dosa", _chooser().model_dump(), mode=mode)
    state = await result(state, _chooser().model_dump())
    state = await result(state, _chooser().model_dump())
    end = state.directive or {}
    assert (end["outcome"], end["reason_code"]) == ("ask_user", "choose_address")
    assert "choose the right one yourself" in end["speech_text"] and len(prompts) == 2
