"""Makes the phone's text bigger or smaller by one step, without a model.

"Make the text bigger" opens the phone's own text size page and presses its "Increase font size"
button once. A page without such a button (older phones) is left to the model.
"""
from __future__ import annotations

from typing import Any, Literal

from app.agent.action_schemas import WireStep
from app.agent.action_settings import SETTINGS_PACKAGE, SettingMove
from app.agent.schemas import ScreenSnapshot

TEXT_SIZE_PAGE = "android.settings.TEXT_READING_SETTINGS"
_PAGE_WAITS = 2

Direction = Literal["bigger", "smaller"]

_BIGGER = frozenset({"bigger", "larger", "increase", "enlarge", "big", "large"})
_SMALLER = frozenset({"smaller", "decrease", "reduce", "small"})
_TEXT = frozenset({"text", "font", "fonts", "letters", "letter", "words", "writing"})
_FILLER = frozenset({
    "make", "the", "my", "on", "in", "of", "phone", "phones", "mobile", "settings", "size", "sizes",
    "please", "a", "bit", "little", "can", "you", "screen", "this", "all",
})

# What the button is called on Samsung and on plain Android.
_BUTTONS: dict[Direction, frozenset[str]] = {
    "bigger": frozenset({"increase font size", "make text bigger", "make text larger"}),
    "smaller": frozenset({"decrease font size", "make text smaller"}),
}


def match_text_size(goal: str) -> Direction | None:
    """Only a request in which every word is understood; anything extra goes to the model."""
    words = set(goal.lower().replace(".", " ").replace("!", " ").split())
    bigger, smaller = words & _BIGGER, words & _SMALLER
    if not words & _TEXT or bool(bigger) == bool(smaller):
        return None
    if words - _TEXT - _FILLER - bigger - smaller:
        return None
    return "bigger" if bigger else "smaller"


def open_text_size_step() -> WireStep:
    return WireStep(action="open_intent", label="Text size",
                    intent={"kind": "OPEN_SETTINGS", "action": TEXT_SIZE_PAGE})


def text_size_next(
    direction: Direction, snap: ScreenSnapshot, executed: list[dict[str, Any]]
) -> SettingMove | None:
    """The next move on the opened page. None: no such button here, the model takes over."""
    if any(past.get("action") == "tap" for past in executed):
        return SettingMove("done")
    if snap.package == SETTINGS_PACKAGE:
        for el in snap.elements:
            label = (el.desc or el.text or "").strip()
            if el.visible and el.clickable and label.lower() in _BUTTONS[direction]:
                return SettingMove("step", WireStep(action="tap", element_id=el.id, label=label))
    if sum(past.get("action") == "wait" for past in executed) < _PAGE_WAITS:
        return SettingMove("step", WireStep(action="wait"))
    return None
