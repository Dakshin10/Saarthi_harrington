"""Steps without an effect, greyed-out settings, unreadable pages: another way, or the real reason."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.action_dead_ends import hides_its_page, nothing_to_read
from app.agent.action_schemas import ActionRun
from app.agent.nodes import action_agent as aa
from app.agent.prompts.sanitization import format_compact_element_line
from app.agent.schemas import Element, ScreenSnapshot
from tests.agent.test_action_mode import new_state, result, scripted, start
from tests.agent.test_crowded_pages import _el


def _full(*els: Element, package: str = "com.some.app") -> dict[str, Any]:
    rows = [_el(50 + i, f"Row {i}", bounds_norm=[0.0, i / 10, 1.0, (i + 1) / 10]) for i in range(10)]
    return ScreenSnapshot(snapshot_id="s", package=package, elements=[*els, *rows]).model_dump()


GO = _el(0, "Go", clickable=True)
TAP = {"action": "tap", "element_id": "e0", "say": "x"}
BACK = {"action": "back", "say": "x"}


async def test_a_step_without_effect_is_told_and_then_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, TAP, TAP, TAP, BACK)
    state = await start(new_state(), "do a strange thing", _full(GO))
    assert "did not work" not in prompts[0]
    state = await result(state, _full(GO))
    assert "did not work on this page, so choose another way: ['tap:Go']" in prompts[1]
    run = ActionRun.model_validate(state.action_run)
    run.signatures = run.signatures[-1:]  # the loop check has its own test
    state = state.model_copy(update={"action_run": run.model_dump()})
    state = await result(state, _full(GO))
    assert "was tried here" in prompts[3]
    assert state.directive["steps"][0]["action"] == "back"


async def test_a_step_that_changed_the_page_is_not_held_against_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, TAP, BACK)
    state = await start(new_state(), "do a strange thing", _full(GO))
    await result(state, _full(GO, _el(1, "Something new", clickable=True)))
    assert "did not work" not in prompts[-1]


async def test_a_page_that_is_still_empty_is_looked_at_again_without_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, TAP, BACK)
    empty = ScreenSnapshot(snapshot_id="s", package="com.some.app", elements=[]).model_dump()
    state = await start(new_state(), "do a strange thing", _full(GO))
    for _ in range(2):
        state = await result(state, empty)
        assert state.directive["steps"][0]["action"] == "wait"
    assert len(prompts) == 1
    await result(state, empty)
    assert len(prompts) == 2, "after two looks the model decides"


@pytest.mark.parametrize("goal", ["turn on dark mode", "turn on bluetooth"])
@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_a_greyed_out_setting_is_named(goal: str, mode: str) -> None:
    page = ScreenSnapshot(snapshot_id="s", package="com.android.settings", elements=[
        _el(0, "Light", clickable=True, disabled=True), _el(1, "Dark", clickable=True, disabled=True),
        _el(2, "Bluetooth", clickable_ancestor_id="e3"),
        _el(3, "Off", role="switch", clickable=True, checked=False,
                                 disabled=True)])
    run = ActionRun(run_id="r", goal=goal, mode=mode,  # type: ignore[arg-type]
                    executed=[{"action": "open_intent", "label": ""}])
    found = aa._setting_rung(run, page, first=False)
    assert found is not None
    d = found["directive"]
    assert (d["outcome"], d["reason_code"]) == ("failed", "setting_locked")
    assert "Power saving" in d["speech_text"]


def test_disabled_switch_without_a_row_does_not_prove_bluetooth_is_locked() -> None:
    page = ScreenSnapshot(snapshot_id="s", package="com.android.settings", elements=[
        _el(0, "Light"), _el(1, "Bluetooth"),
        _el(2, "Off", role="switch", clickable=True, checked=False, disabled=True)])
    run = ActionRun(run_id="r", goal="turn on bluetooth", mode="guide",
                    executed=[{"action": "open_intent", "label": ""}])
    found = aa._setting_rung(run, page, first=False)
    assert found is not None
    assert [step["action"] for step in found["directive"]["steps"]] == ["wait"]


def test_the_model_sees_what_is_greyed_out() -> None:
    assert "|Cx|" in format_compact_element_line(_el(0, "Next", clickable=True, disabled=True))
    assert "|C|" in format_compact_element_line(_el(0, "Next", clickable=True))


async def test_an_app_that_does_not_open_is_named() -> None:
    run = ActionRun(run_id="r", goal="open maps", pending_steps=[{"label": "Maps"}])
    d = aa._phone_refused(run, "open_app_failed")["directive"]
    assert (d["outcome"], d["speech_text"]) == ("failed", "Maps did not open, so I stopped here.")


def test_a_page_with_half_of_it_unread() -> None:
    def page(*els: Element, **kw: Any) -> ScreenSnapshot:
        return ScreenSnapshot(**{"snapshot_id": "s", "package": "com.some.app",
                                 "elements": list(els), **kw})

    top = _el(0, "Offers", bounds_norm=[0.0, 0.05, 1.0, 0.2])
    tabs = _el(1, "Home", bounds_norm=[0.0, 0.9, 1.0, 0.95])
    middle = _el(2, "Pizza", bounds_norm=[0.0, 0.45, 1.0, 0.6])
    assert hides_its_page(page(top, tabs))
    assert not hides_its_page(page(top, middle, tabs))
    assert not hides_its_page(page(top, tabs, package="com.android.settings"))
    assert nothing_to_read(page(_el(3)))
    assert not nothing_to_read(page(package="com.sec.android.app.launcher"))


async def test_a_user_who_cannot_do_the_step_gets_another_one(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, TAP, TAP, BACK)
    state = await start(new_state(), "do a strange thing", _full(GO), mode="guide")
    for _ in range(1):
        state = await result(state, _full(GO), outcome="INVALID", executed=0,
                             reason_code="user_stuck")
    assert "['tap:Go']" in prompts[1] and "was tried here" in prompts[2]
    assert state.directive["steps"][0]["action"] == "back"


async def test_other_words_in_the_field_are_no_fault_of_the_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted(monkeypatch, *[TAP] * 6)
    state = await start(new_state(), "do a strange thing", _full(GO), mode="guide")
    for _ in range(4):
        state = await result(state, _full(GO), outcome="INVALID", executed=0,
                             reason_code="typed_other")
    assert state.directive["type"] == "ACT_STEP"


@pytest.mark.parametrize(("label", "blamed"), [("Add one", True), ("+", False)])
async def test_only_a_press_that_changed_nothing_at_all_is_held_against_it(
    monkeypatch: pytest.MonkeyPatch, label: str, blamed: bool,
) -> None:
    button = _el(0, label, clickable=True)
    prompts = scripted(monkeypatch, TAP, TAP, BACK)
    state = await start(new_state(), "do a strange thing", _full(button, _el(1, "2")))
    await result(state, _full(button, _el(1, "2")))
    assert ("did not work" in prompts[-1]) == blamed


async def test_a_counter_that_goes_up_is_progress_and_not_a_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    button = _el(0, "Add one", clickable=True)
    prompts = scripted(monkeypatch, *[TAP] * 20)
    state = await start(new_state(), "do a strange thing", _full(button, _el(1, "1")))
    for count in range(2, 7):
        state = await result(state, _full(button, _el(1, str(count))))
        assert state.directive["type"] == "ACT_STEP"
        assert "did not work" not in prompts[-1]
    for count in range(7, 20):
        if state.directive["type"] == "ACT_STEP":
            state = await result(state, _full(button, _el(1, str(count))))
    assert state.directive["reason_code"] == "loop_detected", "but not without an end"


LOST = {"action": "tap", "element_id": None, "target_description": "search button", "say": "x"}


async def test_a_page_that_was_read_early_is_read_again_before_giving_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted(monkeypatch, {"action": "open_app", "package": "com.some.app", "say": "x"}, LOST, TAP)
    state = await start(new_state(), "find a film", _full(GO, package="com.other.app"))
    tabs = ScreenSnapshot(snapshot_id="s", package="com.some.app", elements=[_el(5, "Films")]).model_dump()
    state = await result(state, tabs)
    assert [s["action"] for s in state.directive["steps"]] == ["wait"]
    state = await result(state, _full(GO))
    assert state.directive["steps"][0]["element_id"] == "e0"


async def test_words_that_did_not_arrive_are_planned_again(monkeypatch: pytest.MonkeyPatch) -> None:
    field = _el(0, "Where to?", role="edit_text", clickable=True)
    typing = {"action": "type_text", "element_id": "e0", "text": "Ooty", "say": "x"}
    prompts = scripted(monkeypatch, typing, BACK)
    state = await start(new_state(), "do a strange thing", _full(field))
    state = await result(state, _full(field), outcome="REFUSED", executed=0,
                         reason_code="type_not_confirmed")
    assert "'type_text:Where to?'" in prompts[-1]
    assert state.directive["steps"][0]["action"] == "back"


async def test_a_password_field_still_ends_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    field = _el(0, "Name", role="edit_text", clickable=True)
    scripted(monkeypatch, {"action": "type_text", "element_id": "e0", "text": "Ooty", "say": "x"})
    state = await start(new_state(), "do a strange thing", _full(field))
    state = await result(state, _full(field), outcome="REFUSED", executed=0,
                         reason_code="type_password_field")
    assert state.directive["type"] == "ACTION_DONE" and state.directive["outcome"] != "done"


async def test_no_answer_from_the_model_is_not_blamed_on_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, None, None, None)
    bare = ScreenSnapshot(snapshot_id="s", package="com.some.app", elements=[GO]).model_dump()
    state = await start(new_state(), "do a strange thing", bare)
    assert state.directive["reason_code"] == "model_unavailable"
    assert "online helper" not in state.directive["speech_text"]
    assert "name the app" in state.directive["speech_text"]
