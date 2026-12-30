"""Settings rung for action mode: one switch or page of the phone's Settings, without a model.

"Turn off Bluetooth" opens the Bluetooth page itself, presses its main switch once, and is done only
when the screen shows the switch in the asked position. "How much storage is free" opens the page.

A goal matches only when every word of it is understood. Anything extra ("... for Swiggy", "... and
connect my speaker") is left to the model, so half of a request is never done in silence.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal

from app.agent.action_schemas import WireStep
from app.agent.intent_fidelity import extract_direction
from app.agent.schemas import Element, ScreenSnapshot

SETTINGS_PACKAGE = "com.android.settings"
_NUKTA = "\u093c"
_SWITCH_WAITS = 2
_ROW_SCROLLS = 3
_STATE_TEXTS = frozenset({"on", "off"})


@dataclass(frozen=True)
class SettingTopic:
    name: str
    action: str
    phrases: tuple[str, ...]
    # Texts that prove the right page is open. Empty for a page that is only shown.
    page_labels: tuple[str, ...] = ()
    # Two choices instead of a switch (Samsung's Light / Dark): the one to press for on and off.
    choices: tuple[tuple[str, ...], tuple[str, ...]] | None = None
    # For a setting that has no page of its own to open: the row to press on the way there...
    rows: tuple[str, ...] = ()
    # ...the name on the switch's own row, on a page with many switches...
    switch_row: tuple[str, ...] = ()
    # ...or the text that shows the asked page is open.
    proof: tuple[str, ...] = ()
    # Behind the row the user chooses (a ringtone): the model goes on from there.
    chooses: bool = False
    more_words: tuple[str, ...] = ()


@dataclass(frozen=True)
class SettingGoal:
    topic: SettingTopic
    direction: Literal["on", "off"] | None  # None: only show the page


# Phrases are compared after _norm(): lower case, no hyphens, no Hindi nukta.
_TOPICS: tuple[SettingTopic, ...] = (
    SettingTopic(
        "Wi-Fi", "android.settings.WIFI_SETTINGS",
        ("wifi", "wi fi", "வைஃபை", "வைபை", "वाईफाई", "वाई फाई", "वायफाय", "ವೈಫೈ", "ವೈ ಫೈ",
         "వైఫై", "వై ఫై", "വൈഫൈ", "വൈ ഫൈ"),
        ("wi-fi", "wlan", "internet", "வைஃபை", "वाई-फ़ाई"),
    ),
    SettingTopic(
        "Bluetooth", "android.settings.BLUETOOTH_SETTINGS",
        ("bluetooth", "blue tooth", "ப்ளூடூத்", "புளூடூத்", "ब्लूटूथ", "ಬ್ಲೂಟೂತ್", "బ్లూటూత్",
         "ബ്ലൂടൂത്ത്"),
        ("bluetooth", "புளூடூத்", "ब्लूटूथ"),
    ),
    SettingTopic(
        "Location", "android.settings.LOCATION_SOURCE_SETTINGS",
        ("location", "gps", "லொகேஷன்", "இருப்பிடம்", "लोकेशन", "जीपीएस", "ಲೊಕೇಶನ್", "లొకేషన్",
         "ലൊക്കേഷൻ"),
        ("location", "இருப்பிடம்", "लोकेशन", "जगह"),
    ),
    SettingTopic(
        "Do not disturb", "android.settings.ZEN_MODE_SETTINGS",
        ("do not disturb", "dont disturb", "don't disturb", "dnd", "டு நாட் டிஸ்டர்ப்",
         "डू नॉट डिस्टर्ब", "परेशान न करें"),
        ("do not disturb", "தொந்தரவு செய்ய வேண்டாம்", "परेशान न करें"),
    ),
    SettingTopic(
        "Auto rotate", "android.settings.AUTO_ROTATE_SETTINGS",
        ("auto rotate", "autorotate", "auto rotation", "screen rotation", "ஆட்டோ ரொட்டேட்",
         "ऑटो रोटेट"),
        ("auto-rotate screen", "use auto-rotate", "auto-rotate"),
    ),
    SettingTopic(
        "Dark mode", "android.settings.DARK_THEME_SETTINGS",
        ("dark mode", "dark theme", "night mode", "டார்க் மோட்", "डार्क मोड", "ಡಾರ್ಕ್ ಮೋಡ್",
         "డార్క్ మోడ్", "ഡാർക്ക് മോഡ്"),
        ("dark theme", "use dark theme", "dark mode"),
        choices=(("dark", "டார்க்", "डार्क"), ("light", "லைட்", "लाइट")),
    ),
    SettingTopic(
        "Power saving", "android.settings.BATTERY_SAVER_SETTINGS",
        ("battery saver", "power saving mode", "power saving", "power saver", "பேட்டரி சேவர்",
         "बैटरी सेवर"),
        ("power saving", "battery saver", "use battery saver"),
    ),
    SettingTopic("Storage", "android.settings.INTERNAL_STORAGE_SETTINGS",
                 ("storage space", "storage", "ஸ்டோரேஜ்", "स्टोरेज")),
    SettingTopic("Battery", "android.intent.action.POWER_USAGE_SUMMARY",
                 ("battery", "பேட்டரி", "बैटरी")),
    # Samsung guards the page itself with a permission: the switch is reached on the Display page.
    SettingTopic(
        "Eye comfort shield", "android.settings.DISPLAY_SETTINGS",
        ("eye comfort shield", "eye comfort", "blue light filter", "night light"),
        switch_row=("eye comfort shield", "night light"),
    ),
    SettingTopic(
        "Keyboard sound", "android.settings.SOUND_SETTINGS",
        ("keyboard sound", "keyboard sounds", "keyboard click sound", "typing sound"),
        rows=("system sound",),
        switch_row=("samsung keyboard", "keyboard sound", "keyboard sounds"),
    ),
    SettingTopic(
        "Ringtone", "android.settings.SOUND_SETTINGS", ("ringtone", "ring tone"),
        rows=("ringtone", "phone ringtone"), chooses=True,
        more_words=("change", "choose", "pick", "set", "new", "different", "want", "i"),
    ),
    SettingTopic(
        "Android version", "android.settings.DEVICE_INFO_SETTINGS",
        ("android version", "version of android"),
        rows=("software information",), proof=("android version",),
        more_words=("which", "do", "i", "have", "running", "does", "has", "got"),
    ),
)

_ON = ("turn on", "switch on", "put on", "enable", "start", "on", "ஆன்", "இயக்கு", "चालू", "ऑन",
       "chalu", "ಆನ್", "ఆన్", "ഓൺ", "ഓണാക്കൂ", "ഓണാക്കുക")
_OFF = ("turn off", "switch off", "shut off", "put off", "disable", "stop", "off", "ஆஃப்", "ஆப்",
        "அணை", "நிறுத்து", "बंद", "ऑफ", "band", "bandh", "ಆಫ್", "ఆఫ్", "ഓഫ്", "ഓഫാക്കൂ",
        "ഓഫാക്കുക")

# Words that add nothing to a switch request. Any other word left over means "not understood".
_FILLER = frozenset(
    "please kindly can could you my the a phone phones mobile mode now it to this in on of for me "
    "saarthi pannu pannunga pannungo pannidu seiyunga karo kar do kijiye dijiye mera ko "
    "செய் செய்யவும் செய்யுங்கள் செய்யுங்க பண்ணு பண்ணுங்க என் போன் மொபைல் "
    "करो कर करें कीजिए कीजिये दो दीजिए को मेरा मेरे फोन का की में मोबाइल "
    "ಮಾಡಿ ಮಾಡು ನನ್ನ ಫೋನ್ చేయి చేయండి చెయ్యి చెయ్యండి నా ఫోన్ ചെയ്യൂ ചെയ്യുക എന്റെ ഫോൺ".split()
)
_SHOW_FILLER = _FILLER | frozenset(
    "open show check see settings setting page go tell is are there what whats how much many free "
    "left remaining available full usage used on your "
    "காட்டு காட்டுங்கள் எவ்வளவு இருக்கு இருக்கிறது खोलो दिखाओ कितना कितनी है बची खाली".split()
)


def _norm(text: str) -> str:
    """Lower case, hyphens and the nukta dropped: "Wi-Fi" and "वाई-फ़ाई" equal "wifi", "वाईफाई"."""
    t = unicodedata.normalize("NFD", text.lower()).replace(_NUKTA, "").replace("-", "")
    t = unicodedata.normalize("NFC", t)
    return " ".join(re.sub(r"[.,!?।]", " ", t).split())


def _cut(text: str, phrases: tuple[str, ...]) -> str | None:
    """[text] without the longest phrase it holds as whole words, or None when it holds none."""
    for phrase in sorted((_norm(p) for p in phrases), key=len, reverse=True):
        padded = f" {text} "
        if f" {phrase} " in padded:
            return " ".join(padded.replace(f" {phrase} ", " ", 1).split())
    return None


def _cut_direction(text: str) -> tuple[Literal["on", "off"] | None, str]:
    off = _cut(text, _OFF)
    if off is not None:
        return "off", off
    on = _cut(text, _ON)
    return ("on", on) if on is not None else (None, text)


def _split_verb(text: str) -> str:
    """"turn wifi off" and "switch the bluetooth on": the verb stands apart from on/off."""
    return re.sub(r"^((?:please |can you |could you )*)(?:turn|switch|put) (.+) (on|off)$",
                  r"\1turn \3 \2", text)


_TORCH = ("torch light", "torchlight", "torch", "flash light", "flashlight", "டார்ச் லைட்", "டார்ச்",
          "टॉर्च", "ಟಾರ್ಚ್", "టార్చ్", "ടോർച്ച്")


def match_torch(goal: str) -> Literal["on", "off"] | None:
    """Only "torch on" or "torch off", in which every word is understood."""
    rest = _cut(_split_verb(_norm(goal)), _TORCH)
    if rest is None:
        return None
    direction, left = _cut_direction(rest)
    return direction if _only(left, _FILLER) else None


def match_setting(goal: str) -> SettingGoal | None:
    text = _split_verb(_norm(goal))
    for topic in _TOPICS:
        rest = _cut(text, topic.phrases)
        if rest is None:
            continue
        if topic.page_labels or topic.switch_row:
            direction, left = _cut_direction(rest)
            if direction is not None:
                return SettingGoal(topic, direction) if _only(left, _FILLER) else None
            # "Is the Bluetooth on?" is a question: looking is fine, pressing is not.
        allowed = _SHOW_FILLER | frozenset(topic.more_words)
        return SettingGoal(topic, None) if _only(rest, allowed) else None
    return None


def _only(text: str, allowed: frozenset[str]) -> bool:
    return all(word in allowed for word in text.split())


def open_page_step(goal: SettingGoal) -> WireStep:
    return WireStep(action="open_intent", label=goal.topic.name,
                    intent={"kind": "OPEN_SETTINGS", "action": goal.topic.action})


@dataclass(frozen=True)
class SettingMove:
    """What to do next: press or wait, finish, or say that it could not be seen to happen."""

    kind: Literal["step", "done", "unsure", "locked"]
    step: WireStep | None = None


_CHOOSER_PICKS = ("settings", "just once")
_RADIO_GAP = 0.06


def _texts(el: Element) -> tuple[str, ...]:
    return tuple(t.strip().lower() for t in (el.text, el.desc) if t and t.strip())


def _pressable(el: Element, snap: ScreenSnapshot) -> Element:
    if el.clickable:
        return el
    return next((e for e in snap.elements
                 if e.id == el.clickable_ancestor_id and e.clickable), el)


def _is_locked(el: Element, snap: ScreenSnapshot) -> bool:
    """Greyed out: the phone does not let anybody change it now (dark mode in power saving)."""
    return el.disabled or _pressable(el, snap).disabled or any(
        e.disabled for e in snap.elements if e.visible and _is_radio_of(el, e))


def _choice(goal: SettingGoal, snap: ScreenSnapshot) -> tuple[Element, bool] | None:
    """The wanted one of two radio choices, and whether it is already chosen.

    The label is pressed: Samsung's radio takes no press of its own, and the phone puts its state
    on the label. Elsewhere the radio is an element (reported as a plain button) under the label.
    """
    if goal.topic.choices is None:
        return None
    names = goal.topic.choices[0 if goal.direction == "on" else 1]
    shown = [e for e in snap.elements if e.visible]
    if not all(any(set(_texts(e)) & set(group) for e in shown) for group in goal.topic.choices):
        return None
    label = next(e for e in shown if set(_texts(e)) & set(names))
    return label, any(e.checked is True and (e is label or _is_radio_of(label, e)) for e in shown)


def _is_radio_of(label: Element, el: Element) -> bool:
    left, _, right, bottom = label.bounds_norm
    middle = (el.bounds_norm[0] + el.bounds_norm[2]) / 2
    return (el.role.value in ("radio", "button") and left <= middle <= right
            and abs(el.bounds_norm[1] - bottom) < _RADIO_GAP)


def choice_as_asked(goal: str, snap: ScreenSnapshot) -> bool:
    """The page shows both choices (Light / Dark), and the asked one is chosen."""
    wanted = match_setting(goal)
    if wanted is None or wanted.direction is None or snap.package != SETTINGS_PACKAGE:
        return False
    found = _choice(wanted, snap)
    return found is not None and found[1]


def _main_switch(goal: SettingGoal, snap: ScreenSnapshot) -> tuple[Element, bool] | None:
    """Bind the switch to a named row. Position alone never identifies the setting."""
    labels = set(goal.topic.page_labels)
    named = [el for el in snap.elements if el.visible and labels.intersection(_texts(el))]
    rows = {_pressable(el, snap).id for el in named}
    matches = [el for el in snap.elements if el.visible and el.role.value in {"switch", "checkbox"}
               and el.checked is not None and (el.id in rows or el.clickable_ancestor_id in rows)]
    # Some accessibility trees expose only a heading and a single state switch.
    # Require the entire two-node page, including the explicit state and its value.
    shown = [el for el in snap.elements if el.visible]
    if not matches and len(shown) == 2 and named == shown[:1] and not named[0].clickable:
        state = shown[1]
        if (not named[0].in_list and state.role.value == "switch" and not state.in_list
                and state.checked is not None
                and set(_texts(state)) == {"on" if state.checked else "off"}):
            matches = [state]
    if len(matches) != 1:
        return None
    switch = matches[0]
    return switch, switch.checked == (goal.direction == "on")


def _chooser_step(snap: ScreenSnapshot, taps: int) -> WireStep | None:
    """Settings on Android's app chooser, then "Just once" if the list is still there.

    Never "Always": that choice is the user's.
    """
    if (snap.package not in {"android", "com.android.intentresolver"} or snap.sensitive
            or snap.keyboard_visible or taps >= len(_CHOOSER_PICKS)):
        return None
    titles = {"complete action using", "select app", "choose an app", "open with"}
    if not any(e.visible and titles.intersection(_texts(e)) for e in snap.elements):
        return None
    picks = [e for e in snap.elements if e.visible and _CHOOSER_PICKS[taps] in _texts(e)]
    if len(picks) != 1 or picks[0].disabled:
        return None
    target = _pressable(picks[0], snap)
    if target.disabled or not target.visible or not target.clickable:
        return None
    return WireStep(action="tap", element_id=target.id, label=picks[0].text or picks[0].desc)


def settings_row(snap: ScreenSnapshot, names: set[str]) -> WireStep | None:
    """A unique enabled list row in Settings, never the page title or a switch."""
    if snap.package != SETTINGS_PACKAGE or snap.keyboard_visible or snap.sensitive:
        return None
    choices = [e for e in snap.elements if e.visible and e.in_list and names.intersection(_texts(e))]
    if len(choices) != 1 or choices[0].disabled:
        return None
    target = _pressable(choices[0], snap)
    if not target.clickable or not target.visible or target.disabled or target.role.value in {"switch", "checkbox"}:
        return None
    return WireStep(action="tap", element_id=target.id, label=choices[0].text or choices[0].desc)


def _page_shows(goal: SettingGoal, snap: ScreenSnapshot) -> bool:
    name = goal.topic.name.lower()
    return any(name in text for e in snap.elements if e.visible for text in _texts(e))


def page_verified(goal: SettingGoal, snap: ScreenSnapshot) -> bool:
    """An elapsed wait or a matching launcher row cannot prove a settings page."""
    names = {goal.topic.name.lower(), *goal.topic.page_labels}
    allowed = {SETTINGS_PACKAGE}
    if goal.topic.name == "Battery":
        allowed.update({"com.miui.securitycenter", "com.samsung.android.lool"})
    if goal.topic.name == "Storage":
        allowed.add("com.sec.android.app.myfiles")
        names.add("manage storage")
        if snap.package == "com.miui.securitycenter":
            allowed.add(snap.package)
            names = {"storage space"}
    if snap.sensitive or snap.package not in allowed:
        return False
    return any(e.visible and not e.in_list and e.role.value != "edit_text"
               and e.bounds_norm[1] < 0.25 and names.intersection(_texts(e))
               for e in snap.elements)


def _between_apps(snap: ScreenSnapshot) -> bool:
    """Still on the home screen, or on Android's own "Complete action using" list."""
    return snap.package == "android" or "launcher" in snap.package


