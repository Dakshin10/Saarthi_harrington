"""One step decided by Sico-GUI (`LLM_PROVIDER=sico`).

Sico sees well and knows when a page is the right one, but it does not know that "Kavitha" is
"Kavitha Garden Club", and once it turned off a switch that was already as wanted. Android
knows both. So the names and switches that fit the request are told to it, and its answer is
turned into the decision that Gemini returns. All checks after that are the usual ones: valid
target, proof of "done", dead ends, safety, and the phone's own checks.

The picture comes over the USB cable (adb), because the server and the model run on the same
computer. It is asked for only here, never for a private page, and it is not stored.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.agent import route_hint
from app.agent.action_schemas import ActionRun
from app.agent.guide_wording import guide_app_name
from app.agent.intent_fidelity import extract_direction
from app.agent.prompts.sanitization import sanitize_untrusted_text
from app.agent.schemas import Element, ScreenSnapshot
from app.agent.unasked import nobody_asked
from app.core import debug_trace
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import budget
from app.llm.ollama import write_row
from app.llm.pick_model import said_by_user

log = get_logger(__name__)

NOT_THERE: dict[str, Any] = {"action": "tap", "element_id": None}
_NOT_SURE = "I am not sure which button to press here. Can you tell me in other words?"
_SHOT_SECONDS = 5
_NAMES_TOLD = 6
_NAME_LENGTH = 80
_STEPS_TOLD = 5
_JPEG_QUALITY = 85
_SCALE = 1000  # Sico writes places as 0 to 1000 of the picture
_MIN_WORD = 3
_FULL_PAGE = 4
_KEYBOARD_TOP = 0.6
_ROW = 0.02  # a switch and its name are on one line
_TOOL_CALL = re.compile(r"<tool_call>\s*(\{.*\})\s*</tool_call>", re.DOTALL)
_SUMMARY = re.compile(r"<summary>(.*?)</summary>", re.DOTALL)
_COMMON = frozenset(
    "the and for with open turn off show find please phone app settings setting page this that you "
    "your chat message msg send use using which what most from into then start new all are how can "
    "want need tell see give".split()
)


def _words(text: str | None) -> set[str]:
    return {
        w
        for w in re.findall(r"\w+", (text or "").casefold())
        if len(w) >= _MIN_WORD and w not in _COMMON
    }


def _label(el: Element) -> str:
    return (el.text or el.desc or "").strip()


def _asked(run: ActionRun) -> set[str]:
    return _words(" ".join((run.goal, run.spoken or "", *run.steering)))


# --- The picture ---------------------------------------------------------------------------------


def _adb() -> str:
    own = get_settings().sico_adb_path.strip()
    sdk = (
        Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe"
    )
    return own or shutil.which("adb") or str(sdk)


def _screen_picture() -> bytes | None:
    """The phone's screen as a small JPEG, or None (no cable, locked, not allowed)."""
    from PIL import Image

    try:
        shot = subprocess.run(
            [_adb(), "exec-out", "screencap", "-p"],
            capture_output=True,  # noqa: S603
            timeout=_SHOT_SECONDS,
            check=False,
        ).stdout
        picture = Image.open(io.BytesIO(shot)).convert("RGB")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        log.warning("sico_no_picture", error=type(exc).__name__)
        return None
    width = min(picture.width, get_settings().sico_image_width)
    picture = picture.resize((width, round(picture.height * width / picture.width)))
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=_JPEG_QUALITY)
    return out.getvalue()


take_picture: Callable[[], bytes | None] = _screen_picture  # replaced in tests

_WINDOW = re.compile(r"^  Window #\d+ ", re.MULTILINE)
_FRAME = re.compile(r"\bmFrame=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")
_SCREEN = re.compile(r"\bdisplay=\[0,0\]\[(\d+),(\d+)\]")
_WHOLE_SCREEN = 0.9


def cards_in(windows: str) -> list[list[float]]:
    """Where Saarthi's own card and buttons lie, as shares of the screen, from Android's list."""
    found = []
    for window in _WINDOW.split(windows)[1:]:
        ours = "package=ai.saarthi" in window and "ty=ACCESSIBILITY_OVERLAY" in window
        if not ours or "NOT_TOUCHABLE" in window or "isOnScreen=false" in window:
            continue
        frame, screen = _FRAME.search(window), _SCREEN.search(window)
        if frame is None or screen is None:
            continue
        wide, high = (max(1, int(n)) for n in screen.groups())
        left, top, right, bottom = (int(n) for n in frame.groups())
        if (bottom - top) / high < _WHOLE_SCREEN:
            found.append([left / wide, top / high, right / wide, bottom / high])
    return found


