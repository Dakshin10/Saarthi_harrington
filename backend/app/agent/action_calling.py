"""Phone calls without a model call: "Call Nihil" finds the person in Contacts.

Saarthi opens Contacts, searches the name and opens the one person who fits. It stops there: the
user presses the call button. Two people who fit end in a question. Returns None when the screen is
not one it knows, and the model takes over.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from app.agent.action_schemas import WireStep
from app.agent.person_names import best_names, spoken_name
from app.agent.schemas import Element, ScreenSnapshot

CONTACTS = "com.samsung.android.app.contacts"  # PhoneApps.kt opens the phone's own one instead
_CONTACT_APPS = frozenset({CONTACTS, "com.google.android.contacts", "com.android.contacts"})

_GOAL = re.compile(
    r"^(?:please\s+|can you\s+|could you\s+)?(?:(?:make|place)\s+a\s+(?:phone\s+)?call\s+to|"
    r"(?:phone|ring|dial|call|khol|kol|cole|kall)(?:\s+up)?)\s+"
    r"(?P<who>[^\W\d_][\w'.-]*(?:\s+[^\W\d_][\w'.-]*){0,3}?)(?:\s+(?:now|please))*\s*[.!?]*$",
    re.IGNORECASE)
# Another kind of call, or not a person in Contacts.
_NOT_A_PERSON = re.compile(
    r"\b(?:whats\s?app|video|telegram|meet|on|in|via|using|and|then|me|back|him|her|them|someone|"
    r"history|settings?|log|recording|forwarding|waiting|ambulance|police|emergency|doctor|"
    r"hospital|app)\b", re.IGNORECASE)
_MISHEARD = re.compile(r"(?:khol|kol|cole|kall)\b", re.IGNORECASE)
_APP = re.compile(r"\b(?:youtube|instagram|spotify|maps?|chrome|play|store|settings?|camera|"
                  r"gallery|photos?|messages?|contacts?|phone|calculator|calendar|clock|gmail|google|"
                  r"facebook|browser|notes?|files?|music|do|karo)\b", re.IGNORECASE)
_CARD_HEIGHT = 0.2
_SEARCH = ("search", "search contacts")


@dataclass(frozen=True)
class CallMove:
    """One step, a finished search, or the reason the user has to choose."""

    step: WireStep | None = None
    found: str | None = None
    ask: Literal["which_person", "no_contact"] | None = None


def parse_call_goal(goal: str) -> str | None:
    """Who to call, or None when this is not a plain call to a person."""
    m = _GOAL.match(" ".join(goal.split()))
    if m is None or _NOT_A_PERSON.search(m.group("who")):
        return None
    # Speech recognition writes "Khol" for "Call"; with an app it is Hindi for "open".
    if _MISHEARD.match(goal.strip()) and _APP.search(m.group("who")):
        return None
    return spoken_name(m.group("who")) or None


def open_contacts_step() -> WireStep:
    return WireStep(action="open_app", package=CONTACTS)


def _clean(text: str | None) -> str:
    raw = "".join(c for c in text or "" if unicodedata.category(c) != "Cf")
    return " ".join(raw.split())


def _label(el: Element) -> str:
    return _clean(el.text) or _clean(el.desc)


def _card_open(row: Element, shown: list[Element]) -> bool:
    """The Call button of this person is right below the name."""
    return any(_label(e).lower() == "call"
               and 0 < e.bounds_norm[1] - row.bounds_norm[1] < _CARD_HEIGHT for e in shown)


def calling_next(who: str, snap: ScreenSnapshot, *, opened: str | None, waits: int
                 ) -> CallMove | None:
    """[opened] is the contact already pressed in this run, if any."""
    if snap.package not in _CONTACT_APPS:
        return None
    shown = [e for e in snap.elements if e.visible]
    if opened is not None:
        if any(_label(e).lower() == "call" for e in shown):
            return CallMove(found=opened)
        return CallMove(WireStep(action="wait")) if waits < 2 else None
    field = next((e for e in shown if e.role.value == "edit_text"), None)
    if field is None:
        button = next((e for e in shown if _label(e).lower() in _SEARCH
                       and (e.clickable or e.clickable_ancestor_id)), None)
        if button is None:
            return None
        return CallMove(WireStep(action="tap", element_id=button.id, label=_label(button)))
    typed = _clean(field.text).lower()
    short = who[:2].lower()
    if typed not in (who.lower(), short):
        return CallMove(WireStep(action="type_text", element_id=field.id, text=who))
    names = [e for e in shown if e.role.value != "edit_text" and _clean(e.text)]
    fitting = best_names([_clean(e.text) for e in names], who)
    if not fitting:
        if waits < 1:
            return CallMove(WireStep(action="wait"))
        if typed != short:  # the name may be spelt differently: look at similar ones
            return CallMove(WireStep(action="type_text", element_id=field.id, text=short))
        return CallMove(WireStep(action="wait")) if waits < 2 else CallMove(ask="no_contact")
    rows = [e for e in names if _clean(e.text) in fitting]
    if len({(round(e.bounds_norm[1], 2)) for e in rows}) > 1:
        return CallMove(ask="which_person")
    person = _clean(rows[0].text)
    if _card_open(rows[0], shown):  # open from the last request; a tap would close it
        return CallMove(found=person)
    return CallMove(WireStep(action="tap", element_id=rows[0].id, label=person))
