"""Booking a ride: Saarthi brings the user to the rides and their prices, and stops there.

General for every ride app: the page is known by several fares on it, never by an app's name.
"""
from __future__ import annotations

import re

from app.agent.schemas import ScreenSnapshot

_RIDE = r"(?:taxi|cab|auto(?: ?rickshaw)?|rickshaw|bike|ride|car)"
_RIDE_APP = r"(?:uber|ola|rapido|red ?taxi|namma yatri)"
_RIDE_GOAL = re.compile(
    rf"\b(?:book|get|call|find|order|need|want)\b.*\b(?:{_RIDE}|{_RIDE_APP})\b"
    rf"|\b(?:take|drop) (?:me|us)\b|\bgo to\b.*\b{_RIDE_APP}\b", re.IGNORECASE)
_OTHER_GOAL = re.compile(r"\b(?:history|past|previous|last|cancel|my (?:rides?|trips?)|service|repair|"
                         r"insurance|rental)\b", re.IGNORECASE)
_PRICE = re.compile(r"(?:₹|\brs\.?)\s*\d", re.IGNORECASE)
_FARE = re.compile(r"\bfare\b|\bdrop[- ]?off\b", re.IGNORECASE)
_LOOKS = 4  # each look is a "wait" on the phone, about a second
_ENOUGH = 2  # one fare may be an advert or a ride that is already chosen


def ride_options_shown(goal: str, snap: ScreenSnapshot) -> bool:
    """The user asked for a ride, and this page lists rides with their fares."""
    if not _RIDE_GOAL.search(goal) or _OTHER_GOAL.search(goal):
        return False
    lines = (f"{e.text or ''} {e.desc or ''}" for e in snap.elements if e.visible)
    return sum(bool(_PRICE.search(t) and _FARE.search(t)) for t in lines) >= _ENOUGH


def fares_missing(goal: str, snap: ScreenSnapshot) -> bool:
    """The user asked for a ride, and this page shows no price yet.

    Ride apps draw their "Book" button before the prices are there. Sending the user to the button
    then would be a hand-off to a page that says nothing.
    """
    if not _RIDE_GOAL.search(goal) or _OTHER_GOAL.search(goal):
        return False
    return not any(_PRICE.search(f"{e.text or ''} {e.desc or ''}")
                   for e in snap.elements if e.visible)


def looks_left(executed: list[dict[str, str]]) -> bool:
    """Whether to wait for the prices once more."""
    last = executed[-_LOOKS:]
    return len(last) < _LOOKS or any(s["action"] != "wait" for s in last)
