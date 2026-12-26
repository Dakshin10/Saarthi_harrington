"""The prompt of action mode's tree rung: fixed rules, and the current screen."""
from __future__ import annotations

import re

from app.agent.action_dead_ends import steps_without_effect
from app.agent.action_schemas import ActionRun
from app.agent.nodes.vision_fallback import is_tree_sparse
from app.agent.prompts.sanitization import (
    UNTRUSTED_DATA_RULE,
    format_compact_elements,
    sanitize_untrusted_text,
    shortlist_elements,
)
from app.agent.schemas import Element, ScreenSnapshot
from app.agent.spoken_language import language_label
from app.core.config import get_settings
from app.safety.policy import is_financial_package
from app.safety.private_numbers import mask_private

_MAX_LISTED = 40
_STEPS_TOLD = 12  # a request with several parts must not be started again

SYSTEM_PREFIX = (
    "You are Saarthi's action agent. You operate an Android phone for an elderly user in India, "
    "one screen at a time, to finish the user's goal.\n"
    "Pick the next action from the current redacted screen. Use ONLY element_id values from the "
    "Elements list. NEVER output coordinates or bounds.\n"
    "Actions: tap, long_press, type_text (element_id of an edit field + text), scroll_up, "
    "scroll_down, slider_up, slider_down (element_id of the slider's named row; one step), "
    "back, home, open_app (package), wait, ask_user (question in say, up to 3 "
    "options), done (the goal is visibly complete on this screen).\n"
    "For done, set element_id to the element on this screen that proves the goal is complete (the "
    "switch in the asked position, the new entry, the page or the results that were asked for). "
    "Without such an element the goal is not complete.\n"
    "Tap only an element whose own text names the target. An icon without text may be tapped only "
    "when its place makes its purpose plain and nothing with a name does the same: then set "
    "target_description to that purpose, one of search, back, close, menu, clear, filter, save. If the app you need is not open, use "
    "open_app; never tap a home screen widget to open an app.\n"
    "You may add up to 2 follow-on steps in `then` ONLY when the screen is predictable (for "
    "example: type into a field, then tap Next). Each is re-checked on the phone.\n"
    "Never touch payment, banking, password, PIN or OTP controls. Never press a call button: "
    "calls stop at the dialer and the user presses call. Before sending a message, deleting, "
    "installing or changing security settings, set risk to medium.\n"
    "To message someone: open the app's search, type the person's name, tap the chat whose name "
    "matches, type the message into the message field, then tap Send (risk medium). If several "
    "names match, use ask_user. The user's own chat (\"myself\") is the one marked (You): "
    "search for (You). Never send to a chat whose name you have not seen on screen.\n"
    "To search or find something: once the results are visible, answer done with a result as "
    "element_id, never the search box or the search words, and set match: exact when that result is "
    "what was asked for, similar when the page shows only other things, none when nothing was "
    "found. Type the user's own words. Do not pick a result unless the goal says to open or play "
    "one. Typing a draft never authorizes posting or sending it.\n"
    "Which delivery address to use belongs to the user. An address that is shown needs nothing. "
    "When a page asks for one, close it or go on without it.\n"
    "Never ask which app, which settings page or which way to use: choose it yourself with "
    "open_app (Settings is com.android.settings). Never invent options.\n"
    "Press a switch at most once. Flags * and o mean on and off: when the switch already shows "
    "what the goal asks, answer done. Flag x means greyed out: it cannot be pressed until something "
    "else on the phone is changed or filled in.\n"
    "ask_user is only for a choice that belongs to the user (which contact, which date), never to "
    "report a missing button or that you cannot see something. If the tree has no usable element for the target, leave element_id empty and "
    "describe the target in target_description: you then get the items that were left out, or the "
    "page is scrolled.\n"
    "`say` is one short sentence in the user's language describing what you are doing.\n"
    f"{UNTRUSTED_DATA_RULE}"
)


GUIDE_RULES = (
    "GUIDE MODE: the user does every step herself; you only choose the next one.\n"
    "- One step only: leave `then` empty.\n"
    "- Choose the element she should tap. Its text must be what she can read on the screen.\n"
    "- Choose scroll_down when the target is not on the screen yet.\n"
    "- For a slider choose slider_up or slider_down with its row.\n"
    "- Never say that a person, chat or item is there unless its name is in the Elements list.\n"
)


