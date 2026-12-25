"""Guide mode on action mode's loop: the same decisions, but the user does every step herself."""

from __future__ import annotations

import time
from typing import Any

import pytest

from app.agent import guide_wording
from app.agent.action_schemas import ActionRun, ActionStartMsg, ActStepMsg
from app.agent.nodes import action_agent as aa
from app.agent.schemas import ElementRole
from app.agent.state import SessionState
from tests.agent.test_action_mode import (
    CHAT,
    INTERNET_OFF,
    INTERNET_ON,
    LAUNCHER,
    el,
    new_state,
    result,
    screen,
    scripted,
    start,
)

LANGUAGES = ("en", "ta", "ta_mixed", "hi", "kn", "te", "ml")


def bluetooth(on: bool) -> dict[str, Any]:
    return screen(
        f"bt_{on}", "com.android.settings",
        el("e0", "Bluetooth", role=ElementRole.text, clickable=False),
        el("e1", "On" if on else "Off", role=ElementRole.switch, checked=on),
    )


def page(n: int) -> dict[str, Any]:
    return screen(f"page_{n}", "com.example.app", el("e0", f"Item {n}"))


async def guide(goal: str, snap: dict[str, Any] = LAUNCHER, **kw: Any) -> SessionState:
    return await start(new_state(**kw), goal, snap, mode="guide")


async def wrong_tap(state: SessionState, snap: dict[str, Any]) -> SessionState:
    return await result(state, snap, outcome="INVALID", executed=0,
                        reason_code="user_tapped_other")


def directive(state: SessionState) -> dict[str, Any]:
    assert state.directive is not None
    return state.directive


def test_an_old_phone_starts_an_action_run() -> None:
    assert ActionStartMsg(seq=1, goal="x").mode == "action"
    assert ActionRun(run_id="r", goal="x").mode == "action"


async def test_bluetooth_is_asked_for_and_finished_on_the_switch_itself() -> None:
    state = await guide("Turn on Bluetooth")
    assert directive(state)["steps"][0]["action"] == "open_intent"
    state = await result(state, bluetooth(False))
    assert directive(state)["speech_text"] == "Tap Bluetooth."
    assert directive(state)["steps"][0]["element_id"] == "e1"
    state = await result(state, bluetooth(True))
    assert directive(state)["outcome"] == "done"


async def test_a_switch_that_did_not_change_is_asked_for_again_and_never_called_done() -> None:
    state = await result(await guide("Turn on Bluetooth"), bluetooth(False))
    asked = []
    for _ in range(4):
        state = await result(state, bluetooth(False))
        assert directive(state)["type"] == "ACT_STEP"
        asked.append(directive(state)["steps"][0]["action"])
    assert asked == ["wait", "wait", "tap", "wait"]


@pytest.mark.parametrize(("goal", "package"), [
    ("Set an alarm for 6 am", "com.google.android.deskclock"),
    ("Set a timer for 10 minutes", "com.google.android.deskclock"),
    ("Add dentist to my calendar on 20 December at 5 pm", "com.google.android.calendar"),
    ('Send "hello" to Ravi on WhatsApp', "com.whatsapp"),
    ("Call 9876543210", "com.google.android.dialer"),
    ("Search for old songs on YouTube", "com.google.android.youtube"),
])
async def test_the_task_is_never_done_for_her_the_app_is_opened(goal: str, package: str) -> None:
    step = directive(await guide(goal))["steps"][0]
    assert (step["action"], step["package"]) == ("open_app", package)


async def test_one_step_per_command(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e0", "say": "Turning it on",
                           "then": [{"action": "scroll_down"}]})
    state = await guide("do a strange thing", page(1))
    assert len(directive(state)["steps"]) == 1
    assert directive(state)["speech_text"] == "Tap Item 1.", "never the model's own sentence"


async def test_the_words_to_type_are_never_shortened(monkeypatch: pytest.MonkeyPatch) -> None:
    words = " ".join(f"word{n}" for n in range(30))
    note = screen("note", "com.example.app", el("e0", "Note", role=ElementRole.edit_text))
    scripted(monkeypatch, {"action": "type_text", "element_id": "e0", "text": words})
    assert words in directive(await guide("do a strange thing", note))["speech_text"]


