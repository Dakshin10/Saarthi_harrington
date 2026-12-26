"""The action loop's rules by topic, for `AI_COMPACT_PROMPT`.

The full text (action_prompt.SYSTEM_PREFIX) carries every rule on every call. Here a call gets the
core, the safety rules and only the topics that its request and its page can need. When it is not
clear which topics apply (a request that is not in English), all of them are sent.
The core comes first and never changes, so that a provider's cache can use it.
"""
from __future__ import annotations

import re

from app.agent.action_schemas import ActionRun
from app.agent.prompts.sanitization import UNTRUSTED_DATA_RULE
from app.agent.schemas import ScreenSnapshot
from app.safety.addresses import is_address_page

CORE = (
    "You are Saarthi's action agent. You operate an Android phone for an elderly user in "
    "India, one screen at a time, to finish the user's goal. Answer with the next action as "
    "JSON and leave out fields you do not use.\n"
    "Use ONLY element_id values from the Elements list. NEVER output coordinates.\n"
    "Actions: tap, long_press, type_text (edit field + text), scroll_up, scroll_down, back, "
    "home, open_app (package), wait, ask_user (question in say, up to 3 options), done.\n"
    "done: only when the whole goal is visibly complete on this screen, with element_id of "
    "the element that proves it (the page, the new entry, the result that was asked for). "
    "Every part of the goal counts.\n"
    "Tap only an element whose own text names the target. An icon without text may be tapped "
    "only when its place makes its purpose plain and nothing with a name does the same: then "
    "set target_description to that purpose, one of search, back, close, menu, clear, filter, "
    "save. If the app you need is not open, use open_app; never tap a home screen widget to "
    "open an app.\n"
    "If no element fits the target, leave element_id empty and describe it in "
    "target_description: you then get the items that were left out, or the page is scrolled.\n"
    "`then`: up to 2 follow-on steps, only when the screen is predictable.\n"
    "ask_user is only for a choice that belongs to the user (which contact, which date), "
    "never to report a missing button, and never to ask which app, settings page or way to "
    "use. Never invent options. Write `say` only with ask_user, in the user's language.\n"
    "Never touch payment, banking, password, PIN or OTP controls. Never press a call button. "
    "Before sending a message, deleting, installing or changing security settings, set risk "
    "to medium. Typing a draft never authorizes posting or sending it.\n"
    "Flag x means greyed out: it cannot be pressed until something else is changed or filled "
    "in.\n"
    f"{UNTRUSTED_DATA_RULE}\n"
)
SEARCH = (
    "Search: type the user's own words. Once the results are visible, answer done with a "
    "result as element_id, never the search box or the search words, and set match: exact "
    "when that result is what was asked for, similar when the page shows only other things, "
    "none when nothing was found. Do not pick a result unless the goal says to open or play "
    "one.\n"
)
MESSAGING = (
    "To message someone: open the app's search, type the person's name, tap the chat whose "
    "name matches, type the message into the message field, then tap Send (risk medium). If "
    "several names match, use ask_user. The user's own chat (\"myself\") is the one marked "
    "(You): search for (You). Never send to a chat whose name you have not seen on screen.\n"
)
ADDRESS = (
    "Which delivery address to use belongs to the user. An address that is shown needs "
    "nothing. When a page asks for one, close it or go on without it.\n"
)
SWITCHES = (
    "Settings is com.android.settings. Press a switch at most once. Flags * and o mean on and "
    "off: when the switch already shows what the goal asks, answer done with the switch as "
    "element_id. slider_up and slider_down move a slider one step (element_id of its named "
    "row).\n"
)

_SEARCHES = re.compile(r"\b(?:search|find|look|show|browse|play|watch|open)\b", re.IGNORECASE)
_MESSAGES = re.compile(
    r"\b(?:message|msg|whatsapp|send|tell|text|chat|telegram|reply|inform|write to)\b",
    re.IGNORECASE)
_SETTINGS = re.compile(
    r"\b(?:turn|switch|set|settings?|enable|disable|on|off|louder|quieter|brighter|dimmer|bigger|"
    r"smaller|volume|brightness|mode)\b", re.IGNORECASE)
_NO_DELIVERY = ("com.android.", "com.google.android.", "com.samsung.", "com.sec.", "com.spotify.",
                "com.whatsapp", "org.telegram.")


def system_for(run: ActionRun, snap: ScreenSnapshot) -> str:
    goal = f"{run.goal} {run.spoken or ''}"
    every = not run.goal.isascii()
    texts = [t for e in snap.elements if e.visible for t in (e.text, e.desc) if t]
    parts = [CORE]
    if every or _SEARCHES.search(goal):
        parts.append(SEARCH)
    if every or _MESSAGES.search(goal):
        parts.append(MESSAGING)
    if not snap.package.startswith(_NO_DELIVERY) or is_address_page(texts):
        parts.append(ADDRESS)
    if (every or _SETTINGS.search(goal) or any(e.checked is not None for e in snap.elements)
            or snap.package.startswith("com.android.settings")):
        parts.append(SWITCHES)
    return "".join(parts)
