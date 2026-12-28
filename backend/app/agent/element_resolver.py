"""Finds the one element that a plain name means, without a model.

It answers only when exactly one control fits. Two that fit, a greyed-out one, a nameless one, a
button that sends, pays or deletes, or an address row: None, and the model or the user decides.
Nothing here knows an app, a page or a place on the screen.
"""
from __future__ import annotations

import re

from app.agent.schemas import Element, ScreenSnapshot
from app.safety.addresses import address_choice
from app.safety.policy import FINAL_BUTTON

# "Comments 12K", "Comments. 5,204", "Comments (31)": a counter after the name changes nothing.
_COUNTER = re.compile(r"[\s.,:()•·-]*\d[\d.,]*\s*(?:k|m|b|lakh|crore)?\)?\W*$", re.IGNORECASE)
_RISKY = re.compile(
    r"\b(?:send|post|publish|share|pay|buy|order|book|delete|remove|install|uninstall|call|"
    r"subscribe|confirm|submit|allow|accept|agree)\b", re.IGNORECASE)


def plain_name(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


def _names_of(el: Element) -> set[str]:
    names = set()
    for text in (el.text, el.desc):
        if text and text.strip():
            names |= {plain_name(text), plain_name(_COUNTER.sub("", text))}
    return names - {""}


def _pressable(el: Element, by_id: dict[str, Element]) -> Element | None:
    if el.clickable:
        return el
    box = by_id.get(el.clickable_ancestor_id or "")
    return box if box is not None and box.clickable else None


# Words around a name that change nothing: "Open navigation menu", "Your profile".
_FILLER = frozenset({"open", "show", "view", "go", "to", "the", "your", "my", "more", "and"})
_UNDOES = frozenset({"close", "hide", "search", "clear", "back", "exit", "leave", "reset", "log",
                     "sign", "disable", "stop"})


def is_called(name: str, shown: str, *, loosely: bool = False) -> bool:
    """[shown] is [name], or [loosely] has one more word: "Account settings" for "Settings"."""
    wanted, there = plain_name(name).split(), plain_name(shown).split()
    if not wanted or wanted == there:
        return bool(wanted)
    more = set(there) - set(wanted)
    return (loosely and set(wanted) <= set(there) and not more & _UNDOES
            and len(more - _FILLER) <= 1)


def resolve(name: str, snap: ScreenSnapshot, *, loosely: bool = False) -> Element | None:
    """The named element whose press means [name], when there is exactly one."""
    wanted = plain_name(name)
    if not wanted or snap.sensitive or _RISKY.search(wanted) or FINAL_BUTTON.search(name):
        return None
    by_id = {e.id: e for e in snap.elements}
    found: dict[str, Element] = {}
    for el in snap.elements:
        if not el.visible or el.disabled or el.role.value == "edit_text":
            continue
        names = _names_of(el)
        if wanted not in names and not (loosely and any(
                is_called(wanted, n, loosely=True) and not _RISKY.search(n) for n in names)):
            continue
        target = _pressable(el, by_id)
        if target is None:
            continue
        if target.disabled:
            return None
        found.setdefault(target.id, el)
    if len(found) != 1:
        return None
    el = next(iter(found.values()))
    if address_choice(el.id, el.text or el.desc, [e.model_dump() for e in snap.elements]):
        return None
    return el


def resolve_field(topic: str, snap: ScreenSnapshot) -> Element | None:
    """The one text field that is about [topic] ("comment": "Add a comment…")."""
    if snap.sensitive:
        return None
    fields = [e for e in snap.elements
              if e.visible and not e.disabled and e.role.value == "edit_text"]
    stem = plain_name(topic).removesuffix("s")
    fits = [e for e in fields if stem and any(stem in n.split() or stem + "s" in n.split()
                                              for n in _names_of(e))]
    return fits[0] if len(fits) == 1 else None