def _phone_cards() -> list[list[float]]:
    try:
        listed = subprocess.run(
            [_adb(), "shell", "dumpsys", "window", "windows"],
            capture_output=True,  # noqa: S603
            timeout=_SHOT_SECONDS,
            check=False,
        ).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.warning("sico_no_windows", error=type(exc).__name__)
        return []
    return cards_in(listed.decode("utf-8", "replace"))


own_cards: Callable[[], list[list[float]]] = _phone_cards  # replaced in tests


# --- What Android knows --------------------------------------------------------------------------


def switch_name(switch: Element, snap: ScreenSnapshot) -> str:
    """Its own name, or the nearest words on its line."""
    if _label(switch):
        return _label(switch)
    middle = (switch.bounds_norm[1] + switch.bounds_norm[3]) / 2
    row = [
        e
        for e in snap.elements
        if _label(e)
        and e.id != switch.id
        and e.bounds_norm[1] - _ROW <= middle <= e.bounds_norm[3] + _ROW
    ]
    return _label(
        min(
            row,
            key=lambda e: abs((e.bounds_norm[1] + e.bounds_norm[3]) / 2 - middle),
            default=switch,
        )
    )


def _is_switch(el: Element) -> bool:
    return el.checked is not None and el.role.value in ("switch", "checkbox")


def facts(run: ActionRun, snap: ScreenSnapshot) -> str:
    asked, told = _asked(run), []
    named: list[str] = []
    for el in snap.elements:
        if not el.visible:
            continue
        if _is_switch(el):
            name = switch_name(el, snap)
            if _words(name) & asked:
                told.append(
                    f'The switch "{_clean(name)}" is already {"ON" if el.checked else "OFF"}.'
                )
                named.append(name)
    fits = [
        n
        for n in dict.fromkeys(_label(e) for e in snap.elements if e.visible)
        if n and n not in named and _words(n) & asked
    ]
    if fits:
        told.append(
            "These names on the screen fit the task: "
            + "; ".join(f'"{_clean(n)}"' for n in fits[:_NAMES_TOLD])
            + "."
        )
    app = guide_app_name(snap.package) or snap.package
    return (
        f"Facts from Android about this screen: The open app is {_clean(app)}. "
        + " ".join(told)
    ).strip()


def _clean(text: str) -> str:
    return sanitize_untrusted_text(text, max_len=_NAME_LENGTH)


def _in_words(step: dict[str, Any]) -> str | None:
    """A step of the history in plain English, as Sico was trained. Waiting tells it nothing."""
    label = _clean(str(step.get("label") or ""))
    named = {
        "open_app": "Opened {}.",
        "open_intent": "Opened the {} page.",
        "tap": 'Tapped "{}".',
        "long_press": 'Pressed "{}" long.',
        "vision_tap": 'Tapped "{}".',
        "type_text": 'Typed in "{}".',
    }
    plain = {
        "scroll_down": "Scrolled down.",
        "scroll_up": "Scrolled up.",
        "back": "Went back.",
        "home": "Went to the home screen.",
    }
    action = str(step.get("action") or "")
    if action in named and label:
        return named[action].format(label)
    return plain.get(action)


def question(run: ActionRun, snap: ScreenSnapshot) -> str:
    """The task and the history in the form Sico was trained with, plus the facts."""
    task = sanitize_untrusted_text(run.goal, max_len=300)
    if run.steering:
        task += " (correction: " + "; ".join(_clean(s) for s in run.steering[-3:]) + ")"
    steps = [words for s in run.executed if (words := _in_words(s))][-_STEPS_TOLD:]
    history = "\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1))
    known = facts(run, snap)
    return f"Task:\n{task}\n\n{known}\n\nHistory:\n{history}".strip()


# --- From Sico's answer to a Saarthi decision ----------------------------------------------------


def _read(text: str) -> dict[str, Any] | None:
    call = _TOOL_CALL.search(text)
    try:
        action = json.loads(call.group(1)) if call else None
    except ValueError:
        return None
    return action if isinstance(action, dict) and action.get("action_type") else None


def _place(point: Any) -> list[float] | None:
    """Sico's place as shares of the screen."""
    try:
        x, y = (float(p) / _SCALE for p in point)
    except (TypeError, ValueError):
        return None
    return [x, y] if 0 <= x <= 1 and 0 <= y <= 1 else None