async def test_wrong_taps_never_end_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e0"}] * 20)
    state = await guide("do a strange thing", page(1))
    for _ in range(8):
        state = await wrong_tap(state, page(1))
        assert directive(state)["type"] == "ACT_STEP"
    assert state.action_run is not None
    assert state.action_run["executed"] == []
    assert state.action_run["step_count"] == 0


async def test_waiting_for_the_user_is_not_counted_as_run_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [10_000.0]
    monkeypatch.setattr(time, "time", lambda: now[0])
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e0"}] * 4)
    state = await guide("do a strange thing", page(1))
    now[0] += 3_000
    state = await result(state, page(2))
    assert directive(state)["type"] == "ACT_STEP"


async def test_action_mode_still_stops_after_its_wall_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [10_000.0]
    monkeypatch.setattr(time, "time", lambda: now[0])
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e0"}] * 4)
    state = await start(new_state(), "do a strange thing", page(1))
    now[0] += 3_000
    assert directive(await result(state, page(2)))["reason_code"] == "wall_clock"


async def test_twenty_five_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e0"}] * 40)
    state = await guide("do a strange thing", page(0))
    for n in range(1, 25):
        state = await result(state, page(n))
        assert directive(state)["type"] == "ACT_STEP", n
    assert directive(await result(state, page(25)))["reason_code"] == "step_budget"


async def test_the_model_cannot_wait_for_ever(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "wait"}] * 40)
    state = await guide("do a strange thing", page(0))
    for _ in range(10):
        if directive(state)["type"] == "ACTION_DONE":
            break
        state = await result(state, page(0))
    assert directive(state)["outcome"] == "failed"


