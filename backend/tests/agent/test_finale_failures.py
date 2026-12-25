"""The requests that failed, or started slowly, in the spoken test round of 2026-12-25.

The screens are the ones the phone sent, cut down to what matters.
"""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.action_brightness import match_ring_volume
from app.agent.action_notes import match_note
from app.agent.action_settings import match_setting
from app.agent.schemas import Element, ElementRole
from tests.agent.test_action_mode import LAUNCHER, new_state, result, scripted, start
from tests.agent.test_action_shortcuts import at as plain_at
from tests.agent.test_action_shortcuts import snap
from tests.agent.test_guide_loop import directive, guide, wrong_tap

SETTINGS = "com.android.settings"
TEXT, SWITCH, OTHER = ElementRole.text, ElementRole.switch, ElementRole.other
FIELD, ICON = ElementRole.edit_text, ElementRole.image_button


def at(el_id: str, text: str | None, role: ElementRole, box: tuple[float, float, float, float],
       *, clickable: bool = True, **kw: Any) -> Element:
    return plain_at(el_id, text, role, box, clickable=clickable, **kw)


@pytest.fixture
def no_model(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    return scripted(monkeypatch)


def row(n: int, name: str, top: float, checked: bool | None = None) -> list[Element]:
    """A settings row: the clickable row, its name, and its switch when it has one.

    The phone says "not checked" of plain text too.
    """
    box = (0.02, top, 0.98, top + 0.06)
    found = [at(f"e{3 * n}", None, OTHER, box),
             at(f"e{3 * n + 1}", name, TEXT, box, clickable=False, ancestor=f"e{3 * n}",
                checked=False)]
    if checked is not None:
        found.append(at(f"e{3 * n + 2}", None, SWITCH, (0.84, top + 0.02, 0.92, top + 0.04),
                        checked=checked))
    return found


def title(name: str) -> Element:
    return at("e50", name, TEXT, (0.15, 0.06, 0.63, 0.09), clickable=False)


def only_step(state: Any) -> dict[str, Any]:
    d = directive(state)
    assert d["type"] == "ACT_STEP", d
    return dict(d["steps"][0])


# --- G2: turn on the flashlight ---------------------------------------------------------------


@pytest.mark.parametrize(("goal", "on"), [("Turn on the flashlight.", True),
                                          ("turn off the torch", False)])
async def test_the_user_is_told_where_the_torch_is_and_the_phone_proves_it(
    no_model: list[str], goal: str, on: bool,
) -> None:
    state = await guide(goal)
    step = only_step(state)
    assert (step["action"], step["intent"]) == ("open_intent", {"kind": "WAIT_TORCH", "on": on})
    said = directive(state)["speech_text"]
    assert "Swipe down from the top" in said and "Torch" in said
    assert directive(await result(state, LAUNCHER))["outcome"] == "done"
    assert no_model == []


# --- G5 and G4: sliders -----------------------------------------------------------------------


def display(sig: str = "display") -> dict[str, Any]:
    return snap(sig, SETTINGS, title("Display"),
                at("e20", None, OTHER, (0.02, 0.49, 0.98, 0.6), desc="Brightness", clickable=False),
                at("e21", "Brightness", TEXT, (0.07, 0.5, 0.27, 0.53), clickable=False))


def volume() -> dict[str, Any]:
    return snap("volume", SETTINGS, title("Volume"),
                at("e22", "Ringtone", TEXT, (0.07, 0.11, 0.95, 0.17), clickable=False),
                at("e23", None, OTHER, (0.14, 0.17, 0.95, 0.2), desc="0", clickable=False),
                at("e24", "Media", TEXT, (0.07, 0.22, 0.95, 0.28), clickable=False),
                at("e25", None, OTHER, (0.14, 0.28, 0.95, 0.31), desc="50", clickable=False))


async def test_the_user_slides_the_brightness_herself(no_model: list[str]) -> None:
    state = await guide("Make the screen brighter")
    assert only_step(state)["intent"]["action"] == "android.settings.DISPLAY_SETTINGS"
    state = await result(state, display())
    step = only_step(state)
    assert (step["action"], step["element_id"]) == ("slider_up", "e20")
    assert directive(state)["speech_text"] == "Slide Brightness to the right."
    assert directive(await result(state, display("moved")))["reason_code"] == "slider_moved"
    assert no_model == []


async def test_a_slider_the_model_finds_is_shown_too(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "slider_down", "element_id": "e20"},
             {"action": "slider_down", "element_id": "e20"})
    state = await guide("do a strange thing", display())
    assert directive(state)["speech_text"] == "Slide Brightness to the left."
    state = await result(state, display("moved"))
    assert only_step(state)["action"] == "slider_down", "a small move may not be all she asked for"


