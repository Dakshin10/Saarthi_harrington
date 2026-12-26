"""What guide mode can read off the screen itself, without asking the model."""
from __future__ import annotations

import re
import unicodedata

from app.agent.action_lookups import match_search, words_searched_in_app
from app.agent.action_messaging import SELF_LABEL, parse_message_goal
from app.agent.action_schemas import ActionRun
from app.agent.person_names import fits_name
from app.agent.schemas import Element, ScreenSnapshot
from app.agent.search_proof import classify, surely_missing

_BUTTON_ROLES = frozenset({"button", "image_button", "image"})
_BUTTON_SIDE = 0.25  # share of the screen: anything larger is a panel, not a button
_WHATSAPP = frozenset({"com.whatsapp", "com.whatsapp.w4b"})
_HIDDEN = re.compile(r"\[\w+\]")
_MESSAGE_TO = re.compile(
    r"(?:please )?(?:send|write)(?: a| an)?(?: whats ?app)? message to (?P<who>.+?)"
    r"(?: (?:on|in|using) whats ?app)?", re.IGNORECASE)


def _plain(text: str | None) -> str:
    shown = "".join(c for c in text or "" if unicodedata.category(c) != "Cf")
    return " ".join(shown.casefold().split())


def _unnamed_button(el: Element) -> bool:
    left, top, right, bottom = el.bounds_norm
    return (el.visible and el.clickable and el.role.value in _BUTTON_ROLES
            and not _plain(el.text or el.desc)
            and right - left < _BUTTON_SIDE and bottom - top < _BUTTON_SIDE)


def is_only_unnamed_button(el: Element, snap: ScreenSnapshot) -> bool:
    """Samsung's Reminder saves with a blue tick that has no name. When it is the one such button on
    the screen it can be meant; the user looks at it and presses it herself."""
    return _unnamed_button(el) and sum(map(_unnamed_button, snap.elements)) == 1


def results_shown(run: ActionRun, snap: ScreenSnapshot) -> bool:
    """The user searched for the words of the goal, and the page with the results is open.

    The words alone prove nothing: a title on the app's first page may hold them. She must have
    typed them or tapped them, and the keyboard must be gone.
    """
    found = match_search(run.goal)
    if found is not None and found.get("play"):
        return False  # a video is still to be chosen
    query = str(found["query"]) if found is not None else words_searched_in_app(run.goal)
    if query is None or snap.keyboard_visible or "launcher" in snap.package:
        return False
    if found is not None and snap.package != found["package"]:
        return False
    words = _plain(query)
    last = next((s for s in reversed(run.executed) if s["action"] != "wait"), None)
    if last is None or not (last["action"] == "type_text" or _plain(last.get("label")) == words):
        return False
    if not any(e.visible and _plain(t) == words for e in snap.elements for t in (e.text, e.desc)):
        return False
    shown = classify(query, snap)
    if shown.kind == "exact":
        return True
    # A search for videos on a theme shows titles without its words. An invented name, a number that
    # no result has, or a page without results is not shown.
    return found is not None and shown.results > 0 and shown.kind != "none" and not surely_missing(shown)


def _addressee(goal: str) -> str | None:
    asked = parse_message_goal(goal)
    if asked is not None:
        return None if asked.to_self else asked.who
    m = _MESSAGE_TO.fullmatch(" ".join(goal.split()).strip(" .?!"))
    return m.group("who") if m else None


def person_not_listed(run: ActionRun, snap: ScreenSnapshot) -> str | None:
    """The person the message is for, when WhatsApp was searched for the name and shows nobody."""
    who = _addressee(run.goal)
    last = next((s for s in reversed(run.executed) if s["action"] != "wait"), None)
    if who is None or snap.package not in _WHATSAPP or last is None:
        return None
    if last["action"] != "type_text":
        return None
    fields = [e for e in snap.elements if e.visible and e.role.value == "edit_text"]
    if not any(_plain(e.text) == _plain(who) for e in fields):
        return None  # something else is in the search box, or this is a message box
    # The phone hides names it cannot match ("[chat_row]"): one of them may be the person.
    listed = any(fits_name(t, who) or SELF_LABEL in t or _HIDDEN.fullmatch(t) for e in snap.elements
                 if e.visible and e.role.value != "edit_text" for t in (e.text, e.desc) if t)
    return None if listed else who