async def test_send_is_ringed_with_a_warning_and_no_card(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e1", "risk": "medium"})
    d = directive(await guide("press the send button", CHAT))
    assert d["type"] == "ACT_STEP"
    assert d["warning"] is True
    assert d["requires_confirm"] is False
    assert "Send" in d["speech_text"] and "check" in d["speech_text"].lower()
    ActStepMsg.model_validate({**d, "type": "action_step", "seq": 1})


async def test_action_mode_still_asks_before_send(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e1", "risk": "medium"})
    state = await start(new_state(), "press the send button", CHAT)
    assert directive(state)["type"] == "CONFIRM_ACTION"


async def test_payment_screens_and_passwords_are_still_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pay = screen("pay", "com.example.shop", el("e0", "Pay ₹500"), el("e1", "Next"))
    scripted(monkeypatch, {"action": "tap", "element_id": "e1"})
    assert directive(await guide("go on with this", pay))["outcome"] == "refused"
    login = screen("login", "com.example.shop", el("e0", "Password", role=ElementRole.edit_text))
    scripted(monkeypatch, {"action": "type_text", "element_id": "e0", "text": "abc"})
    assert directive(await guide("go on with this", login))["outcome"] == "refused"
    assert directive(await guide("send money to Ravi"))["outcome"] == "refused"


async def test_done_needs_proof_on_the_screen(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, {"action": "done"}, {"action": "done", "element_id": "nope"})
    d = directive(await guide("do a strange thing", page(1)))
    assert d["outcome"] == "failed"
    assert len(prompts) == 2
    scripted(monkeypatch, {"action": "done", "element_id": "e0"})
    assert directive(await guide("do a strange thing", page(1)))["outcome"] == "done"


async def test_the_model_cannot_call_a_switch_done_that_shows_the_opposite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    off = screen("nfc", "com.android.settings", el("e0", "Eye comfort shield",
                 role=ElementRole.switch, checked=False))
    scripted(monkeypatch, {"action": "done", "element_id": "e0"},
             {"action": "tap", "element_id": "e0"})
    assert directive(await guide("turn on eye comfort shield", off))["type"] == "ACT_STEP"


async def test_a_label_does_not_prove_that_its_switch_is_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    label = el("e0", "Eye comfort shield", role=ElementRole.text, clickable=False)
    answers = [{"action": "done", "element_id": "e0"}] * 2
    for switch in ([], [el("e1", "", role=ElementRole.switch, checked=False)]):
        scripted(monkeypatch, *answers)
        d = directive(await guide("turn on eye comfort shield",
                                  screen("p", "com.android.settings", label, *switch)))
        assert (d["outcome"], d["reason_code"]) == ("failed", "done_not_proven")
    scripted(monkeypatch, *answers)
    lit = screen("p", "com.android.settings", label, el("e1", "", role=ElementRole.switch,
                                                      checked=True))
    assert directive(await guide("turn on eye comfort shield", lit))["outcome"] == "done"


async def test_a_risky_text_step_still_says_what_to_type(monkeypatch: pytest.MonkeyPatch) -> None:
    note = screen("note", "com.example.app", el("e0", "Note", role=ElementRole.edit_text))
    scripted(monkeypatch, {"action": "type_text", "element_id": "e0", "text": "buy milk",
                           "risk": "medium"})
    assert "buy milk" in directive(await guide("do a strange thing", note))["speech_text"]


async def test_steps_the_phone_can_never_show_end_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e0"}] * 20)
    state = await guide("do a strange thing", page(0))
    for n in range(1, 7):
        state = await result(state, page(n), outcome="INVALID", executed=0,
                             reason_code="target_not_found")
    assert directive(state)["outcome"] == "failed"


async def test_a_sum_starts_again_after_a_wrong_key_and_is_never_called_done() -> None:
    keys = [el(f"e{i}", t) for i, t in enumerate(["C", "2", "5", "+", "="])]
    calc = screen("calc", "com.google.android.calculator", *keys)
    state = await result(await guide("work out 25 + 2"), calc)
    said = [directive(state)["steps"][0]["label"]]
    state = await result(state, calc)
    said.append(directive(state)["steps"][0]["label"])
    state = await wrong_tap(state, calc)
    for _ in range(6):
        said.append(directive(state)["steps"][0]["label"])
        state = await result(state, calc)
    assert said == ["C", "2", "C", "2", "5", "+", "2", "="]
    assert directive(state)["reason_code"] == "sum_not_checked"
    assert directive(state)["outcome"] != "done"


async def test_wifi_recipe_guides_without_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch)
    state = await result(await guide("Turn on Wi-Fi"), INTERNET_OFF)
    assert directive(state)["speech_text"].startswith("Tap ")
    assert directive(await result(state, INTERNET_ON))["outcome"] == "done"
    assert prompts == []


async def test_the_model_is_told_that_the_user_does_the_step(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e0"})
    await guide("do a strange thing", page(1))
    assert "the user does every step" in prompts[0]
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e0"})
    await start(new_state(), "do a strange thing", page(1))
    assert "the user does every step" not in prompts[0]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_line_exists_in_every_language(language: str) -> None:
    for code, table in guide_wording.TEXT.items():
        assert table[language].strip(), code
        assert ("{x}" in table["en"]) == ("{x}" in table[language]), code
    if language not in ("en", "ta_mixed"):
        assert guide_wording.TEXT["tap"][language] != guide_wording.TEXT["tap"]["en"]


async def test_a_switch_without_a_label_is_called_by_its_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e1"},
             {"action": "tap", "element_id": "e2"})
    snap = screen("p", "com.example.app",
                  el("e0", "Night Light", role=ElementRole.text, clickable=False),
                  el("e1", "", role=ElementRole.switch, checked=False),
                  el("e2", "Navigate up"))
    for e, top in zip(snap["elements"], (0.2, 0.2, 0.02), strict=True):
        e["bounds_norm"] = [0.1, top, 0.9, top + 0.08]
    state = await guide("do a strange thing", snap)
    assert directive(state)["speech_text"] == "Tap Night Light."
    state = await wrong_tap(state, snap)
    assert directive(state)["speech_text"] == "Go back one page."


async def test_failure_does_not_offer_to_guide_instead(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, None, None)
    d = directive(await guide("do a strange thing", page(1)))
    assert d["outcome"] == "failed"
    assert "guide you instead" not in d["speech_text"]


async def test_action_wording_is_unchanged() -> None:
    state = await result(await start(new_state(), "Turn on Bluetooth", LAUNCHER), bluetooth(False))
    assert directive(state)["speech_text"] == "Turning on Bluetooth."
    assert aa.get_settings().action_step_budget == 12