def _row_switch(names: tuple[str, ...], snap: ScreenSnapshot) -> tuple[Element, str] | None:
    """The switch on the row with one of these names, and the name as the screen shows it."""
    for label in snap.elements:
        if not label.visible or not set(_texts(label)) & set(names):
            continue
        middle = (label.bounds_norm[1] + label.bounds_norm[3]) / 2
        for el in snap.elements:
            if (el.visible and el.role.value == "switch" and el.checked is not None
                    and el.bounds_norm[1] <= middle <= el.bounds_norm[3]):
                return el, (label.text or label.desc or "").strip()
    return None


def _row(names: tuple[str, ...], snap: ScreenSnapshot) -> WireStep | None:
    """The press on a row with one of these names; a page title with the same name is no row."""
    for label in snap.elements:
        if label.visible and set(_texts(label)) & set(names):
            target = _pressable(label, snap)
            if target.clickable:
                return WireStep(action="tap", element_id=target.id,
                                label=(label.text or label.desc or "").strip())
    return None


def _row_next(
    goal: SettingGoal, snap: ScreenSnapshot, executed: list[dict[str, Any]]
) -> SettingMove | None:
    """The next move for a setting that is a row on a larger page (see SettingTopic.rows)."""
    topic = goal.topic
    done = [past for past in executed if past.get("action") != "wait"]
    waits = 0
    for past in reversed(executed):
        if past.get("action") != "wait":
            break
        waits += 1
    wait = SettingMove("step", WireStep(action="wait"))
    pressed = str(done[-1].get("label")) if done and done[-1].get("action") == "tap" else None
    if topic.chooses and pressed is not None:
        return None  # Samsung's list of ringtones is an app of its own
    if snap.package != SETTINGS_PACKAGE:
        return wait if waits < _SWITCH_WAITS else None
    found = _row_switch(topic.switch_row, snap)
    if found is not None:
        switch, name = found
        if goal.direction is None or switch.checked == (goal.direction == "on"):
            return SettingMove("done")
        if switch.disabled:
            return SettingMove("locked")
        if pressed == name:
            return wait if waits < _SWITCH_WAITS else SettingMove("unsure")
        return SettingMove("step", WireStep(action="tap", element_id=switch.id, label=name))
    if any(e.visible and set(_texts(e)) & set(topic.proof) for e in snap.elements):
        return SettingMove("done")
    row = _row(topic.rows, snap)
    if row is not None and pressed != row.label:
        return SettingMove("step", row)
    if waits < 1:
        return wait
    scrolls = sum(past.get("action") == "scroll_down" for past in done)
    if scrolls < _ROW_SCROLLS and row is None:
        return SettingMove("step", WireStep(action="scroll_down"))
    return None