def vision_may_help(run: ActionRun, snap: ScreenSnapshot) -> bool:
    """Gemini may look at the screen when the list of elements cannot name everything on it."""
    if not run.vision_consent or not get_settings().vision_cloud_enabled:
        return False
    nameless = any(e.visible and e.clickable and not (e.text or e.desc or "").strip()
                   for e in snap.elements)
    return nameless or is_tree_sparse(snap)


_NOT_ALL_LISTED = "Some items on this page are not listed."


def choose_elements(run: ActionRun, snap: ScreenSnapshot, *, whole: bool) -> list[Element]:
    """The lines Gemini gets: the best ones first; on a second look, all that the phone sent."""
    if whole:
        return list(snap.elements)
    first = [e for e in snap.elements if not e.left_out]
    return shortlist_elements(first, goal=run.goal, max_items=_MAX_LISTED)


def all_listed(snap: ScreenSnapshot, listed: list[Element]) -> bool:
    if snap.truncated and not any(e.left_out for e in listed):
        return False
    shown = {e.id for e in listed}
    return all(e.id in shown for e in snap.elements
               if e.visible and (e.text or e.desc or "").strip())


_NAVIGATION = re.compile(
    r"^(?:please )?(?:open|search|find|show|play|look up|go to|scroll|watch)\b", re.I
)
_SENSITIVE = re.compile(
    r"\b(?:send|share|publish|post|delete|remove|buy|order|pay|book|install|uninstall|"
    r"transfer|password|pin|otp|payment|address|settings|call|message|email|subscribe)\b", re.I
)


def routine_navigation(run: ActionRun, snap: ScreenSnapshot) -> bool:
    """Limit low-cost routing to the first pass on ordinary English navigation."""
    goal = run.spoken or run.goal
    return bool(
        run.mode == "action" and run.language == "en" and not run.steering
        and not run.invalid_streak and not run.pressed_switches and not run.intent_used
        and snap.elements and not snap.sensitive and not is_financial_package(snap.package)
        and not snap.package.startswith("com.android.settings")
        and _NAVIGATION.match(goal) and _NAVIGATION.match(run.goal)
        and not _SENSITIVE.search(goal + " " + run.goal)
        and not vision_may_help(run, snap)
    )


def build_prompt(run: ActionRun, snap: ScreenSnapshot, retry_error: str | None, *,
                 whole: bool = False) -> str:
    done_lines = [f"{s.get('action')}:{mask_private(s.get('label', ''))[:40]}"
                  for s in run.executed[-_STEPS_TOLD:]]
    dead = steps_without_effect(run, snap)
    stuck = (f"These steps did not work on this page, so choose another way: {dead}\n"
             if dead else "")
    steer = [sanitize_untrusted_text(s, max_len=120) for s in run.steering[-3:]]
    err = f"\nPREVIOUS ATTEMPT ERROR: {retry_error}. Fix it." if retry_error else ""
    listed = choose_elements(run, snap, whole=whole)
    # A second look, or a page without names, is about places: then every line has its own.
    few = get_settings().ai_compact_prompt and not whole and not vision_may_help(run, snap)
    shown = format_compact_elements(listed, goal=f"{run.goal} {run.spoken or ''}",
                                    places_only_where_needed=few)
    more = "" if all_listed(snap, listed) else f"{_NOT_ALL_LISTED}\n"
    own = (f"User's own words: {sanitize_untrusted_text(run.spoken, max_len=300)}\n"
           if run.spoken and run.spoken != run.goal else "")
    history = f"Last steps: {done_lines}\n" if done_lines else ""
    corrections = f"User corrections (latest last): {steer}\n" if steer else ""
    return (
        f"Goal: {sanitize_untrusted_text(run.goal, max_len=300)}\n"
        f"{own}"
        f"{GUIDE_RULES if run.mode == 'guide' else ''}"
        f"All user-facing output in {language_label(run.language)}.\n"
        f"App: {snap.package}\n"
        f"IME: {snap.keyboard_visible} | Can scroll down: {snap.can_scroll_down}\n"
        f"{history}{stuck}{corrections}"
        f"Vision available: {vision_may_help(run, snap)}\n"
        f"Elements (id|role|text|flags|[l,t,r,b]{' only where the place matters' if few else ''}):\n"
        f"{more}{shown}"
        f"{err}"
    )
