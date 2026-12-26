"""What did not work: steps without an effect, pages that hide their content, greyed-out targets.

The run remembers them, so that the next plan is a different one, and so that the user hears the
real reason when there is no way on.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from app.agent.action_schemas import ActionRun, WireStep
from app.agent.schemas import ScreenSnapshot
from app.nav.fingerprint import compute_fuzzy_fingerprint

_TRIES = 2  # the first press may have come while the page was still loading
_KEPT = 12
_WORD = re.compile(r"[^\W\d_]{2}")
_HIDDEN_BAND = 0.5  # share of the height without a single readable word
_TOP, _BOTTOM = 0.04, 0.96  # status bar and navigation bar
_PRESSES = frozenset({"tap", "long_press"})
# Their pages may really be this empty.
_PLAIN_PAGES = frozenset({"com.android.settings", "android"})


def signature(snap: ScreenSnapshot) -> str:
    return snap.screen_signature or compute_fuzzy_fingerprint(snap.elements)


def _key(page: str, action: Any, label: Any) -> str:
    return f"{page}|{action}|{str(label or '')[:60]}"


def look(snap: ScreenSnapshot) -> str:
    """Everything on the page, counters and switches too, which [signature] leaves out."""
    seen = sorted((e.text or "", e.desc or "", str(e.checked), str(e.disabled))
                  for e in snap.elements if e.visible)
    return hashlib.sha256(repr((snap.package, snap.keyboard_visible, seen)).encode()).hexdigest()[:16]


def note_effect(run: ActionRun, snap: ScreenSnapshot | None, executed: int) -> None:
    """Called with the page after a step; [run.last_look] is still the page before it."""
    if snap is None:
        return
    before, run.last_look = run.last_look, look(snap)
    if executed != 1 or run.pending_switch or before != run.last_look:
        return
    step = run.pending_steps[0]
    label = str(step.get("label") or "")
    # The keys of a calculator or a dialler are pressed again and again, and its display may be hidden.
    if step.get("action") in _PRESSES and _WORD.search(label):
        run.no_effect = [*run.no_effect, _key(signature(snap), step["action"], label)][-_KEPT:]


def step_failed(run: ActionRun, snap: ScreenSnapshot) -> None:
    """The phone could not do the step on this page: the next plan is told so."""
    step = run.pending_steps[0] if run.pending_steps else {}
    key = _key(signature(snap), step.get("action"), step.get("label"))
    run.no_effect = [*run.no_effect, key][-_KEPT:]


def user_could_not(run: ActionRun, snap: ScreenSnapshot) -> None:
    """Guide mode: she pressed "I can't find it". The same step is not asked again on this page."""
    step = run.pending_steps[0] if run.pending_steps else {}
    key = _key(signature(snap), step.get("action"), step.get("label"))
    run.no_effect = [*run.no_effect, *[key] * _TRIES][-_KEPT:]


def steps_without_effect(run: ActionRun, snap: ScreenSnapshot) -> list[str]:
    here = signature(snap) + "|"
    return sorted({k[len(here):].replace("|", ":", 1) for k in run.no_effect if k.startswith(here)})


def tried_in_vain(run: ActionRun, step: WireStep, snap: ScreenSnapshot) -> bool:
    return run.no_effect.count(_key(signature(snap), step.action, step.label)) >= _TRIES


def nothing_to_read(snap: ScreenSnapshot) -> bool:
    """An app that is still drawing its page: there is nothing to choose from yet.

    From the home screen an app can be opened without reading anything.
    """
    return "launcher" not in snap.package and not any(e.visible and (e.text or e.desc or "").strip() for e in snap.elements)


def hides_its_page(snap: ScreenSnapshot) -> bool:
    """Half of the page has no words at all: it is empty, or the app does not tell what is there.

    Used only to explain an end that has already come, never to end a run.
    """
    if snap.keyboard_visible or snap.package in _PLAIN_PAGES or "launcher" in snap.package:
        return False
    spans = sorted((e.bounds_norm[1], e.bounds_norm[3]) for e in snap.elements
                   if e.visible and (e.text or e.desc or "").strip())
    reached, widest = _TOP, 0.0
    for top, bottom in spans:
        widest = max(widest, top - reached)
        reached = max(reached, bottom)
    return max(widest, _BOTTOM - reached) >= _HIDDEN_BAND