def _row_in_words(goal: SettingGoal, snap: ScreenSnapshot) -> tuple[WireStep, bool] | None:
    """The setting as a row that says "On" or "Off" (MIUI), and whether that is already as asked.

    The state is part of the label, so this press is never taken for the press on the switch.
    """
    candidates: dict[str, tuple[WireStep, bool]] = {}
    for name in snap.elements:
        if not name.visible or not set(_texts(name)) & set(goal.topic.page_labels):
            continue
        row = _pressable(name, snap)
        states = [text for e in snap.elements if e.visible and e.clickable_ancestor_id == row.id
                  for text in _texts(e) if text in _STATE_TEXTS]
        if row.clickable and len(states) == 1:
            label = f"{(name.text or name.desc or '').strip()}: {states[0]}"
            step = WireStep(action="tap", element_id=row.id, label=label)
            candidates[row.id] = step, states[0] == goal.direction
    return next(iter(candidates.values())) if len(candidates) == 1 else None


def _on_a_longer_page(
    goal: SettingGoal, snap: ScreenSnapshot, executed: list[dict[str, Any]], waits: int
) -> SettingMove | None:
    """The phone opened a page on which this setting is one row, perhaps further down."""
    if snap.package != SETTINGS_PACKAGE:
        return None
    row = _row_in_words(goal, snap)
    if row is not None:
        step, as_asked = row
        if as_asked:
            return SettingMove("done")
        if not any(past.get("label") == step.label for past in executed):
            return SettingMove("step", step)
        return None
    scrolls = sum(past.get("action") == "scroll_down" for past in executed)
    named = any(set(_texts(e)) & set(goal.topic.page_labels) for e in snap.elements if e.visible)
    if waits and not named and snap.can_scroll_down and scrolls < _ROW_SCROLLS:
        return SettingMove("step", WireStep(action="scroll_down"))
    return None