@pytest.mark.parametrize(("goal", "way"), [
    ("Make the ringing sound louder.", "up"), ("increase the ringtone volume", "up"),
    ("make my phone ring louder", "up"), ("turn the ringer volume down", "down"),
    ("make the ringtone quieter", "down"), ("make the music louder", None),
    ("make the ringtone louder for Ravi", None), ("turn off the ringer", None),
    ("change the ringtone", None),
])
def test_ring_volume_goals(goal: str, way: str | None) -> None:
    assert match_ring_volume(goal) == way


async def test_the_ringtone_slider_is_shown_not_the_media_one(no_model: list[str]) -> None:
    state = await guide("Make the ringing sound louder")
    assert only_step(state)["intent"]["action"] == "android.settings.SOUND_SETTINGS"
    state = await result(state, snap("sounds", SETTINGS, title("Sounds and vibration"),
                                     *row(1, "Ringtone", 0.33), *row(2, "Volume", 0.54)))
    assert directive(state)["speech_text"] == "Tap Volume."
    state = await result(state, volume())
    step = only_step(state)
    assert (step["action"], step["element_id"]) == ("slider_up", "e23")
    assert directive(state)["speech_text"] == "Slide Ringtone to the right."
    assert no_model == []


# --- G14: the reminder's blue tick has no name ------------------------------------------------


def reminder(*more: Element) -> dict[str, Any]:
    return snap("reminder", "com.samsung.android.app.reminder",
                at("e26", "Add reminder", OTHER, (0.22, 0.91, 0.78, 0.97)),
                at("e27", None, OTHER, (0.02, 0.37, 0.98, 0.97)),
                at("e28", "Take my medicine", FIELD, (0.08, 0.4, 0.76, 0.44)),
                at("e29", None, ICON, (0.85, 0.49, 0.92, 0.53)), *more)


async def test_the_only_button_without_a_name_is_ringed_with_a_warning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e29"})
    state = await guide("Remind me to take my medicine at 8 pm", reminder())
    assert only_step(state)["element_id"] == "e29"
    assert directive(state)["warning"] is True
    assert directive(state)["speech_text"] == (
        "Please check everything first. If it is right, tap the marked button yourself.")


async def test_a_button_without_a_name_is_never_a_guess(monkeypatch: pytest.MonkeyPatch) -> None:
    tap = {"action": "tap", "element_id": "e29"}
    two = reminder(at("e30", None, ICON, (0.1, 0.55, 0.2, 0.6)))
    scripted(monkeypatch, tap, tap)
    assert directive(await guide("Remind me to call home", two))["outcome"] == "failed"
    scripted(monkeypatch, tap, tap)
    acting = await start(new_state(), "Remind me to call home", reminder())
    assert directive(acting)["outcome"] == "failed", "action mode presses nothing without a name"


# --- G18: search YouTube ----------------------------------------------------------------------

YOUTUBE = "com.google.android.youtube"


def youtube(sig: str, *els: Element, keyboard: bool = False) -> dict[str, Any]:
    return {**snap(sig, YOUTUBE, *els), "keyboard_visible": keyboard}


