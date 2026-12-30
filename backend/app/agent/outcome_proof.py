"""When a run may say "done": one rule for Action and Guide.

The model has to name the element on the screen that proves it, and the element has to fit the
request. What cannot be checked here is said to the user as "I cannot tell", never as success.
"""
from __future__ import annotations

import hashlib
import re

from app.agent.action_rides import fares_missing
from app.agent.action_schemas import ActionDecision, ActionRun
from app.agent.intent_fidelity import extract_direction
from app.agent.schemas import Element, ScreenSnapshot

# A button that would finish the task is still there: the task is not finished.
_STILL_TO_PRESS = re.compile(
    r"\W*(?:save|send|submit|post|create|set|apply|confirm|done|add|ok|okay|continue|next|update)\W*",
    re.IGNORECASE)
_MAKES_SOMETHING = re.compile(
    r"\b(?:create|add|new|schedule|write|remind)\b|\bmake (?:a|an)\b"
    r"|\bset\b.*\b(?:alarm|timer|reminder|event)\b", re.IGNORECASE)
_LEAVES_THE_APP = re.compile(
    r"\b(?:close|exit|quit|leave|uninstall|remove|delete|home|stop)\b", re.IGNORECASE)
_PAGES_KEPT = 4
_LABELS_KEPT = 160


def _label(el: Element) -> str:
    return " ".join((el.text or el.desc or "").split())


def _mark(text: str) -> str:
    """A short hash: what a page said is private, and only equality matters."""
    return hashlib.sha256(text.casefold().encode()).hexdigest()[:10]


def remember_first_look(run: ActionRun, snap: ScreenSnapshot) -> None:
    """What each app showed when the run first met it, for [not_proven]."""
    if snap.package in run.first_look or len(run.first_look) >= _PAGES_KEPT or not snap.elements:
        return
    marks = [_mark(_label(e)) for e in snap.elements if _label(e)][:_LABELS_KEPT]
    run.first_look = {**run.first_look, snap.package: marks}


_ON_OFF = re.compile(r"\b(?:on|off)\b", re.IGNORECASE)
_SWITCHES = re.compile(
    r"\b(?:(?:turn|switch|shut|put|keep|leave)(?:ed|ing)?\b(?! to\b)|enable|disable)|\b(?:on|off)\W*$"
    r"|\b(?:on|off) (?:please|now|again|for (?:me|now))\b", re.IGNORECASE)


def asked_state(goal: str, package: str) -> str | None:
    """"on" or "off" when the goal is to switch something.

    "Search for a compass on Galaxy Store" switches nothing on: there "on" only says where.
    """
    # "Turn on notifications on Zomato": the second one belongs to the name of the open app.
    goal = re.sub(r"\bon (?:the )?(\w{3,})",
                  lambda m: " " if m.group(1).lower() in package.lower() else m.group(0),
                  goal, flags=re.IGNORECASE)
    if _ON_OFF.search(goal) and not _SWITCHES.search(goal):
        goal = _ON_OFF.sub(" ", goal)
    direction = extract_direction(goal)
    return direction if direction in ("on", "off") else None


_SWITCH_ROLES = frozenset({"switch", "checkbox", "radio"})
_MIN_WORD = 3


def _is_switch(el: Element) -> bool:
    """The phone sends checked=False for plain texts too: only a real switch can show "off"."""
    return el.checked is not None and (el.checked or el.role.value in _SWITCH_ROLES)


def _switch_beside(el: Element, snap: ScreenSnapshot) -> Element | None:
    """The switch on the same line as this label."""
    middle = (el.bounds_norm[1] + el.bounds_norm[3]) / 2
    return next((e for e in snap.elements if e.visible and _is_switch(e)
                 and e.bounds_norm[1] <= middle <= e.bounds_norm[3]), None)


