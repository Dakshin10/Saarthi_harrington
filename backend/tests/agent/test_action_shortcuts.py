"""Action mode: settings switches, alarms, dialer and searches, all without a model call, and the
rules that keep the model from pressing a switch twice or asking needless questions.

Each case here failed on a real phone (2026-12-19, 20-task run).
"""
from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from app.agent.action_apps import named_app_for, only_opens
from app.agent.action_calculator import match_sum
from app.agent.action_intents import match_alarm, match_intent, parse_time
from app.agent.action_lookups import (
    CHROME,
    MAPS,
    PLAY_STORE,
    YOUTUBE,
    match_dial,
    match_search,
)
from app.agent.action_messages import msg
from app.agent.action_settings import match_setting
from app.agent.action_text_size import match_text_size
from app.agent.action_wording import setting_sentence, step_sentence
from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot
from tests.agent.test_action_mode import new_state, no_model, result, scripted, start

__all__ = ["no_model"]  # the fixture

TODAY = date(2026, 12, 19)
SETTINGS = "com.android.settings"


def at(el_id: str, text: str | None, role: ElementRole, box: tuple[float, float, float, float],
       *, checked: bool | None = None, clickable: bool = False, desc: str | None = None,
       ancestor: str | None = None) -> Element:
    return Element(id=el_id, role=role, text=text, desc=desc, clickable=clickable, checked=checked,
                   clickable_ancestor_id=ancestor, visible=True, region=ScreenRegion.middle_center,
                   bounds_norm=list(box))


def snap(sig: str, package: str, *els: Element) -> dict[str, Any]:
    return ScreenSnapshot(snapshot_id=f"s_{sig}", package=package, screen_signature=sig,
                          elements=list(els)).model_dump()


HOME = snap("home", "com.sec.android.app.launcher",
            at("e0", "Phone", ElementRole.button, (0.1, 0.8, 0.2, 0.9), clickable=True))


def bar_page(title: str, on: bool, sig: str = "bar") -> dict[str, Any]:
    """Samsung's page: an unclickable On/Off switch inside a clickable row."""
    state = "On" if on else "Off"
    return snap(
        sig, SETTINGS,
        at("e0", title, ElementRole.text, (0.15, 0.06, 0.5, 0.09)),
        at("e1", None, ElementRole.link_or_row, (0.02, 0.11, 0.98, 0.17), clickable=True,
           desc=title),
        at("e2", state, ElementRole.text, (0.07, 0.12, 0.75, 0.15), ancestor="e1"),
        at("e3", state, ElementRole.switch, (0.84, 0.13, 0.92, 0.15), checked=on, ancestor="e1"),
        at("e4", "Sleeping", ElementRole.switch, (0.81, 0.35, 0.92, 0.45), checked=False,
           clickable=True),
    )


def radio_page(dark: bool) -> dict[str, Any]:
    return snap(
        f"display_{dark}", SETTINGS,
        at("e0", "Light", ElementRole.text, (0.04, 0.33, 0.49, 0.36)),
        at("e1", None, ElementRole.button, (0.23, 0.36, 0.31, 0.40), checked=not dark),
        at("e2", "Dark", ElementRole.text, (0.51, 0.33, 0.96, 0.36)),
        at("e3", None, ElementRole.button, (0.69, 0.36, 0.77, 0.40), checked=dark),
        at("e4", "Adaptive brightness", ElementRole.switch, (0.84, 0.6, 0.92, 0.65), checked=True,
           clickable=True),
    )


def step(state: Any) -> dict[str, Any]:
    d = state.directive or {}
    assert d["type"] == "ACT_STEP", d
    return dict(d["steps"][0])


# --- settings: what is understood -------------------------------------------------------------


@pytest.mark.parametrize(("goal", "name", "direction"), [
    ("Turn on Bluetooth", "Bluetooth", "on"),
    ("Turn the Wi-Fi off", "Wi-Fi", "off"),
    ("please switch off wifi on my phone", "Wi-Fi", "off"),
    ("Turn off dark mode", "Dark mode", "off"),
    ("Turn off auto rotate", "Auto rotate", "off"),
    ("Turn on location", "Location", "on"),
    ("Turn on do not disturb", "Do not disturb", "on"),
    ("वाई-फ़ाई चालू करो", "Wi-Fi", "on"),
    ("ब्लूटूथ बंद करो", "Bluetooth", "off"),
    ("டார்க் மோட் ஆன் செய்", "Dark mode", "on"),
    ("Show how much storage is free on my phone", "Storage", None),
    ("open bluetooth settings", "Bluetooth", None),
    ("Is the Bluetooth there", "Bluetooth", None),
])
def test_setting_goals(goal: str, name: str, direction: str | None) -> None:
    match = match_setting(goal)
    assert match is not None and (match.topic.name, match.direction) == (name, direction)


