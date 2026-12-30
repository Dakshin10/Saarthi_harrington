"""Moves one of the phone's own sliders, brightness or ringtone volume, without a model.

The phone moves the slider through its accessibility service (in guide mode the user slides it) and
answers DONE only when the slider's own value changed the asked way, so nothing is guessed from a
swipe.
"""
from __future__ import annotations

from typing import Any, Literal

from app.agent.action_schemas import WireStep
from app.agent.action_settings import SETTINGS_PACKAGE, SettingMove, settings_row
from app.agent.schemas import Element, ScreenSnapshot

DISPLAY_PAGE = "android.settings.DISPLAY_SETTINGS"
SOUND_PAGE = "android.settings.SOUND_SETTINGS"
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

_RING = frozenset({"ring", "ringing", "ringer", "ringtone", "ringtones"})
_LOUDER = _MORE | {"louder"}
_QUIETER = _LESS | {"quieter", "softer"}
_VOLUME_FILLER = _FILLER | {"sound", "volume", "tone", "level"}
_UNDER = 0.03  # a volume slider starts right under its name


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


def match_ring_volume(goal: str) -> Way | None:
    """"Make the ringing sound louder". The other volumes are left to the model."""
    words = set(goal.lower().replace(".", " ").replace("!", " ").split())
    up, down = words & _LOUDER, words & _QUIETER
    if not words & _RING or bool(up) == bool(down) or words - _RING - _VOLUME_FILLER - up - down:
        return None
    return "up" if up else "down"


def open_ring_volume_step() -> WireStep:
    return WireStep(action="open_intent", label="Sound",
                    intent={"kind": "OPEN_SETTINGS", "action": SOUND_PAGE})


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
        if snap.keyboard_visible or snap.sensitive:
            return SettingMove("unsure")
        sliders = [e for e in snap.elements if e.visible and e.role.value == "slider"]
        if any(e.visible and not e.in_list and e.bounds_norm[1] < 0.25
               and (e.text or "").lower() in {"brightness", "brightness level"} for e in snap.elements):
            if len(sliders) != 1 or sliders[0].disabled:
                return _wait_for_page(executed)
            return SettingMove("step", WireStep(action="slider_up" if way == "up" else "slider_down",
                                                  element_id=sliders[0].id, label="Brightness"))
        row = settings_row(snap, {"brightness level"})
        if row and not any(s.get("action") == "tap" for s in executed):
            return SettingMove("step", row)
        rows = [e for e in snap.elements if e.visible
                and "brightness" in {(t or "").strip().lower() for t in (e.text, e.desc)}]
        if rows:
            # The row holds the slider; its title is a smaller element inside it.
            row = max(rows, key=lambda e: e.bounds_norm[3] - e.bounds_norm[1])
            return SettingMove("step", WireStep(
                action="slider_up" if way == "up" else "slider_down",
                element_id=row.id, label="Brightness"))
    return _wait_for_page(executed)


def _wait_for_page(executed: list[dict[str, Any]]) -> SettingMove | None:
    if sum(past.get("action") == "wait" for past in executed) < _PAGE_WAITS:
        return SettingMove("step", WireStep(action="wait"))
    return None


def _named(name: str, snap: ScreenSnapshot) -> Element | None:
    return next((e for e in snap.elements
                 if e.visible and (e.text or e.desc or "").strip().lower() == name), None)


def _slider_under(name: Element, snap: ScreenSnapshot) -> Element | None:
    """A volume slider carries only its value ("50"); its name is the text right above it."""
    return next((e for e in snap.elements
                 if e.visible and e is not name and (e.desc or e.text or "").strip().isdigit()
                 and abs(e.bounds_norm[1] - name.bounds_norm[3]) < _UNDER), None)


def ring_volume_next(
    way: Way, snap: ScreenSnapshot, executed: list[dict[str, Any]]
) -> SettingMove | None:
    """The next move from the Sounds page to the ringtone slider on the Volume page."""
    if any(str(past.get("action")).startswith("slider_") for past in executed):
        return SettingMove("done")
    if snap.package == SETTINGS_PACKAGE:
        name = _named("ringtone", snap)
        slider = _slider_under(name, snap) if name is not None else None
        if slider is not None:
            return SettingMove("step", WireStep(
                action="slider_up" if way == "up" else "slider_down",
                element_id=slider.id, label="Ringtone"))
        row = _named("volume", snap)
        pressable = row.clickable or row.clickable_ancestor_id if row is not None else None
        if row is not None and pressable:
            target = row.id if row.clickable else row.clickable_ancestor_id
            return SettingMove("step", WireStep(action="tap", element_id=target, label="Volume"))
    return _wait_for_page(executed)
