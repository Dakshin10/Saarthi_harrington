"""One rule for "done" in Action and Guide: the screen has to show it."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.action_schemas import ActionDecision, ActionRun
from app.agent.nodes import action_agent as aa
from app.agent.outcome_proof import not_proven, remember_first_look
from app.agent.schemas import Element, ScreenSnapshot
from tests.agent.test_action_mode import CHAT, new_state, result, scripted, start
from tests.agent.test_crowded_pages import _el


def _page(*els: Element, package: str = "com.some.app") -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id="s", package=package, elements=list(els))


def _why(goal: str, page: ScreenSnapshot, proof: str | None = "e0", *, mode: str = "action",
         before: ScreenSnapshot | None = None, **run_fields: Any) -> str | None:
    run = ActionRun(run_id="r", goal=goal, mode=mode, **run_fields)  # type: ignore[arg-type]
    if before is not None:
        remember_first_look(run, before)
    done = ActionDecision.model_validate({"action": "done", "element_id": proof, "say": "x"})
    return not_proven(run, done, page)


BOTH = pytest.mark.parametrize("mode", ["action", "guide"])


@BOTH
def test_done_without_an_element_is_not_accepted(mode: str) -> None:
    page = _page(_el(0, "Your orders"))
    assert _why("show my orders", page, None, mode=mode) is not None
    assert _why("show my orders", page, "e9", mode=mode) is not None
    assert _why("show my orders", page, mode=mode) is None


@BOTH
@pytest.mark.parametrize(("checked", "proven"), [(True, True), (False, False)])
def test_a_switch_has_to_show_what_was_asked(mode: str, checked: bool, proven: bool) -> None:
    page = _page(_el(0, "Bluetooth"), _el(1, role="switch", clickable=True, checked=checked))
    assert (_why("turn on bluetooth", page, mode=mode) is None) == proven


@BOTH
def test_a_button_that_would_finish_the_task_proves_that_it_is_not_finished(mode: str) -> None:
    page = _page(_el(0, "Save", role="button", clickable=True), _el(1, "Dentist, 5:00 PM"))
    assert _why("add an event for the dentist", page, mode=mode) is not None
    assert _why("add an event for the dentist", page, "e1", mode=mode) is None


@BOTH
def test_an_entry_that_was_there_before_is_not_the_result(mode: str) -> None:
    before = _page(_el(0, "6:00 AM"), _el(1, "Alarm"))
    after = _page(_el(0, "6:00 AM"), _el(1, "Alarm"), _el(2, "7:15 AM"))
    goal = "set an alarm for 7:15"
    assert _why(goal, after, "e0", mode=mode, before=before) is not None
    assert _why(goal, after, "e2", mode=mode, before=before) is None
    assert _why("show my alarms", after, "e0", mode=mode, before=before) is None


def test_the_home_screen_does_not_prove_something_in_an_app() -> None:
    home = _page(_el(0, "Rapido"), package="com.sec.android.app.launcher")
    assert _why("show my orders", home, app_package="com.some.app") is not None
    assert _why("close the app", home, app_package="com.some.app") is None


def test_an_element_without_words_proves_nothing() -> None:
    assert _why("show my orders", _page(_el(0))) is not None


def test_a_ride_is_not_done_before_its_prices_are_there() -> None:
    assert _why("book a cab to the airport", _page(_el(0, "Choose a ride"))) is not None
    assert _why("book a cab to the airport", _page(_el(0, "Mini ₹210"))) is None


def test_what_a_page_said_is_kept_only_as_hashes() -> None:
    run = ActionRun(run_id="r", goal="set an alarm")
    remember_first_look(run, _page(_el(0, "Private words")))
    assert "Private" not in run.model_dump_json()


async def test_action_says_that_it_cannot_tell_when_nothing_proves_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e3"},
                       {"action": "done"}, {"action": "done"})
    state = await start(new_state(), "do a strange thing", CHAT)
    state = await result(state, CHAT)
    assert (state.directive["outcome"], state.directive["reason_code"]) == (
        "failed", "done_not_proven")
    assert "done needs the element_id" in prompts[-1]
    assert "done" not in state.directive["speech_text"].lower()


BOOK = _el(0, "Book Auto", role="button", clickable=True)
RIDE = {"action": "tap", "element_id": "e0", "say": "x"}


async def _ride(monkeypatch: pytest.MonkeyPatch, page: ScreenSnapshot, waits: int) -> dict:
    monkeypatch.setattr(aa, "call_action_model", lambda _p: dict(RIDE))
    run = ActionRun(run_id="r", goal="book an auto to the airport",
                    executed=[{"action": "wait", "label": ""}] * waits)
    return (await aa._tree_rung(run, page))["directive"]


async def test_the_last_button_waits_for_the_prices(monkeypatch: pytest.MonkeyPatch) -> None:
    d = await _ride(monkeypatch, _page(BOOK), 0)
    assert [s["action"] for s in d["steps"]] == ["wait"]
    d = await _ride(monkeypatch, _page(BOOK), 4)
    assert (d["outcome"], d["reason_code"]) == ("failed", "no_fares")
    d = await _ride(monkeypatch, _page(BOOK, _el(1, "₹84")), 0)
    assert d["steps"][0]["element_id"] == "e0"  # the safety node hands it to the user


@BOTH
@pytest.mark.parametrize("goal", [
    "Search for compass on Galaxy Store", "Find toor dal on Blinkit", "Show my lists on Letterboxd",
])
def test_on_an_app_is_a_place_and_not_a_switch(mode: str, goal: str) -> None:
    page = _page(_el(0, "Compass"), package="com.sec.android.app.samsungapps")
    assert _why(goal, page, mode=mode) is None


@pytest.mark.parametrize("goal", [
    "turn on wifi calling", "switch wifi calling on", "turn wifi calling on please",
    "keep wifi calling on", "enable wifi calling", "put on wifi calling", "wifi calling on",
])
def test_a_switch_goal_still_needs_its_switch(goal: str) -> None:
    page = _page(_el(0, "Wifi calling"), _el(1, role="switch", clickable=True, checked=False))
    assert _why(goal, page) is not None


@BOTH
def test_terminal_gate_rejects_search_field_without_results(mode: str) -> None:
    page = _page(_el(0, "rain", role="edit_text"), package="com.android.chrome")
    run = ActionRun(run_id="r", goal="Search for rain on Chrome", mode=mode)
    for reason in ("model_done", "results_shown", "recipe_complete", "intent_done"):
        reply = aa._done(run, "done", reason, "en", proof=page)
        assert reply["directive"]["reason_code"] == "done_not_proven"


@BOTH
def test_alarm_needs_time_and_enabled_state_in_one_row(mode: str) -> None:
    run = ActionRun(run_id="r", goal="Set an alarm for 6 am", mode=mode,
                    intent_spec={"kind": "SET_ALARM", "hour": 6, "minutes": 0})
    for value, active, expected in [("6:00 AM", True, True), ("6:00 PM", True, False),
                                    ("6:00 AM", False, False)]:
        page = _page(_el(0, value, clickable_ancestor_id="e2"),
                     _el(1, role="switch", checked=active, clickable_ancestor_id="e2"),
                     _el(2, clickable=True), package="com.android.deskclock")
        assert aa._proved(run, page, "intent_done") is expected


@BOTH
async def test_stopwatch_open_is_not_start(mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    script = scripted(monkeypatch, {"action": "tap", "element_id": "e1"})
    page = _page(_el(0, "Stopwatch"), _el(1, "Start", role="button", clickable=True),
                 _el(2, "00:00.00"), package="com.android.deskclock")
    run = ActionRun(run_id="r", goal="Open the stopwatch in the Clock app", mode=mode)
    result = await aa._next_decision(run, page, {}, first=True)
    assert result["directive"]["reason_code"] == "stopwatch_open"
    assert not script


@BOTH
def test_dnd_state_belongs_to_its_row(mode: str) -> None:
    run = ActionRun(run_id="r", goal="Turn on Do Not Disturb", mode=mode)
    for state, proved in (("On", True), ("Off", False)):
        page = _page(_el(0, clickable=True),
                     _el(1, "Do not disturb", clickable_ancestor_id="e0", checked=False),
                     _el(2, state, clickable_ancestor_id="e0", checked=False),
                     _el(3, "Other", role="switch", checked=True),
                     package="com.android.settings")
        assert aa._proved(run, page, "model_done") is proved


@BOTH
def test_unrelated_switch_on_the_right_page_is_not_proof(mode: str) -> None:
    run = ActionRun(run_id="r", goal="Turn on Bluetooth", mode=mode)
    page = _page(_el(0, "Bluetooth"), _el(1, "Other", role="switch", checked=True),
                 package="com.android.settings")
    assert not aa._proved(run, page, "model_done")


@BOTH
def test_dnd_checkbox_uses_only_the_named_row_and_system_state(mode: str) -> None:
    run = ActionRun(run_id="r", goal="Turn on Do Not Disturb", mode=mode)
    page = _page(_el(0, clickable=True), _el(1, "Do not disturb", clickable_ancestor_id="e0"),
                 _el(2, role="checkbox", checked=False, clickable_ancestor_id="e0"),
                 _el(3, role="checkbox", checked=True), package="com.android.settings")
    page = page.model_copy(update={"dnd_on": False})
    move = aa.setting_next(aa.match_setting(run.goal), page, [])
    assert move.step.element_id == "e0"
    assert not aa._proved(run, page, "setting_done")
    assert not aa._proved(run, page.model_copy(update={"dnd_on": True}), "setting_done")
    page.elements[2].checked = True
    assert aa._proved(run, page.model_copy(update={"dnd_on": True}), "setting_done")


def test_storage_space_in_system_manager_requires_exact_title() -> None:
    from app.agent.action_settings import match_setting, page_verified

    goal = match_setting("Open storage settings")
    assert goal is not None
    pkg = "com.miui.securitycenter"
    assert page_verified(goal, _page(_el(0, "Storage space"), package=pkg))
    assert not page_verified(goal, _page(_el(0, "Storage space", in_list=True), package=pkg))
    assert not page_verified(goal, _page(_el(0, "Storage"), package=pkg))
    assert not page_verified(goal, _page(_el(0, "Storage space"), package="com.example.other"))
