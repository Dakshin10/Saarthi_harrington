"""An icon without a name may be used when its place and its neighbours show what it is."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.icon_evidence import icon_verdict, outcome_seen
from app.agent.nodes import action_agent as aa
from app.agent.schemas import Element, ScreenSnapshot
from tests.agent.test_action_mode import new_state, result, scripted, start
from tests.agent.test_crowded_pages import _el


def _snap(*els: Element, sig: str = "page", **kw: Any) -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id=sig, package="com.some.shop", screen_signature=sig,
                          elements=list(els), **kw)


def _icon(i: int, box: list[float], **kw: Any) -> Element:
    # As on the phone: "checked" is false for everything that cannot be checked.
    return _el(i, **{"clickable": True, "bounds_norm": box, "checked": False, **kw})


MENU = _icon(0, [0.04, 0.07, 0.09, 0.09])
LOGO = _icon(1, [0.42, 0.04, 0.58, 0.11])
SEARCH = _icon(2, [0.69, 0.05, 0.75, 0.10])
CART = _el(3, "14", clickable=True, bounds_norm=[0.90, 0.05, 0.95, 0.10])
TAB = _el(4, "Home", clickable=True, bounds_norm=[0.0, 0.92, 0.2, 0.97])
BANNER = _icon(5, [0.0, 0.21, 1.0, 0.82])
SHOP = _snap(MENU, LOGO, SEARCH, CART, TAB, BANNER)
FIELD = _el(0, "Example words", role="edit_text", clickable=True, bounds_norm=[0.08, 0.49, 0.76, 0.53])
TICK = _icon(1, [0.85, 0.49, 0.92, 0.53], role="image_button")
FORM = _snap(FIELD, TICK, _el(2, "Date", clickable=True, bounds_norm=[0.26, 0.55, 0.35, 0.59]))


@pytest.mark.parametrize(("el", "purpose", "verdict"), [
    (SEARCH, "search", "allow"), (SEARCH, "Search icon", "allow"), (MENU, "menu", "allow"),
    (MENU, "search", None), (LOGO, "search", None), (BANNER, "search", None),
    (SEARCH, "", None), (SEARCH, "buy", None), (SEARCH, "pay with search", None),
    (SEARCH, "send", None), (SEARCH, "save", None),
])
def test_the_place_has_to_fit_the_purpose(el: Element, purpose: str, verdict: str | None) -> None:
    found = icon_verdict(el, purpose, SHOP)
    assert (found.verdict if found else None) == verdict


def test_a_tick_beside_a_filled_field_saves_only_after_a_yes() -> None:
    found = icon_verdict(TICK, "save", FORM)
    assert found is not None and found.verdict == "confirm"
    empty = _snap(FIELD.model_copy(update={"text": None}), TICK)
    assert icon_verdict(TICK, "save", empty) is None


def test_a_switch_without_a_name_is_no_icon() -> None:
    switch = _icon(2, SEARCH.bounds_norm, role="switch")
    assert icon_verdict(switch, "search", _snap(MENU, LOGO, switch)) is None


def test_two_icons_that_fit_equally_well_are_not_guessed_between() -> None:
    twin = _icon(6, [0.79, 0.05, 0.85, 0.10])
    assert icon_verdict(SEARCH, "search", _snap(MENU, SEARCH, twin)) is None


def test_a_named_search_box_goes_before_a_nameless_icon() -> None:
    named = _el(7, "Search", clickable=True, bounds_norm=[0.1, 0.12, 0.9, 0.16])
    assert icon_verdict(SEARCH, "search", _snap(SEARCH, named)) is None


def test_an_icon_beside_a_price_or_a_message_is_never_guessed() -> None:
    pays = _snap(FIELD, TICK, _el(3, "Total ₹499"))
    assert icon_verdict(TICK, "save", pays) is None
    chat = _snap(_el(0, "Message", role="edit_text", bounds_norm=[0.08, 0.49, 0.76, 0.53]), TICK)
    assert icon_verdict(TICK, "save", chat) is None


@pytest.mark.parametrize(("purpose", "after", "seen"), [
    ("search", _snap(FIELD, sig="b"), True), ("search", _snap(TAB, sig="b"), False),
    ("menu", _snap(TAB, sig="b"), True), ("menu", SHOP, False)])
def test_what_the_icon_should_have_done(purpose: str, after: ScreenSnapshot, seen: bool) -> None:
    assert outcome_seen(purpose, "page", after) == seen


TAP = {"action": "tap", "element_id": "e2", "target_description": "search icon", "say": "Opening search"}


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_the_search_icon_is_used_in_both_modes(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    scripted(monkeypatch, TAP)
    state = await start(new_state(), "find t-shirts", SHOP.model_dump(), mode=mode)
    step = state.directive or {}
    assert step["type"] == "ACT_STEP" and step["steps"][0]["element_id"] == "e2"
    if mode == "guide":
        assert "\"" not in step["speech_text"]  # no word is there to be read


async def test_save_without_a_name_is_asked_first(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e1", "target_description": "save"})
    state = await start(new_state(), "write down the example words", FORM.model_dump())
    assert (state.directive or {})["type"] == "CONFIRM_ACTION"


async def test_an_icon_that_did_something_else_is_not_pressed_again(
        monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, TAP, {"action": "back"}, TAP, TAP)
    state = await start(new_state(), "find t-shirts", SHOP.model_dump())
    wrong = _snap(_el(0, "Wishlist"), sig="wish")
    state = await result(state, wrong.model_dump())
    assert "was not search" in prompts[-1]
    state = await result(state, SHOP.model_dump())
    assert (state.directive or {}).get("steps", [{}])[0].get("element_id") != "e2"


def test_without_a_purpose_the_old_rule_stands() -> None:
    raw = {"action": "tap", "element_id": "e2"}
    decision, _, err = aa.validate_action_decision(raw, SHOP, vision_ok=False)
    assert decision is None and "no label" in str(err)
