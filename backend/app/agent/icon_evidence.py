"""What an icon without a name does, judged by its place and its neighbours.

The model says what it takes the icon for. That is believed only when the page supports it: the
place fits, nothing named does the same, and no other nameless icon fits as well. Icons that only
move through pages may be pressed; one that saves is asked for first; any other purpose is refused.
After the press the next page has to show what the icon was taken for.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Literal, NamedTuple

from app.agent.schemas import Element, ScreenSnapshot

Box = list[float]
_WIDEST, _TALLEST = 0.25, 0.12  # shares of the screen: anything larger is a panel
_HEADER = 0.14
_NO_ICONS = frozenset({"edit_text", "switch", "checkbox", "radio"})
_PURPOSE = re.compile(
    r"(?:the |an? )?(search|back|close|menu|clear|filter|save|tick|check ?mark|done)"
    r"(?: (?:icon|button|box|page|field|text|menu))*", re.IGNORECASE)
_SAME = {"tick": "save", "checkmark": "save", "check mark": "save", "done": "save"}
_MONEY_OR_CHAT = re.compile(
    r"[₹$€£]\s*\d|\b(?:pay|payment|checkout|order|buy|cart|send|message|call|otp|password|pin)\b",
    re.IGNORECASE)
_NAMED = {
    "search": r"\bsearch\b", "back": r"\b(?:back|navigate up)\b", "close": r"\b(?:close|dismiss)\b",
    "menu": r"\b(?:menu|navigation drawer|more options)\b", "clear": r"\bclear\b",
    "filter": r"\bfilters?\b", "save": r"\b(?:save|done)\b",
}


class IconVerdict(NamedTuple):
    verdict: Literal["allow", "confirm"]
    purpose: str


def _label(el: Element) -> str:
    return (el.text or el.desc or "").strip()


def _beside_a_field(box: Box, snap: ScreenSnapshot, *, filled: bool) -> bool:
    middle = (box[1] + box[3]) / 2
    return any(e.visible and e.role.value == "edit_text" and (bool(e.text) or not filled)
               and e.bounds_norm[1] - 0.02 <= middle <= e.bounds_norm[3] + 0.02
               and box[2] > e.bounds_norm[0] for e in snap.elements)


def _fits(purpose: str, box: Box, snap: ScreenSnapshot) -> bool:
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    places: dict[str, Callable[[], bool]] = {
        "search": lambda: y < _HEADER and x > 0.55,
        "back": lambda: y < _HEADER and x < 0.15,
        "menu": lambda: y < _HEADER and (x < 0.15 or x > 0.85),
        "close": lambda: x > 0.8 or (x < 0.15 and y < _HEADER),
        "clear": lambda: _beside_a_field(box, snap, filled=True) and x > 0.6,
        "filter": lambda: y < 0.3 and x > 0.6,
        "save": lambda: _beside_a_field(box, snap, filled=True) and x > 0.6,
    }
    return places[purpose]()


def _nameless_icons(snap: ScreenSnapshot) -> list[Element]:
    named_inside = {e.clickable_ancestor_id for e in snap.elements if _label(e)}
    found = []
    for e in snap.elements:
        left, top, right, bottom = e.bounds_norm
        if (e.visible and e.clickable and not e.disabled and not _label(e)
                and e.role.value not in _NO_ICONS and e.id not in named_inside
                and 0 < right - left <= _WIDEST and 0 < bottom - top <= _TALLEST):
            found.append(e)
    # The box around a named button says nothing new, and neither does a second box in one place.
    return [e for e in found if not any(
        _label(o) and o.clickable and _center_in(o.bounds_norm, e.bounds_norm) for o in snap.elements)]


def _center_in(inner: Box, outer: Box) -> bool:
    x, y = (inner[0] + inner[2]) / 2, (inner[1] + inner[3]) / 2
    return outer[0] <= x <= outer[2] and outer[1] <= y <= outer[3]


def icon_verdict(el: Element, claimed: str | None, snap: ScreenSnapshot) -> IconVerdict | None:
    """May this nameless icon be pressed for what the model takes it for? None: it may not."""
    said = _PURPOSE.fullmatch(" ".join((claimed or "").split()))
    if said is None or snap.sensitive:
        return None
    word = said.group(1).lower()
    purpose = _SAME.get(word, word)
    icons = _nameless_icons(snap)
    if el.id not in {e.id for e in icons} or not _fits(purpose, el.bounds_norm, snap):
        return None
    if any(e.visible and (e.clickable or e.clickable_ancestor_id or e.role.value == "edit_text")
           and re.search(_NAMED[purpose], _label(e), re.IGNORECASE) for e in snap.elements):
        return None  # a control with a name does the same: that one can be checked
    others = [e for e in icons if e.id != el.id and _fits(purpose, e.bounds_norm, snap)
              and not _center_in(e.bounds_norm, el.bounds_norm)]
    if others:
        return None
    if purpose != "save":
        return IconVerdict("allow", purpose)
    risky = any(e.visible and _MONEY_OR_CHAT.search(_label(e)) for e in snap.elements)
    return None if risky else IconVerdict("confirm", purpose)


def outcome_seen(purpose: str, before: str, after: ScreenSnapshot) -> bool:
    """Did the page do what this icon was taken for? [before] is the signature of the page before."""
    if purpose == "search":
        return after.keyboard_visible or any(
            e.visible and (e.role.value == "edit_text"
                           or re.search(_NAMED["search"], _label(e), re.IGNORECASE))
            for e in after.elements)
    if purpose in ("clear", "save"):
        return True  # the page may look the same: what follows is proven by the rule for "done"
    from app.agent.action_dead_ends import signature

    return signature(after) != before
