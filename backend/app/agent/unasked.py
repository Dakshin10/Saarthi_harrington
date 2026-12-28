"""Buttons that start something at once, and whether the request has a word for it."""

from __future__ import annotations

import re

from app.agent.action_schemas import ActionRun

# A press on one of these changes something at once. It needs a word for it in the request.
_STARTS = {
    "start": "start begin run",
    "stop": "stop end",
    "record": "record",
    "create": "create make new",
    "add": "add",
    "save": "save",
    "reset": "reset",
    "delete": "delete remove clear",
    "remove": "remove delete",
    "clear": "clear delete remove",
    "subscribe": "subscribe",
    "follow": "follow",
    "install": "install",
    "uninstall": "uninstall remove",
    "like": "like",
}


def nobody_asked(label: str, run: ActionRun) -> bool:
    """A button like "Start" or "Add", with no word for it in the request."""
    first = next(iter(re.findall(r"[a-z]+", label.casefold())), "")
    if first not in _STARTS:
        return False
    said = set(re.findall(r"\w+", " ".join((run.goal, run.spoken or "")).casefold()))
    return not said & set(_STARTS[first].split())
