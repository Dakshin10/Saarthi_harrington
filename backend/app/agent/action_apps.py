"""Which app an action-mode goal names, so it can be opened without a model call.

Only distinctive app names count. Words such as "phone", "mail" or "photos" also describe the task
itself, and the app behind them differs by phone maker, so those goals are left to the model.
"""
from __future__ import annotations

import re

from app.agent.intent_fidelity import LITERAL_APP_PACKAGES

_NAMED_PACKAGES = frozenset({
    "com.whatsapp",
    "com.whatsapp.w4b",
    "com.google.android.youtube",
    "com.google.android.apps.youtube.music",
    "com.instagram.android",
    "com.spotify.music",
    "org.telegram.messenger",
    # The phone opens its own calculator when Google's is not installed.
    "com.google.android.calculator",
})

# "Calculate" is the task, whichever app it is done in.
_TASK_WORDS = frozenset({"calculate"})

# The app is the object of a system task here: it is not the place where the task is done.
_ABOUT_THE_APP = re.compile(
    r"\b(?:un)?install|\bupdate\b|\bremove\b|\bnotifications?\b|\bsettings?\b|\bpermissions?\b"
    r"|\bforce stop\b|\bstorage\b|\bplay ?store\b",
    re.IGNORECASE,
)


def named_app_for(goal: str) -> str | None:
    """Package of the app the goal plainly names, or None."""
    text = goal.lower()
    if _ABOUT_THE_APP.search(text):
        return None
    for name, package in LITERAL_APP_PACKAGES:
        if package not in _NAMED_PACKAGES or name in _TASK_WORDS:
            continue
        whole_word = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text)
        if whole_word or (not name.isascii() and name in text):
            return package
    return None
