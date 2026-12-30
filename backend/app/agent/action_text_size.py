"""Makes the phone's text bigger or smaller by one step, without a model.

"Make the text bigger" opens the phone's own text size page and presses its "Increase font size"
button or moves a named slider. Android must report an actual change in font scale.
"""
from __future__ import annotations

from typing import Any, Literal

from app.agent.action_schemas import WireStep
from app.agent.action_settings import SETTINGS_PACKAGE, SettingMove, settings_row
from app.agent.schemas import Element, ScreenSnapshot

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


def size_changed(direction: Direction, before: float | None, snap: ScreenSnapshot) -> bool:
    if (before is None or snap.font_scale is None or snap.package != SETTINGS_PACKAGE
            or snap.sensitive or snap.keyboard_visible):
        return False
    return snap.font_scale > before if direction == "bigger" else snap.font_scale < before


_SCALES = (
    ("xxs", "xs", "s", "m", "l", "xl", "xxl", "xxxl"),
    ("smallest", "extra small", "small", "normal", "medium", "large", "extra large", "largest"),
)


def adjacent_size(direction: Direction, snap: ScreenSnapshot) -> Element | None:
    """An ordered row of size buttons. Never infer a size from a position alone."""
    buttons = [e for e in snap.elements if e.visible and e.role.value in {"button", "radio"}
               and e.clickable and e.checked is not None]
    if len(buttons) < 3 or snap.truncated or sum(bool(e.checked) for e in buttons) != 1:
        return None
    buttons.sort(key=lambda e: e.bounds_norm[0])
    names = [(e.desc or e.text or "").strip().casefold() for e in buttons]
    scale = next((scale for scale in _SCALES if all(n in scale for n in names)), None)
    if scale is None or len(set(names)) != len(names):
        return None
    ranks = [scale.index(n) for n in names]
    if ranks != sorted(ranks) or any(a.bounds_norm[2] > b.bounds_norm[0]
                                    for a, b in zip(buttons, buttons[1:])):
        return None
    if max(e.bounds_norm[1] for e in buttons) >= min(e.bounds_norm[3] for e in buttons):
        return None
    current = next(i for i, e in enumerate(buttons) if e.checked)
    index = current + (1 if direction == "bigger" else -1)
    if 0 <= index < len(buttons) and not buttons[index].disabled:
        return buttons[index]
    return None


def text_size_next(
    direction: Direction, snap: ScreenSnapshot, executed: list[dict[str, Any]], before: float | None = None
) -> SettingMove | None:
    if snap.sensitive or snap.keyboard_visible:
        return SettingMove("unsure")
    if size_changed(direction, before, snap):
        return SettingMove("done")
    waits = 0
    for step in reversed(executed):
        if step.get("action") != "wait":
            break
        waits += 1
    wait = SettingMove("step", WireStep(action="wait"))
    # A checked size can be a preview. Leave the named editor once to apply it.
    last = next((s for s in reversed(executed) if s.get("action") != "wait"), {})
    selected = str(last.get("label", "")).casefold()
    if (snap.package == SETTINGS_PACKAGE and last.get("action") == "tap"
            and any(selected in scale for scale in _SCALES)
            and any(e.visible and not e.in_list and e.bounds_norm[1] < 0.25
                    and (e.text or "").casefold() in {"text size", "font size"} for e in snap.elements)):
        checked = [e for e in snap.elements if e.visible and e.role.value in {"button", "radio"}
                   and e.checked is True]
        if len(checked) == 1 and (checked[0].desc or checked[0].text or "").casefold() == selected:
            return SettingMove("step", WireStep(action="back"))
    if any(str(s.get("action")).startswith("slider_") or
           str(s.get("label", "")).lower() in _BUTTONS[direction] or
           (s.get("action") == "tap" and any(str(s.get("label", "")).lower() in scale
                                               for scale in _SCALES)) for s in executed):
        return wait if waits < _PAGE_WAITS else SettingMove("unsure")
    if snap.package == SETTINGS_PACKAGE:
        if before is not None:
            buttons = [e for e in snap.elements if e.visible and e.clickable and
                       (e.desc or e.text or "").strip().lower() in _BUTTONS[direction]]
            if len(buttons) == 1 and not buttons[0].disabled:
                button = buttons[0]
                return SettingMove("step", WireStep(action="tap", element_id=button.id,
                                                      label=button.desc or button.text))
            names = {"text size", "font size"}
            title = any(e.visible and not e.in_list and e.bounds_norm[1] < 0.25
                        and (e.text or "").lower() in names for e in snap.elements)
            if title and (choice := adjacent_size(direction, snap)) is not None:
                return SettingMove("step", WireStep(action="tap", element_id=choice.id,
                                                      label=choice.desc or choice.text))
            sliders = [e for e in snap.elements if e.visible and e.role.value == "slider"]
            if title and len(sliders) == 1 and not sliders[0].disabled:
                action = "slider_up" if direction == "bigger" else "slider_down"
                return SettingMove("step", WireStep(action=action, element_id=sliders[0].id,
                                                      label="Text size"))
            if not any(s.get("action") == "tap" for s in executed):
                row = settings_row(snap, names)
                if row:
                    return SettingMove("step", row)
                if (snap.can_scroll_down and not title and waits and
                        sum(s.get("action") == "scroll_down" for s in executed) < 3):
                    return SettingMove("step", WireStep(action="scroll_down"))
    return wait if waits < _PAGE_WAITS else None