@pytest.mark.parametrize("goal", [
    "Turn on Bluetooth and connect my speaker", "Turn off location for Swiggy",
    "Turn off wifi and bluetooth", "Turn on wifi calling", "turn on dark mode in WhatsApp",
    "is bluetooth on", "Why is my wifi off", "Turn off WhatsApp notifications", "Open WhatsApp",
])
def test_goals_not_fully_understood_are_left_to_the_model(goal: str) -> None:
    assert match_setting(goal) is None


# --- settings: the run ------------------------------------------------------------------------


async def test_switch_is_pressed_once_and_waited_for(no_model: list[str]) -> None:
    st = await start(new_state(), "Turn on Bluetooth", HOME)
    assert step(st)["intent"] == {"kind": "OPEN_SETTINGS",
                                  "action": "android.settings.BLUETOOTH_SETTINGS"}
    st = await result(st, bar_page("Bluetooth", False))
    assert (step(st)["action"], step(st)["element_id"]) == ("tap", "e1")
    assert (st.directive or {})["speech_text"] == "Turning on Bluetooth."
    # Still changing: the old position shows. Pressing again would undo it.
    st = await result(st, bar_page("Bluetooth", False))
    assert step(st)["action"] == "wait"
    st = await result(st, bar_page("Bluetooth", True))
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"]) == ("done", "setting_done")
    # No "shall I show you how?" afterwards: the user asked for it to be done.
    assert (d["speech_text"], d["chips"], d["teach_back_available"]) == (
        "Bluetooth is on now.", [], False)
    assert no_model == []


async def test_switch_that_never_changes_is_not_reported_as_done(no_model: list[str]) -> None:
    st = await start(new_state(), "Turn off Wi-Fi", HOME)
    for _ in range(4):
        st = await result(st, bar_page("Wi-Fi", True))
    d = st.directive or {}
    assert (d["type"], d["outcome"], d["reason_code"]) == (
        "ACTION_DONE", "failed", "switch_not_confirmed")
    assert [s["action"] for s in (st.action_run or {})["executed"]].count("tap") == 1


async def test_setting_already_as_asked_is_not_touched(no_model: list[str]) -> None:
    st = await start(new_state(), "Turn on location", HOME)
    st = await result(st, bar_page("Location", True))
    d = st.directive or {}
    assert d["outcome"] == "done" and not d["teach_back_available"]
    assert d["speech_text"] == "Location is already on." and d["chips"] == []


async def test_light_and_dark_are_two_choices_on_samsung(no_model: list[str]) -> None:
    st = await start(new_state(), "Turn off dark mode", HOME)
    st = await result(st, radio_page(dark=True))
    assert step(st)["element_id"] == "e0"  # the label: the radio itself takes no press
    st = await result(st, radio_page(dark=False))
    assert (st.directive or {})["outcome"] == "done"


async def test_storage_page_is_only_shown(no_model: list[str]) -> None:
    st = await start(new_state(), "Show how much storage is free on my phone", HOME)
    assert step(st)["intent"]["action"] == "android.settings.INTERNAL_STORAGE_SETTINGS"
    st = await result(st, snap("st", SETTINGS, at("e0", "Storage", ElementRole.text,
                                                  (0.1, 0.1, 0.5, 0.2))))
    assert (st.directive or {})["outcome"] == "done"


async def test_dark_mode_is_read_from_the_label_when_the_radio_is_not_sent(
    no_model: list[str],
) -> None:
    def page(dark: bool) -> dict[str, Any]:
        return snap(f"d{dark}", SETTINGS,
                    at("e0", "Light", ElementRole.text, (0.02, 0.11, 0.5, 0.41),
                       checked=True if not dark else None),
                    at("e1", "Dark", ElementRole.text, (0.5, 0.11, 0.98, 0.41),
                       checked=True if dark else None),
                    at("e2", "Adaptive brightness", ElementRole.switch, (0.84, 0.6, 0.92, 0.65),
                       checked=True, clickable=True))
    st = await start(new_state(), "Turn off dark mode", HOME)
    st = await result(st, page(dark=True))
    assert step(st)["element_id"] == "e0"
    st = await result(st, page(dark=False))
    assert (st.directive or {})["reason_code"] == "setting_done"