def _state_in_words(proof: Element, goal: str, snap: ScreenSnapshot) -> bool | None:
    """The one "On" or "Off" written in the row of [proof], when the goal names that row."""
    row_id = proof.clickable_ancestor_id or proof.id
    row = [_label(e).casefold() for e in snap.elements
           if e.visible and row_id in (e.id, e.clickable_ancestor_id) and _label(e)]
    states = [text for text in row if text in ("on", "off")]
    said = set(re.findall(r"\w+", goal.casefold()))
    named = any(len(word) >= _MIN_WORD and word in said
                for text in row if text not in ("on", "off") for word in re.findall(r"\w+", text))
    return states[0] == "on" if named and len(states) == 1 else None


def _switch_is_wrong(proof: Element, direction: str, goal: str, snap: ScreenSnapshot) -> str | None:
    switch = proof if _is_switch(proof) else _switch_beside(proof, snap)
    state = switch.checked if switch is not None else _state_in_words(proof, goal, snap)
    if state is None:
        return "for an on/off goal, done needs the element_id of the switch itself"
    if state != (direction == "on"):
        return f"the switch '{_label(proof)}' does not show what the goal asks yet"
    return None


def not_proven(run: ActionRun, decision: ActionDecision, snap: ScreenSnapshot) -> str | None:
    """Why the model's "done" is not accepted, or None when the screen shows it."""
    proof = next((e for e in snap.elements if e.id == decision.element_id and e.visible), None)
    if proof is None:
        return "done needs the element_id of the element on this screen that proves it"
    direction = asked_state(run.goal, snap.package)
    if direction is not None:
        return _switch_is_wrong(proof, direction, run.goal, snap)
    label = _label(proof)
    if not label and proof.checked is None:
        return f"element '{proof.id}' has no text, so it proves nothing"
    if run.mode == "action" and fares_missing(run.goal, snap):
        return "the rides and their prices are not on the screen yet: wait, or go on"
    if ("launcher" in snap.package and run.app_package is not None
            and not _LEAVES_THE_APP.search(run.goal)):
        return "this is the home screen: the app that the goal names is not open"
    pressable = proof.clickable or proof.role.value in ("button", "image_button")
    if pressable and _STILL_TO_PRESS.fullmatch(label):
        return f"'{label}' is a button that is still to be pressed, so the goal is not complete"
    if (_MAKES_SOMETHING.search(run.goal) and proof.checked is None
            and _mark(label) in run.first_look.get(snap.package, [])):
        return (f"'{label}' was already there before anything was done. Name what is new, or go on "
                "with the task")
    return None


def stopwatch_open(goal: str, snap: ScreenSnapshot) -> bool | None:
    """An unselected tab on a different Clock page is not the stopwatch."""
    if not re.fullmatch(r"(?:please )?(?:open|show|go to) (?:the )?stopwatch(?: in (?:the )?clock(?: app)?)?[.?!]?",
                        goal.strip(), re.I):
        return None
    if snap.sensitive or not clock_package(snap.package):
        return False
    words = {_label(e).casefold() for e in snap.elements if e.visible}
    return "stopwatch" in words and "start" in words and "pause" not in words and any(
        re.fullmatch(r"0{1,2}[:.]00(?:[:.]00){0,2}", t) for t in words
    )


def clock_package(package: str) -> bool:
    return package in {"com.android.deskclock", "com.google.android.deskclock",
                       "com.sec.android.app.clockpackage", "com.bbk.alarmclock"}


def alarm_enabled(snap: ScreenSnapshot, hour: int, minute: int) -> bool:
    """A single matching active alarm row. Neither a picker nor a launch receipt suffices."""
    if snap.sensitive or not clock_package(snap.package):
        return False
    times = {f"{hour:02}:{minute:02}", f"{hour}:{minute:02}",
             f"{hour % 12 or 12}:{minute:02}{'am' if hour < 12 else 'pm'}"}
    shown = [e for e in snap.elements if e.visible]
    if any(_label(e).lower() in {"save", "cancel", "ok"} for e in shown):
        return False
    for e in shown:
        if _label(e).casefold().replace(" ", "") not in times or e.role.value == "edit_text":
            continue
        row = e.clickable_ancestor_id or e.id
        switches = [s for s in shown if s.role.value in {"switch", "checkbox"}
                    and row in (s.id, s.clickable_ancestor_id)]
        if len(switches) == 1 and switches[0].checked is True:
            return True
    return False