async def test_the_results_page_ends_the_search(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e31"},
                       {"action": "tap", "element_id": "e34"})
    home = youtube("home", at("e31", "Search", ICON, (0.8, 0.04, 0.9, 0.09)),
                   at("e32", "Old Tamil songs, 3 hours", OTHER, (0.0, 0.3, 1.0, 0.5)))
    ideas = youtube("ideas", at("e33", "old tamil songs", FIELD, (0.1, 0.04, 0.8, 0.09)),
                    at("e34", "old tamil songs", OTHER, (0.0, 0.1, 1.0, 0.16)), keyboard=True)
    found = youtube("found", at("e35", "old tamil songs", OTHER, (0.1, 0.04, 0.8, 0.09)),
                    at("e22", "Best of the 70s", OTHER, (0.0, 0.3, 1.0, 0.5)))
    state = await result(await guide("Search YouTube for old Tamil songs"), home)
    assert only_step(state)["element_id"] == "e31", "a title on the home page proves nothing"
    state = await result(state, ideas)
    assert only_step(state)["element_id"] == "e34", "typed is not yet searched"
    assert directive(await result(state, found))["reason_code"] == "results_shown"
    assert len(prompts) == 2


# --- G22, G7, G13, G21: straight to the page --------------------------------------------------


@pytest.mark.parametrize(("goal", "name", "direction"), [
    ("What Android version is my phone?", "Android version", None),
    ("which android version do i have", "Android version", None),
    ("Change my ringtone.", "Ringtone", None),
    ("Turn on Eye Comfort Shield.", "Eye comfort shield", "on"),
    ("Turn off the keyboard sound.", "Keyboard sound", "off"),
])
def test_goals_with_their_own_page(goal: str, name: str, direction: str | None) -> None:
    found = match_setting(goal)
    assert found is not None
    assert (found.topic.name, found.direction) == (name, direction)


@pytest.mark.parametrize("goal", [
    "change the ringtone for Ravi", "update the android version", "turn off sound",
    "change my ringtone and call Ravi", "turn on the keyboard",
])
def test_goals_that_say_more_go_to_the_model(goal: str) -> None:
    assert match_setting(goal) is None


async def test_the_android_version_is_shown(no_model: list[str]) -> None:
    state = await guide("What Android version is my phone?")
    assert only_step(state)["intent"]["action"] == "android.settings.DEVICE_INFO_SETTINGS"
    state = await result(state, snap("about", SETTINGS, title("About phone"),
                                     *row(1, "Software information", 0.64)))
    assert directive(state)["speech_text"] == "Tap Software information."
    state = await result(state, snap("software", SETTINGS, title("Software information"),
                                     *row(1, "Android version", 0.2)))
    assert directive(state)["outcome"] == "done"
    assert no_model == []


async def test_the_ringtone_list_is_reached_without_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, {"action": "ask_user", "say": "Which ringtone?"})
    state = await guide("Change my ringtone")
    state = await result(state, snap("sounds", SETTINGS, title("Sounds and vibration"),
                                     *row(1, "Ringtone", 0.33), *row(2, "Volume", 0.54)))
    assert directive(state)["speech_text"] == "Tap Ringtone."
    assert prompts == []
    state = await result(state, snap("tones", "com.samsung.android.secsoundpicker",
                                     title("Ringtone"),
                                     *row(1, "Atomic Bell", 0.2)))
    assert directive(state)["outcome"] == "ask_user"


def eye_comfort(on: bool) -> dict[str, Any]:
    return snap(f"eye{on}", SETTINGS, title("Display"), *row(1, "Adaptive brightness", 0.6, True),
                *row(2, "Eye comfort shield", 0.7, on))


async def test_eye_comfort_is_the_switch_on_its_own_row(no_model: list[str]) -> None:
    state = await result(await guide("Turn on Eye Comfort Shield"), eye_comfort(False))
    assert only_step(state)["element_id"] == "e8"
    assert directive(state)["speech_text"] == "Tap Eye comfort shield."
    state = await wrong_tap(state, eye_comfort(False))
    assert only_step(state)["element_id"] == "e8"
    assert directive(await result(state, eye_comfort(True)))["outcome"] == "done"
    assert no_model == []


async def test_a_row_further_down_is_scrolled_to(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, {"action": "back"})
    empty = snap("top", SETTINGS, title("Display"), *row(1, "Dark mode", 0.2))
    state = await result(await guide("Turn on Eye Comfort Shield"), empty)
    asked = []
    for _ in range(8):
        asked.append(only_step(state)["action"])
        if asked[-1] == "back":
            break
        state = await result(state, empty)
    assert asked == ["wait", "scroll_down", "wait", "scroll_down", "wait", "back"]
    assert len(prompts) == 1