def setting_next(
    goal: SettingGoal, snap: ScreenSnapshot, executed: list[dict[str, Any]]
) -> SettingMove | None:
    """The next move on the opened page. None: this page is not known here, the model takes over.

    The switch is pressed at most once. While the phone is still switching (Bluetooth takes a
    second) the old position shows, and pressing again would undo what was just done.
    """
    if snap.sensitive or snap.keyboard_visible:
        return SettingMove("unsure")
    if snap.package in {"android", "com.android.intentresolver"}:
        taps = [s for s in executed if s.get("action") == "tap"]
        if not taps or (len(taps) == 1 and str(taps[0].get("label")).casefold() == "settings"):
            pick = _chooser_step(snap, len(taps))
            if pick is not None:
                return SettingMove("step", pick)
        return SettingMove("step", WireStep(action="wait")) if len(executed) < 3 else SettingMove("unsure")
    if goal.topic.rows or goal.topic.switch_row:
        return _row_next(goal, snap, executed)
    waits = 0
    for past in reversed(executed):
        if past.get("action") != "wait":
            break
        waits += 1
    wait = SettingMove("step", WireStep(action="wait"))
    if goal.direction is None:
        if not _between_apps(snap):
            # Settings may show its own front page for a moment before it moves on.
            if page_verified(goal, snap):
                return SettingMove("done")
            return wait if waits < _SWITCH_WAITS else None
        return wait if waits < _SWITCH_WAITS else None
    found = None
    if snap.package == SETTINGS_PACKAGE:
        found = _choice(goal, snap) or _main_switch(goal, snap)
        observed = {"Bluetooth": snap.bluetooth_on, "Do not disturb": snap.dnd_on}.get(goal.topic.name)
        if observed is not None and any(e.visible and set(_texts(e)).intersection(goal.topic.page_labels)
                                        for e in snap.elements):
            correct = observed == (goal.direction == "on")
            written = _row_in_words(goal, snap)
            if (found and found[1] != correct) or (written and written[1] != correct):
                return wait if waits < _SWITCH_WAITS else SettingMove("unsure")
            if correct:
                return SettingMove("done")
            # A system reading can prove the state, but cannot identify an unlabeled toggle.

    if found is not None and found[1]:
        return SettingMove("done")
    if found is not None and _is_locked(found[0], snap):
        return SettingMove("locked")
    pressed = any(past.get("action") == "tap" and past.get("label") == goal.topic.name
                  for past in executed)
    if found is None and not pressed:
        move = _on_a_longer_page(goal, snap, executed, waits)
        if move is not None:
            return move
    if pressed or found is None:
        if waits < _SWITCH_WAITS:
            return wait
        return SettingMove("unsure") if pressed else None
    target = _pressable(found[0], snap)
    return SettingMove("step", WireStep(action="tap", element_id=target.id, label=goal.topic.name))