def _holds(box: list[float], place: list[float]) -> bool:
    return box[0] <= place[0] <= box[2] and box[1] <= place[1] <= box[3]


def element_at(point: Any, snap: ScreenSnapshot) -> Element | None:
    """The smallest thing that can be pressed at this place, else the smallest named one."""
    try:
        x, y = (float(p) / _SCALE for p in point)
    except (TypeError, ValueError):
        return None
    under = [
        e
        for e in snap.elements
        if e.visible
        and e.bounds_norm[0] <= x <= e.bounds_norm[2]
        and e.bounds_norm[1] <= y <= e.bounds_norm[3]
    ]

    def size(e: Element) -> float:
        return (e.bounds_norm[2] - e.bounds_norm[0]) * (e.bounds_norm[3] - e.bounds_norm[1])

    press = [
        e for e in under if e.clickable or e.checked is not None or e.role.value == "edit_text"
    ]
    named = [e for e in under if _label(e)]
    return min(press or named, key=size, default=None)


def _names_of(el: Element, snap: ScreenSnapshot) -> str:
    inside = [_label(e) for e in snap.elements if e.clickable_ancestor_id == el.id and _label(e)]
    return _label(el) or (switch_name(el, snap) if _is_switch(el) else "") or " ".join(inside)


def _proof(run: ActionRun, snap: ScreenSnapshot) -> Element | None:
    """The thing on the page that shows the goal best. The usual rules judge if it is enough."""
    asked = _asked(run)
    if extract_direction(run.goal) in ("on", "off") or _put(run.goal) is not None:
        for el in snap.elements:
            if el.visible and _is_switch(el) and _words(switch_name(el, snap)) & asked:
                return el
    named = [e for e in snap.elements if e.visible and _label(e)]
    best = max(named, key=lambda e: len(_words(_label(e)) & asked), default=None)
    return best


def _put(goal: str) -> bool | None:
    """ "Put on Do Not Disturb" is a wish for a switch as well."""
    found = re.search(r"\b(?:put|turn|switch)\b.*?\b(on|off)\b", goal, re.IGNORECASE)
    return None if found is None else found.group(1).lower() == "on"


def _switch_in(el: Element, snap: ScreenSnapshot) -> Element | None:
    """The switch that a press on [el] would move: itself, or the one inside its row."""
    if _is_switch(el):
        return el
    b = el.bounds_norm
    return next(
        (
            e
            for e in snap.elements
            if e.visible
            and _is_switch(e)
            and b[0] <= e.bounds_norm[0]
            and e.bounds_norm[2] <= b[2]
            and b[1] <= e.bounds_norm[1]
            and e.bounds_norm[3] <= b[3]
        ),
        None,
    )


def _press(
    run: ActionRun, snap: ScreenSnapshot, action: dict[str, Any], cards: list[list[float]]
) -> tuple[dict[str, Any], str]:
    place = _place(action.get("coordinate"))
    if place is not None and any(_holds(card, place) for card in cards):
        # The app would move its card away and press what lies behind it: nobody asked for that.
        return dict(NOT_THERE), "own_card"
    el = element_at(action.get("coordinate"), snap)
    if el is None and snap.keyboard_visible and place is not None and place[1] > _KEYBOARD_TOP:
        # The page goes on behind the keyboard, which is no part of the app: it is put away first.
        return {"action": "back"}, "on_the_keyboard"
    label = _names_of(el, snap) if el is not None else ""
    if run.mode == "guide" and not label:
        run.point = place
    if el is None:
        return dict(NOT_THERE), "nothing_at_this_place"
    switch, want = _switch_in(el, snap), _put(run.goal)
    if (
        switch is not None
        and want is not None
        and switch.checked == want
        and _words(switch_name(switch, snap)) & _asked(run)
    ):
        return {"action": "done", "element_id": switch.id}, "already_as_wanted"
    if nobody_asked(label, run):
        return {"action": "ask_user", "say": _NOT_SURE}, "nobody_asked_for_this"
    kind = "long_press" if action["action_type"] == "long_press" else "tap"
    return {"action": kind, "element_id": el.id}, "ok"


def _type(
    run: ActionRun, snap: ScreenSnapshot, action: dict[str, Any]
) -> tuple[dict[str, Any], str]:
    text = " ".join(str(action.get("text") or "").split())
    if not said_by_user(text, run):
        return {"action": "ask_user", "say": "What should I type here?"}, "words_not_from_request"
    fields = [e for e in snap.elements if e.visible and e.role.value == "edit_text"]
    last = run.executed[-1].get("label", "") if run.executed else ""
    field = next((e for e in fields if last and _label(e) == last), fields[0] if fields else None)
    if field is None:
        return dict(NOT_THERE), "no_text_field"
    return {"action": "type_text", "element_id": field.id, "text": text}, "ok"


