"""Makes the screen brighter or dimmer by moving the phone's own slider, without a model.

The phone moves the slider through its accessibility service and answers DONE only when the slider's
own value changed the asked way, so nothing is guessed from a swipe.
"""
from __future__ import annotations

from typing import Any, Literal

from app.agent.action_schemas import WireStep
from app.agent.action_settings import SETTINGS_PACKAGE, SettingMove
from app.agent.schemas import ScreenSnapshot

DISPLAY_PAGE = "android.settings.DISPLAY_SETTINGS"
_PAGE_WAITS = 2

Way = Literal["up", "down"]

_SCREEN = frozenset({"screen", "display"})
_BRIGHTER = frozenset({"brighter"})
_DIMMER = frozenset({"dimmer", "dim"})
_MORE = frozenset({"increase", "raise", "up", "higher", "more"})
_LESS = frozenset({"decrease", "reduce", "lower", "down", "less"})
_FILLER = frozenset({
    "make", "the", "my", "of", "on", "phone", "phones", "mobile", "please", "a", "bit", "little",
    "can", "you", "turn", "this",
})
# "The screen is dim" complains, "dim the screen" asks: these need an order around them.
_ORDER_OR_STATE = frozenset({"dim", "less", "more"})


def match_brightness(goal: str) -> Way | None:
    """Only a request in which every word is understood; anything extra goes to the model."""
    said = goal.lower().replace(".", " ").replace("!", " ").split()
    words = set(said)
    named = "brightness" in words
    if not named and not words & _SCREEN:
        return None
    up = words & (_BRIGHTER | _MORE if named else _BRIGHTER)
    down = words & (_DIMMER | _LESS if named else _DIMMER)
    if bool(up) == bool(down) or words - _SCREEN - _FILLER - up - down - {"brightness"}:
        return None
    if (up | down) <= _ORDER_OR_STATE and "make" not in words and said[0] not in _ORDER_OR_STATE:
        return None
    return "up" if up else "down"


def open_brightness_step() -> WireStep:
    return WireStep(action="open_intent", label="Display",
                    intent={"kind": "OPEN_SETTINGS", "action": DISPLAY_PAGE})


def brightness_next(
    way: Way, snap: ScreenSnapshot, executed: list[dict[str, Any]]
) -> SettingMove | None:
    """The next move on the Display page. None: no such row here, the model takes over."""
    if any(str(past.get("action")).startswith("slider_") for past in executed):
        return SettingMove("done")
    if snap.package == SETTINGS_PACKAGE:
        rows = [e for e in snap.elements if e.visible
                and "brightness" in {(t or "").strip().lower() for t in (e.text, e.desc)}]
        if rows:
            # The row holds the slider; its title is a smaller element inside it.
            row = max(rows, key=lambda e: e.bounds_norm[3] - e.bounds_norm[1])
            return SettingMove("step", WireStep(
                action="slider_up" if way == "up" else "slider_down",
                element_id=row.id, label="Brightness"))
    if sum(past.get("action") == "wait" for past in executed) < _PAGE_WAITS:
        return SettingMove("step", WireStep(action="wait"))
    return None