# --- Switches pressed by the model ------------------------------------------------------------

_SWITCH_ROLES = frozenset({"switch", "checkbox"})
_TWO_TASKS = re.compile(r"\b(?:and|then)\b|,|और|फिर|மற்றும்|பிறகு")
_MIN_WORD = 3


def _switch_of(element_id: str | None, snap: ScreenSnapshot) -> Element | None:
    """The switch a press on [element_id] changes: itself, or the only one inside that row."""
    el = next((e for e in snap.elements if e.id == element_id), None)
    if el is None or el.role.value in _SWITCH_ROLES:
        return el
    inside = [e for e in snap.elements
              if e.clickable_ancestor_id == element_id and e.role.value in _SWITCH_ROLES]
    return inside[0] if len(inside) == 1 else None


def _name_of(switch: Element, snap: ScreenSnapshot) -> str | None:
    """What the switch is called: its own text, or a text on its row that is not just On/Off."""
    middle = (switch.bounds_norm[1] + switch.bounds_norm[3]) / 2
    row = [e for e in snap.elements
           if e.visible and e.bounds_norm[1] <= middle <= e.bounds_norm[3]]
    for el in [switch, *row]:
        for text in _texts(el):
            if text not in _STATE_TEXTS:
                return text
    return None


def switch_name(element_id: str | None, snap: ScreenSnapshot) -> str | None:
    """Name of the switch that a press on [element_id] changes, or None when it changes none."""
    switch = _switch_of(element_id, snap)
    return _name_of(switch, snap) if switch is not None else None


def switch_as_asked(goal: str, name: str, snap: ScreenSnapshot) -> bool:
    """The one switch the goal names now shows the asked position. Unsure means False."""
    direction = extract_direction(goal)
    if direction not in ("on", "off") or _TWO_TASKS.search(goal.lower()):
        return False
    said = set(_norm(goal).split())
    if not any(len(word) >= _MIN_WORD and word in said for word in _norm(name).split()):
        return False
    return any(e.visible and e.role.value in _SWITCH_ROLES and _name_of(e, snap) == name
               and e.checked == (direction == "on") for e in snap.elements)