async def test_storage_chooser_is_answered_just_once(no_model: list[str]) -> None:
    chooser = snap("ch", "android",
                   at("e0", "Complete action using", ElementRole.text, (0.1, 0.7, 0.8, 0.8)),
                   at("e1", "My Files", ElementRole.text, (0.1, 0.8, 0.4, 0.9)),
                   at("e2", "Settings", ElementRole.text, (0.6, 0.8, 0.9, 0.9), clickable=True),
                   at("e3", "Just once", ElementRole.button, (0.1, 0.92, 0.5, 0.96),
                      clickable=True),
                   at("e4", "Always", ElementRole.button, (0.5, 0.92, 0.9, 0.96), clickable=True))
    st = await start(new_state(), "Show how much storage is free on my phone", HOME)
    front = snap("front", SETTINGS, at("e0", "Connections", ElementRole.text, (0.1, 0.5, 0.8, 0.6)))
    st = await result(st, front)
    assert step(st)["action"] == "wait"  # the front page is not the storage page
    st = await result(st, chooser)
    assert step(st)["element_id"] == "e2"
    st = await result(st, chooser)  # still there on phones where the first tap only selects
    assert step(st)["element_id"] == "e3"
    st = await result(st, snap("files", "com.sec.android.app.myfiles",
                               at("e0", "Manage storage", ElementRole.text, (0.1, 0.05, 0.8, 0.1))))
    assert (st.directive or {})["reason_code"] == "setting_done"


async def test_a_chooser_is_not_the_storage_page(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "back", "say": "x"})
    st = await start(new_state(), "Show how much storage is free on my phone", HOME)
    chooser = snap("ch", "android", at("e0", "Complete action using", ElementRole.text,
                                       (0.1, 0.7, 0.8, 0.8)))
    for _ in range(3):
        st = await result(st, chooser)
    assert (st.directive or {})["outcome"] == "failed"
    assert (st.directive or {})["reason_code"] == "switch_not_confirmed"


async def test_unknown_page_goes_to_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "back", "say": "x"})
    st = await start(new_state(), "Turn on Bluetooth", HOME)
    other = snap("other", SETTINGS, at("e0", "Printing", ElementRole.text, (0.1, 0.1, 0.5, 0.2)))
    for _ in range(3):
        st = await result(st, other)
    assert (st.directive or {})["rung"] == "tree" and (st.action_run or {})["setting_off"]


def sound_page(state: str | None) -> dict[str, Any]:
    """MIUI opens its long sound page: Do not disturb is a row further down that says On or Off."""
    box = (0.0, 0.34, 1.0, 0.45)
    if state is None:
        row = [at("e1", "Ringtone", ElementRole.text, box)]
    else:
        row = [at("e1", None, ElementRole.other, box, clickable=True, checked=False),
               at("e2", "Do not disturb", ElementRole.text, box, ancestor="e1", checked=False),
               at("e3", state, ElementRole.text, box, ancestor="e1", checked=False)]
    page = snap(f"sound_{state}", SETTINGS,
                at("e0", "Sound & vibration", ElementRole.text, (0.1, 0.1, 0.8, 0.16)), *row)
    return {**page, "can_scroll_down": True}


@pytest.mark.parametrize("mode", ["action", "guide"])
@pytest.mark.parametrize("asked", ["on", "off"])
async def test_a_setting_further_down_a_long_page_is_scrolled_to_and_read(
    no_model: list[str], mode: str, asked: str
) -> None:
    st = await start(new_state(), f"Turn {asked} do not disturb", HOME, mode=mode)
    st = await result(st, sound_page(None))
    assert step(st)["action"] == "wait"  # the page may still be loading
    st = await result(st, sound_page(None))
    assert step(st)["action"] == "scroll_down"
    st = await result(st, sound_page(asked.title()))
    assert (st.directive or {})["reason_code"] == "setting_done"
    assert "tap" not in [s["action"] for s in (st.action_run or {})["executed"]]


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_a_row_that_says_off_is_opened_and_its_switch_pressed_once(
    no_model: list[str], mode: str
) -> None:
    st = await start(new_state(), "Turn on do not disturb", HOME, mode=mode)
    st = await result(st, sound_page("Off"))
    assert (step(st)["action"], step(st)["element_id"]) == ("tap", "e1")
    st = await result(st, bar_page("Do not disturb", False))
    assert (step(st)["action"], step(st)["element_id"]) == ("tap", "e1")
    st = await result(st, bar_page("Do not disturb", False))
    assert step(st)["action"] == "wait"  # not pressed a second time
    st = await result(st, bar_page("Do not disturb", True))
    assert (st.directive or {})["reason_code"] == "setting_done"