def _is_settled(run: ActionRun, snap: ScreenSnapshot) -> bool:
    """A page with several names on it that was not opened by the last step."""
    names = {_label(e) for e in snap.elements if e.visible and _label(e)}
    last = run.executed[-1]["action"] if run.executed else ""
    return len(names) >= _FULL_PAGE and last in ("", "wait", "scroll_down", "scroll_up")


def to_decision(
    run: ActionRun,
    snap: ScreenSnapshot,
    action: dict[str, Any],
    cards: list[list[float]] | None = None,
) -> tuple[dict[str, Any], str]:
    """The decision in Saarthi's words, and why it differs from Sico's answer (else "ok")."""
    kind = action["action_type"]
    if kind in ("click", "double_tap", "long_press"):
        return _press(run, snap, action, cards or [])
    if kind == "input_text":
        return _type(run, snap, action)
    if kind == "scroll" and action.get("direction") in ("up", "down"):
        return {"action": f"scroll_{action['direction']}"}, "ok"
    if kind == "wait" and _is_settled(run, snap):
        # The same picture would only get the same answer: the usual rules scroll on, or stop.
        return dict(NOT_THERE), "nothing_to_wait_for"
    if kind == "answer" or (kind == "status" and action.get("goal_status") == "complete"):
        proof = _proof(run, snap)
        return {"action": "done", "element_id": proof.id if proof else None}, "ok"
    simple = {
        "navigate_back": "back",
        "navigate_home": "home",
        "wait": "wait",
        "keyboard_enter": "wait",
    }
    if kind in simple:
        return {"action": simple[kind]}, "ok"
    return dict(NOT_THERE), "cannot_do" if kind == "status" else "not_supported"


async def decide(
    run: ActionRun, snap: ScreenSnapshot, earlier: list[dict[str, Any]], *, refusal: str | None = None
) -> dict[str, Any] | None:
    """Retry once only with a reason. Never return a previously rejected action."""
    from app.llm.factory import get_llm_client

    if earlier and (not refusal or len(earlier) > 1 or budget.is_low()):
        return None
    began = time.monotonic()
    left = budget.remaining()
    limit = get_settings().action_step_timeout_seconds
    # The cards are looked up with the picture: they may lie elsewhere when the answer comes.
    picture, cards, _ = await asyncio.gather(
        asyncio.to_thread(take_picture), asyncio.to_thread(own_cards), route_hint.way_for(run)
    )
    if picture is None:
        return None
    run.point = None
    asked = question(run, snap)
    if earlier:
        # Do not put error text (which may include field values) in the prompt.
        if earlier[-1].get("action") == "done":
            hint = "The requested outcome was not verified. Check the actual state."
        elif "scroll" in (refusal or "").lower():
            hint = "The previous scroll cannot progress."
        else:
            hint = "The previous target was not usable on this screen."
        asked += "\n" + hint + " Choose another safe step or report infeasible."
    client: Any = get_llm_client()
    seconds = max(1.0, (limit if left is None else min(limit, left)) - (time.monotonic() - began))
    text, reason, ms = await client.look(asked, picture, timeout_seconds=seconds)
    run.llm_calls += 1
    action = _read(text) if text else None
    decision, why = (
        to_decision(run, snap, action, cards)
        if action
        else (None, reason if text is None else "unreadable")
    )
    if decision is not None and any(
        (d.get("action"), d.get("element_id")) == (decision.get("action"), decision.get("element_id"))
        for d in earlier
    ):
        run.point = None
        decision, why = None, "repeated_refusal"
    summary = _SUMMARY.search(text or "")
    row = {
        "run_id": run.run_id,
        "mode": run.mode,
        "step": run.step_count + 1,
        "app": snap.package,
        "goal": run.goal,
        "spoken": run.spoken,
        "told": asked,
        "sico": action,
        "summary": summary.group(1).strip() if summary else "",
        "decision": decision,
        "why": why,
        "ms": ms,
    }
    debug_trace.record("sico_step", **row)
    write_row("sico_step", **row)
    log.info(
        "sico_step",
        action=(action or {}).get("action_type"),
        why=why,
        ms=ms,
        decided=(decision or {}).get("action"),
    )
    if decision is not None:
        earlier.append(decision)
    return decision