async def test_keyboard_sound_is_two_pages_down(no_model: list[str]) -> None:
    def system(on: bool) -> dict[str, Any]:
        return snap(f"system{on}", SETTINGS, title("System sound"),
                    *row(1, "Touch interactions", 0.23, False),
                    *row(2, "Samsung Keyboard", 0.35, on), *row(3, "Charging", 0.41, True))

    state = await start(new_state(), "Turn off the keyboard sound", LAUNCHER)
    state = await result(state, snap("sounds", SETTINGS, title("Sounds and vibration"),
                                     *row(1, "System sound", 0.48)))
    assert only_step(state)["element_id"] == "e3"
    state = await result(state, system(True))
    assert (only_step(state)["element_id"], only_step(state)["label"]) == ("e8",
                                                                           "Samsung Keyboard")
    state = await result(state, system(True))
    assert only_step(state)["action"] == "wait", "pressed once, never twice"
    assert directive(await result(state, system(False)))["outcome"] == "done"
    assert no_model == []


# --- G24: a list that cannot be scrolled ------------------------------------------------------


async def test_a_scroll_that_is_not_possible_is_not_asked_for_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    up = {"action": "scroll_up"}
    prompts = scripted(monkeypatch, up, up, {"action": "tap", "element_id": "e36"}, up)
    chats = snap("chats", "com.whatsapp", at("e36", "More options", ICON, (0.9, 0.04, 1, 0.1)))
    state = await guide("make the text bigger in WhatsApp", chats)
    assert only_step(state)["action"] == "scroll_up"
    state = await result(state, chats, outcome="INVALID", executed=0, reason_code="cannot_scroll")
    assert only_step(state)["element_id"] == "e36"
    assert "cannot scroll" in prompts[1] and "cannot scroll" in prompts[2]
    state = await result(state, snap("menu", "com.whatsapp", at("e37", "Settings", OTHER,
                                                                (0.5, 0.2, 1, 0.3))))
    assert only_step(state)["action"] == "scroll_up", "another page may scroll"


# --- A21: a note ------------------------------------------------------------------------------

NOTES = "com.samsung.android.app.notes"


@pytest.mark.parametrize(("goal", "words"), [
    ('Make a note saying "Buy milk."', "Buy milk"), ("make a note saying buy milk", "buy milk"),
    ("please write a note that says call the doctor", "call the doctor"),
    ("make a note", None), ("make a note to Ravi saying hello", None),
    ("find my note saying buy milk", None),
])
def test_note_goals(goal: str, words: str | None) -> None:
    assert match_note(goal) == words


async def test_a_note_is_written_from_wherever_the_app_opens(no_model: list[str]) -> None:
    up = at("e38", None, ICON, (0.0, 0.04, 0.15, 0.1), desc="Navigate up")
    search = snap("search", NOTES, up, at("e39", "milk", FIELD, (0.13, 0.56, 0.81, 0.59)))
    notes = snap("notes", NOTES, at("e40", None, ICON, (0.8, 0.85, 0.9, 0.9), desc="Create note"),
                 at("e41", "buy milk", TEXT, (0.0, 0.2, 0.5, 0.3), clickable=False))

    def editor(words: str | None) -> dict[str, Any]:
        return snap(f"editor{words}", NOTES, up, at("e42", words, FIELD, (0.0, 0.1, 1.0, 0.57)))

    state = await result(await start(new_state(), 'Make a note saying "Buy milk"', LAUNCHER),
                         search)
    assert only_step(state)["element_id"] == "e38"
    state = await result(state, notes)
    assert only_step(state)["element_id"] == "e40", "an old note is not the new one"
    state = await result(state, editor(None))
    assert (only_step(state)["action"], only_step(state)["text"]) == ("type_text", "Buy milk")
    state = await result(state, editor(None))
    assert only_step(state)["action"] == "wait", "shown a moment later; never typed twice"
    assert directive(await result(state, editor("Buy milk")))["outcome"] == "done"
    assert no_model == []