@pytest.mark.parametrize("state", ["on", "off"])
@pytest.mark.parametrize("language", ["en", "ta", "ta_mixed", "hi", "kn", "te", "ml"])
async def test_the_end_names_the_setting_and_says_if_it_was_already_so(
    no_model: list[str], language: str, state: str
) -> None:
    on, said = state == "on", []
    for before in (on, not on):
        st = await start(new_state(), f"Turn {state} Bluetooth", HOME, language=language)
        st = await result(st, bar_page("Bluetooth", before))
        if before != on:
            st = await result(st, bar_page("Bluetooth", on))
        said.append((st.directive or {})["speech_text"])
    assert said == [msg(f"{word}_{state}", language).format(x="Bluetooth")
                    for word in ("already", "now")]
    assert said[0] != said[1]


FRONT_PAGE = snap("front", SETTINGS,
                  at("e0", "Display", ElementRole.link_or_row, (0.1, 0.5, 0.9, 0.6),
                     clickable=True))
MAIN_SETTINGS = {"kind": "OPEN_SETTINGS", "action": "android.settings.SETTINGS"}


@pytest.mark.parametrize("mode", ["action", "guide"])
@pytest.mark.parametrize("goal", ["Turn off dark mode", "Make the text bigger"])
async def test_a_missing_settings_page_goes_on_from_the_main_settings(
    monkeypatch: pytest.MonkeyPatch, mode: str, goal: str
) -> None:
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e0", "say": "x"})
    st = await start(new_state(), goal, HOME, mode=mode)
    st = await result(st, HOME, outcome="REFUSED", executed=0, reason_code="open_intent_failed")
    assert step(st)["intent"] == MAIN_SETTINGS and not prompts
    assert (st.action_run or {})["setting_off"]
    st = await result(st, FRONT_PAGE)
    assert (st.directive or {})["rung"] == "tree" and step(st)["element_id"] == "e0"
    assert len(prompts) == 1


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_the_light_or_dark_choice_proves_the_end_after_the_main_settings(
    monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    prompts = scripted(monkeypatch, {"action": "wait", "say": "x"})
    st = await start(new_state(), "Turn off dark mode", HOME, mode=mode)
    st = await result(st, HOME, outcome="REFUSED", executed=0, reason_code="open_intent_failed")
    st = await result(st, radio_page(dark=True))
    assert step(st)["action"] == "wait"
    st = await result(st, radio_page(dark=False))
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"], len(prompts)) == ("done", "setting_done", 1)


def samsung_front(top: float) -> dict[str, Any]:
    """Samsung's front page: a Search bar floats over the rows (S24 FE, One UI 9)."""
    row, bar = (0.024, top, 0.976, top + 0.058), (0.204, 0.914, 0.796, 0.972)
    return snap(f"samsung_{top}", SETTINGS,
                at("e0", None, ElementRole.other, row, clickable=True),
                at("e1", "Display", ElementRole.text, row, ancestor="e0"),
                at("e2", None, ElementRole.other, bar, clickable=True),
                at("e3", "Search", ElementRole.text, bar, ancestor="e2"))


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_a_row_under_the_floating_search_bar_is_scrolled_free_first(
    monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    tap = {"action": "tap", "element_id": "e1", "say": "x"}
    scripted(monkeypatch, tap, tap)
    st = await start(new_state(), "Open the display page and stop there", samsung_front(0.937),
                     mode=mode)
    assert step(st)["action"] == "scroll_down"
    st = await result(st, samsung_front(0.6))
    assert (step(st)["action"], step(st)["element_id"]) == ("tap", "e0")


async def test_a_missing_brightness_page_goes_on_from_the_main_settings(
    no_model: list[str],
) -> None:
    st = await start(new_state(), "Make the screen brighter", HOME)
    st = await result(st, HOME, outcome="REFUSED", executed=0, reason_code="open_intent_failed")
    assert step(st)["intent"] == MAIN_SETTINGS


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_the_main_settings_are_tried_once(no_model: list[str], mode: str) -> None:
    st = await start(new_state(), "Turn off dark mode", HOME, mode=mode)
    for _ in range(2):
        st = await result(st, HOME, outcome="REFUSED", executed=0,
                          reason_code="open_intent_failed")
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"]) == ("failed", "phone_veto:open_intent_failed")


# --- alarm, dialer, search --------------------------------------------------------------------


@pytest.mark.parametrize(("goal", "hour", "minute"), [
    ("Set an alarm for 6:30 am", 6, 30), ("wake me at 7 in the morning", 7, 0),
    ("Set alarm for 6:30 in the evening", 18, 30), ("सुबह 6 बजे का अलार्म लगाओ", 6, 0),
    ("set an alarm for tomorrow 5 am", 5, 0), ("alarm for 18:45", 18, 45),
])
def test_alarm(goal: str, hour: int, minute: int) -> None:
    match = match_alarm(goal, TODAY)
    assert match is not None
    assert match.spec == {"kind": "SET_ALARM", "hour": hour, "minutes": minute}


def test_alarm_asks_for_what_is_missing_and_leaves_the_rest() -> None:
    for goal in ("set an alarm", "set an alarm for 6:30", "set an alarm for 6"):
        match = match_alarm(goal, TODAY)
        assert match is not None and match.question and not match.spec
    for goal in ("cancel my alarm", "turn off the 6 am alarm", "alarm on 25 December at 6 am",
                 "set an alarm every day at 6 am", "what is the time"):
        assert match_alarm(goal, TODAY) is None
    assert parse_time("6:30 evening").hour == 18


@pytest.mark.parametrize(("goal", "number"), [
    ("Call 1234567890", "1234567890"), ("please call +91 98765 43210", "+919876543210"),
    ("9876543210 को कॉल करो", "9876543210"), ("9876543210 அழை", "9876543210"),
])
def test_dial(goal: str, number: str) -> None:
    assert match_dial(goal) == {"kind": "DIAL", "number": number}


@pytest.mark.parametrize("goal", [
    "Call Ravi", "call 100", "call 1930", "call *121#", "Call 1234567890 and tell him I am late",
    "save 1234567890 as Ravi", "call 1234567890 or 9876543210",
])
def test_dial_is_not_guessed(goal: str) -> None:
    assert match_dial(goal) is None


@pytest.mark.parametrize(("goal", "package", "query"), [
    ("Search for old Tamil songs on YouTube", YOUTUBE, "old Tamil songs"),
    ("Open YouTube and search for bhajans", YOUTUBE, "bhajans"),
    ("Find a hospital near me in Google Maps", MAPS, "a hospital near me"),
    ("Open Chrome and search for weather in Chennai", CHROME, "weather in Chennai"),
    ("find a torch app in the play store", PLAY_STORE, "a torch app"),
    ("यूट्यूब पर पुराने गाने खोजो", YOUTUBE, "पुराने गाने"),
    ("யூடியூபில் பழைய பாடல்கள் தேடு", YOUTUBE, "பழைய பாடல்கள்"),
])
def test_search(goal: str, package: str, query: str) -> None:
    assert match_search(goal) == {"kind": "SEARCH", "package": package, "query": query}


@pytest.mark.parametrize("goal", [
    "Search for old songs on YouTube and play the first one", "Play songs on YouTube",
    "Open YouTube", "Find my notifications on YouTube", "Search for Ravi on WhatsApp",
])
def test_longer_or_other_requests_are_not_searches(goal: str) -> None:
    assert match_search(goal) is None


async def test_search_is_not_done_when_the_results_cannot_be_read(no_model: list[str]) -> None:
    st = await start(new_state(), "Search for how to pay a bill on YouTube", HOME)
    if (st.directive or {})["type"] == "ACT_STEP":  # "pay" goals may be refused outright
        pytest.fail("a goal about paying must stay refused")
    st = await start(new_state(), "Search for old Tamil songs on YouTube", HOME)
    assert step(st)["label"] == "YouTube"  # the app's name, never the user's words
    st = await result(st, None)  # opening it proves nothing: the user is told to look
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"], d["speech_text"]) == (
        "stopped", "results_not_read",
        "I opened the search, but I cannot read the results. Please look at the screen.")


async def test_number_is_typed_but_the_user_presses_call(no_model: list[str]) -> None:
    st = await start(new_state(), "Call 1234567890", HOME)
    assert step(st)["intent"] == {"kind": "DIAL", "number": "1234567890"}
    st = await result(st, None)
    d = st.directive or {}
    assert d["outcome"] == "stopped" and "Press the green call button yourself" in d["speech_text"]


async def test_app_that_cannot_open_is_not_done(no_model: list[str]) -> None:
    st = await start(new_state(), "Set an alarm for 6:30 am", HOME)
    st = await result(st, HOME, outcome="REFUSED", executed=0, reason_code="open_intent_failed")
    assert (st.directive or {})["outcome"] == "failed"


def test_emergency_words_never_reach_the_dialer() -> None:
    assert match_intent("call the ambulance on 108", TODAY) is None


# --- the model's own steps --------------------------------------------------------------------


async def test_model_never_presses_a_switch_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    press = {"action": "tap", "element_id": "e1", "say": "x",
             "then": [{"action": "tap", "element_id": "e4"}]}
    calls = scripted(monkeypatch, press, press, {"action": "wait", "say": "x"})
    st = await start(new_state(), "Make Mobile Hotspot ready", bar_page("Mobile Hotspot", False))
    assert len((st.directive or {})["steps"]) == 1  # nothing is planned after a switch
    st = await result(st, bar_page("Mobile Hotspot", False, "bar2"))
    assert step(st)["action"] == "wait" and len(calls) == 3
    assert "already pressed once" in calls[2]


async def test_switch_the_goal_names_ends_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = scripted(monkeypatch, {"action": "tap", "element_id": "e1", "say": "x"})
    st = await start(new_state(), "Turn on mobile hotspot", bar_page("Mobile Hotspot", False))
    st = await result(st, bar_page("Mobile Hotspot", True))
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"]) == ("done", "switch_set") and len(calls) == 1


async def test_second_task_still_goes_to_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = scripted(monkeypatch, {"action": "tap", "element_id": "e1", "say": "x"},
                     {"action": "back", "say": "x"})
    st = await start(new_state(), "Turn on mobile hotspot and tell me the password",
                     bar_page("Mobile Hotspot", False))
    if (st.directive or {})["type"] == "ACTION_DONE":
        assert (st.directive or {})["outcome"] == "refused"  # passwords are refused anyway
        st = await start(new_state(), "Turn on mobile hotspot and go home",
                         bar_page("Mobile Hotspot", False))
    await result(st, bar_page("Mobile Hotspot", True))
    assert len(calls) == 2


async def test_needless_question_is_retried_once(monkeypatch: pytest.MonkeyPatch) -> None:
    ask = {"action": "ask_user", "say": "Which app?", "options": ["Calculator", "Other"]}
    calls = scripted(monkeypatch, ask, {"action": "open_app", "package": "com.x.app", "say": "x"})
    st = await start(new_state(), "Work out my tables", HOME)
    assert step(st)["action"] == "open_app" and "do not ask which app" in calls[1]
    scripted(monkeypatch, ask, ask)
    st = await start(new_state(), "Work out my tables", HOME)
    assert (st.directive or {})["outcome"] == "ask_user"  # it insists: the user is asked


def test_calculator_opens_without_the_model() -> None:
    pkg = "com.google.android.calculator"
    assert named_app_for("Open the calculator and work out 25 times 4") == pkg
    assert named_app_for("calculate my bill in the notes app") is None


@pytest.mark.parametrize("lang", ["en", "ta", "ta_mixed", "hi", "kn", "te", "ml"])
def test_every_new_step_is_described_in_every_language(lang: str) -> None:
    for intent in ({"kind": "SET_ALARM"}, {"kind": "DIAL"},
                   {"kind": "SEARCH", "package": YOUTUBE}):
        said = step_sentence({"action": "open_intent", "intent": intent}, lang)
        assert said and (lang == "en" or not said.startswith(("Setting", "Opening", "Searching")))
    assert "Wi-Fi" in setting_sentence("Wi-Fi", "off", lang)


# --- calculator -------------------------------------------------------------------------------


@pytest.mark.parametrize(("goal", "keys"), [
    ("Open the calculator and work out 25 times 4", "C25×4="), ("calculate 12.5 + 7", "C12.5+7="),
    ("What is 100 divided by 8?", "C100÷8="), ("calculate 1,200 minus 30x2", "C1200−30×2="),
    ("calculate my bill", None), ("open the calculator", None), ("what is 5 plus", None),
    ("calculate 20 plus 5 and send it to Ravi", None), ("call 25 times", None),
])
def test_sums(goal: str, keys: str | None) -> None:
    assert match_sum(goal) == (list(keys) if keys else None)


async def test_sum_is_pressed_key_by_key(no_model: list[str]) -> None:
    labels = [("C", "Clear"), ("2", "2"), ("5", "5"), ("×", "Multiplication"), ("4", "4"),
              ("=", "Calculation")]
    pad = snap("calc", "com.sec.android.app.popupcalculator", *(
        at(f"e{i}", text, ElementRole.button, (0.1, 0.1 * i, 0.2, 0.1 * i + 0.1), clickable=True,
           desc=desc) for i, (text, desc) in enumerate(labels)))
    st = await start(new_state(), "Open the calculator and work out 25 times 4", HOME)
    assert step(st)["action"] == "open_app"
    pressed: list[str] = []
    for index in range(3):
        if index == 2:
            pad["elements"].append(at("e6", "100", ElementRole.edit_text,
                                      (0.1, 0.1, 0.9, 0.2)).model_dump())
        st = await result(st, pad, executed=len((st.directive or {})["steps"]))
        pressed += [s["label"] for s in (st.directive or {}).get("steps", [])]
    assert pressed == ["C", "2", "5", "×", "4", "="]
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"]) == ("done", "sum_done")


# --- text size, and goals that only open an app -----------------------------------------------


@pytest.mark.parametrize(("goal", "direction"), [
    ("Make the text bigger", "bigger"), ("Make the text on my phone bigger", "bigger"),
    ("increase font size", "bigger"), ("Make the letters smaller please", "smaller"),
    ("Make the text bigger in WhatsApp", None), ("send a bigger text to Ravi", None),
    ("Make the screen bigger", None), ("make the text bigger or smaller", None),
])
def test_text_size_goals(goal: str, direction: str | None) -> None:
    assert match_text_size(goal) == direction


def size_page() -> dict[str, Any]:
    return snap("size", SETTINGS,
                at("e0", "Font size", ElementRole.text, (0.07, 0.54, 0.24, 0.57)),
                at("e1", None, ElementRole.button, (0.07, 0.58, 0.18, 0.64), clickable=True,
                   desc="Decrease font size"),
                at("e2", None, ElementRole.button, (0.82, 0.58, 0.93, 0.64), clickable=True,
                   desc="Increase font size"))


async def test_text_is_made_bigger_by_one_press(no_model: list[str]) -> None:
    st = await start(new_state(), "Make the text bigger", HOME)
    assert step(st)["intent"]["action"] == "android.settings.TEXT_READING_SETTINGS"
    st = await result(st, {**size_page(), "font_scale": 1.0})
    assert step(st)["element_id"] == "e2"
    st = await result(st, {**size_page(), "font_scale": 1.15, "snapshot_id": "changed"})
    assert (st.directive or {})["outcome"] == "done"
    assert no_model == []


async def test_a_phone_without_the_text_size_buttons_goes_to_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = scripted(monkeypatch, {"action": "tap", "element_id": "e0", "say": "x"})
    st = await start(new_state(), "Make the text bigger", HOME)
    page = snap("display", SETTINGS,
                at("e0", "Display", ElementRole.button, (0.1, 0.1, 0.9, 0.2), clickable=True))
    for _ in range(3):
        st = await result(st, page)
    assert calls and step(st)["element_id"] == "e0"


@pytest.mark.parametrize(("goal", "package"), [
    ("Open Photos", "com.google.android.apps.photos"),
    ("show my contacts", "com.google.android.contacts"),
    ("Open the Notes app", "com.google.android.keep"),
    ("Open Photos and send one to Ravi", None), ("Open Swiggy", None), ("Open the door", None),
])
def test_goals_that_only_open_an_app(goal: str, package: str | None) -> None:
    assert only_opens(goal) == package


async def test_opening_an_app_is_done_when_it_shows(no_model: list[str]) -> None:
    st = await start(new_state(), "Open Photos", HOME)
    assert step(st)["package"] == "com.google.android.apps.photos"
    st = await result(st, snap("ph", "com.google.android.apps.photos",
                               at("e0", "Photos", ElementRole.text, (0.1, 0.1, 0.5, 0.2))))
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"]) == ("done", "app_opened")
    assert no_model == []


@pytest.mark.parametrize(("asked", "display", "shown"), [
    ("calculate 347 times 26", "9,022 Calculation result", True),
    ("calculate 347 times 26", "9,021 Calculation result", False),
    ("calculate 347 times 26", "Calculator input field 347 Times 26", None),
    ("calculate 2 plus 3 times 4", "14", True), ("calculate 10 minus 4 minus 3", "3", True),
    ("calculate 3 minus 10", "−7", True), ("calculate 10 divided by 3", "3.3333333333", True),
    ("calculate 5 divided by 0", "0", None), ("calculate 347 times 26", None, None),
])
def test_the_answer_is_checked_when_the_display_can_be_read(
    asked: str, display: str | None, shown: bool | None,
) -> None:
    from app.agent.action_calculator import answer_shown, match_sum
    from app.agent.schemas import ScreenSnapshot
    from tests.agent.test_crowded_pages import _el

    keys = match_sum(asked)
    assert keys is not None
    page = ScreenSnapshot(snapshot_id="s", package="calc", elements=[
        _el(0, display, role="edit_text"), _el(1, "7", role="button", clickable=True)])
    assert answer_shown(keys, page) is shown


async def test_font_tap_without_change_cannot_finish(no_model: list[str]) -> None:
    st = await start(new_state(), "Make the text bigger", HOME)
    for i in range(4):
        st = await result(st, {**size_page(), "font_scale": 1.0, "snapshot_id": f"same{i}"})
    assert (st.directive or {}).get("outcome") == "failed"


async def test_no_bluetooth_switch_but_android_proves_state(no_model: list[str]) -> None:
    st = await start(new_state(), "Turn on Bluetooth", HOME)
    page = snap("visible", SETTINGS, at("e0", "Bluetooth", ElementRole.text, (0.1, 0.1, 0.3, 0.2)))
    st = await result(st, {**page, "bluetooth_on": True})
    assert (st.directive or {}).get("outcome") == "done"


async def test_state_disagreement_never_toggles(no_model: list[str]) -> None:
    st = await start(new_state(), "Turn on Bluetooth", HOME)
    st = await result(st, {**bar_page("Bluetooth", True), "bluetooth_on": False})
    assert step(st)["action"] == "wait"


@pytest.mark.parametrize("label", ["Text size", "Font size"])
async def test_font_row_is_navigation_and_slider_requires_proof(no_model: list[str], label: str) -> None:
    st = await start(new_state(), "Make the text bigger", HOME)
    row = at("e0", label, ElementRole.text, (0.1, 0.4, 0.8, 0.5), clickable=True)
    display = snap("display", SETTINGS, row.model_copy(update={"in_list": True}))
    st = await result(st, {**display, "font_scale": 1.0})
    assert step(st)["action"] == "tap"
    page = snap("size", SETTINGS, at("e0", label, ElementRole.text, (0.1, 0.1, 0.5, 0.2)),
                at("e1", None, ElementRole.slider, (0.1, 0.7, 0.9, 0.8)))
    st = await result(st, {**page, "font_scale": 1.0})
    assert step(st)["action"] == "slider_up"
    st = await result(st, {**page, "font_scale": 1.1})
    assert (st.directive or {})["outcome"] == "done"


async def test_brightness_level_is_a_page_before_the_slider(no_model: list[str]) -> None:
    st = await start(new_state(), "Make the screen brighter", HOME)
    row = at("e0", "Brightness level", ElementRole.text, (0.1, 0.5, 0.8, 0.6), clickable=True)
    st = await result(st, snap("display", SETTINGS, row.model_copy(update={"in_list": True})))
    assert step(st)["action"] == "tap"
    page = snap("level", SETTINGS, at("e0", "Brightness level", ElementRole.text, (0.1, 0.1, 0.6, 0.2)),
                at("e1", None, ElementRole.slider, (0.1, 0.3, 0.9, 0.4)))
    st = await result(st, page)
    assert step(st)["action"] == "slider_up"


@pytest.mark.parametrize("names,selected,expected", [
    (["XS", "S", "L", "XL"], [1], "e2"),
    (["S", "S", "L"], [0], None),
    (["XS", "S", "L"], [1, 2], None),
    (["L", "S", "XS"], [1], None),
    (["S", "L", "XL"], [2], None),
])
def test_size_choices_must_be_ordered_and_unambiguous(
    names: list[str], selected: list[int], expected: str | None
) -> None:
    from app.agent.action_text_size import adjacent_size

    page = snap("size", SETTINGS, *[
        at(f"e{i}", name, ElementRole.button, (0.1*i, 0.7, 0.1*i+0.05, 0.78),
           clickable=True, checked=i in selected) for i, name in enumerate(names)
    ])
    choice = adjacent_size("bigger", ScreenSnapshot.model_validate(page))
    assert (choice.id if choice else None) == expected


def test_checked_size_is_only_a_preview_until_font_scale_changes() -> None:
    from app.agent.action_text_size import text_size_next

    page = snap("size", SETTINGS, at("e0", "Text size", ElementRole.text, (0.1, 0.1, 0.3, 0.2)),
                at("e1", "L", ElementRole.button, (0.5, 0.7, 0.6, 0.8), clickable=True, checked=True))
    preview = ScreenSnapshot.model_validate({**page, "font_scale": 1.0})
    past = [{"action": "tap", "label": "L"}]
    assert text_size_next("bigger", preview, past, 1.0).step.action == "back"
    past.append({"action": "back"})
    assert text_size_next("bigger", preview, past, 1.0).step.action == "wait"
    applied = preview.model_copy(update={"font_scale": 1.25})
    assert text_size_next("bigger", applied, past, 1.0).kind == "done"
