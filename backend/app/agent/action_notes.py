"""Writes a note on the phone's own notes app, without a model.

The app may open on its list, on an old note, or on its search page: "Navigate up" leads back to the
list. The note is typed once, and is done only when the page shows it.
"""
from __future__ import annotations

import re
from typing import Any

from app.agent.action_schemas import WireStep
from app.agent.action_settings import SettingMove
from app.agent.schemas import Element, ScreenSnapshot

# The phone opens its own maker's notes app when Google Keep is not installed.
NOTES_APP = "com.google.android.keep"
_NOTES_PACKAGES = frozenset({NOTES_APP, "com.samsung.android.app.notes"})
_NOTE = re.compile(
    r"(?:please )?(?:make|write|create|take|add)(?: me)?(?: a| the)?(?: new| quick)? note"
    r"(?: saying|(?: that|which) says|:)\s*(?P<words>.+)", re.IGNORECASE)
_NEW = frozenset({"create note", "new note", "new text note", "take a note", "create a note"})
_UP = frozenset({"navigate up", "back"})
_BODY = frozenset({"", "note"})
_WAITS = 2
_WAYS_UP = 3
_NEW_TAPS = 2
_COMPARED = 60  # the phone sends at most 80 characters of a field
MAX_NOTE = 300


def match_note(goal: str) -> str | None:
    """The words of the note, only when the whole goal is to write it."""
    m = _NOTE.fullmatch(" ".join(goal.split()))
    words = m.group("words").strip(" .\"'“”") if m else ""
    return words if 0 < len(words) <= MAX_NOTE else None


def open_notes_step() -> WireStep:
    return WireStep(action="open_app", package=NOTES_APP)


def _label(el: Element) -> str:
    return " ".join((el.text or el.desc or "").split()).lower()


def _shows(words: str, field: Element) -> bool:
    """The field holds the note. The phone hides numbers and addresses: not compared."""
    plain = " ".join(words.lower().split())
    start = re.split(r"\S*[\d@]", plain, maxsplit=1)[0][:_COMPARED].strip()
    return start in _label(field) if start else bool(_label(field))


def notes_next(
    words: str, snap: ScreenSnapshot, executed: list[dict[str, Any]]
) -> SettingMove | None:
    """The next move in the notes app. None: this page is not known here, the model takes over."""
    done = [str(s.get("action")) for s in executed]
    opened = sum(str(s.get("label") or "").lower() in _NEW for s in executed)
    waits = next((i for i, a in enumerate(reversed(done)) if a != "wait"), len(done))
    wait = SettingMove("step", WireStep(action="wait")) if waits < _WAITS else None
    if snap.package not in _NOTES_PACKAGES:
        return wait
    fields = [e for e in snap.elements if e.visible and e.role.value == "edit_text"]
    if "type_text" in done:
        # Typed once and never again, whatever the page shows.
        return SettingMove("done") if any(_shows(words, e) for e in fields) else (
            wait or SettingMove("unsure"))
    pressable = [e for e in snap.elements if e.visible and e.clickable]
    new = next((e for e in pressable if _label(e) in _NEW), None)
    if new is not None:
        if opened >= _NEW_TAPS:
            return None
        return SettingMove("step", WireStep(action="tap", element_id=new.id,
                                            label=new.text or new.desc))
    body = next((e for e in fields if _label(e) in _BODY), None)
    if body is not None and opened:  # an empty page that was open already is an old note
        return SettingMove("step", WireStep(action="type_text", element_id=body.id, text=words,
                                            label=body.text or body.desc or ""))
    up = next((e for e in pressable if _label(e) in _UP), None)
    if up is not None and done.count("tap") < _WAYS_UP:
        return SettingMove("step", WireStep(action="tap", element_id=up.id,
                                            label=up.text or up.desc))
    return wait