async def test_a_note_is_typed_once_and_only_on_a_new_page(no_model: list[str]) -> None:
    def page(sig: str, words: str | None = None, new: bool = False) -> dict[str, Any]:
        els = [at("e38", None, ICON, (0.0, 0.04, 0.15, 0.1), desc="Navigate up"),
               at("e42", words, FIELD, (0.0, 0.1, 1.0, 0.57))]
        return snap(sig, NOTES, *els, *([at("e40", "Create note", ICON, (0.8, 0.85, 0.9, 0.9))]
                                        if new else []))

    said = "call the plumber on 9876543210"
    state = await result(await start(new_state(), f"Make a note saying {said}", LAUNCHER),
                         page("old"))
    assert only_step(state)["element_id"] == "e38", "an empty page that was open is an old note"
    state = await result(await result(state, page("list", new=True)), page("new"))
    assert only_step(state)["text"] == said
    hidden = await result(state.model_copy(deep=True), page("typed", "call the plumber on [phone]"))
    assert directive(hidden)["outcome"] == "done"
    for _ in range(3):
        state = await result(state, page("still_empty"))
    assert directive(state)["reason_code"] == "note_not_confirmed"
    assert no_model == []


async def test_a_new_note_button_that_does_nothing_goes_to_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, {"action": "back"})
    stuck = snap("list", NOTES, at("e40", "Create note", ICON, (0.8, 0.85, 0.9, 0.9)))
    state = await start(new_state(), "Make a note saying buy milk", LAUNCHER)
    for _ in range(3):
        state = await result(state, stuck)
    assert only_step(state)["action"] == "back"
    assert len(prompts) == 1


async def test_a_settings_page_that_cannot_scroll_goes_to_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, {"action": "back"})
    page = snap("top", SETTINGS, title("Display"), *row(1, "Dark mode", 0.2))
    state = await result(await result(await guide("Turn on Eye Comfort Shield"), page), page)
    assert only_step(state)["action"] == "scroll_down"
    state = await result(state, page, outcome="INVALID", executed=0, reason_code="cannot_scroll")
    assert only_step(state)["action"] == "back"
    assert "cannot scroll" in prompts[0]


# --- G15: a person who is not in WhatsApp -----------------------------------------------------


async def test_a_person_who_is_not_found_is_said_so_without_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    box = (0.03, 0.05, 0.97, 0.1)
    prompts = scripted(monkeypatch, {"action": "type_text", "element_id": "e39",
                                     "text": "Test Person"})
    empty = snap("empty", "com.whatsapp", at("e39", "Search", FIELD, box))
    typed = snap("typed", "com.whatsapp", at("e39", "Test Person", FIELD, box),
                 at("e43", "Photos", ElementRole.button, (0.25, 0.11, 0.47, 0.16)))
    state = await result(await guide("Send a WhatsApp message to Test Person"), empty)
    state = await result(state, typed)
    assert only_step(state)["action"] == "wait"
    state = await result(state, typed)
    assert (directive(state)["outcome"], directive(state)["reason_code"]) == ("ask_user",
                                                                             "no_person")
    assert "Test Person" in directive(state)["speech_text"]
    assert len(prompts) == 1


@pytest.mark.parametrize("name", ["Ravi Kumar", "[chat_row]"])
async def test_a_person_who_may_be_there_is_left_to_the_model(
    monkeypatch: pytest.MonkeyPatch, name: str,
) -> None:
    box = (0.03, 0.05, 0.97, 0.1)
    scripted(monkeypatch, {"action": "type_text", "element_id": "e39", "text": "Ravi"},
             {"action": "tap", "element_id": "e44"})
    empty = snap("empty", "com.whatsapp", at("e39", "Search", FIELD, box))
    typed = snap("typed", "com.whatsapp", at("e39", "Ravi", FIELD, box),
                 at("e44", name, TEXT, (0.1, 0.4, 0.9, 0.5)))
    state = await result(await guide("Send a WhatsApp message to Ravi"), empty)
    assert directive(await result(state, typed))["speech_text"] == f"Tap {name}."
