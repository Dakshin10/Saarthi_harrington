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

# Where films, shows and songs are found besides YouTube, longer names first.
MEDIA_APPS: tuple[tuple[str, str], ...] = (
    (r"jio ?hotstar|disney ?(?:plus|\+)? ?hotstar|hotstar|ஹாட்ஸ்டார்|हॉटस्टार", "in.startv.hotstar"),
    (r"jio ?cinema", "com.jio.media.ondemand"),
    (r"jio ?saavn|saavn", "com.jio.media.jiobeats"),
    (r"netflix|நெட்ஃபிளிக்ஸ்|नेटफ्लिक्स", "com.netflix.mediaclient"),
    (r"(?:amazon )?prime video|amazon prime", "com.amazon.avod.thirdpartyclient"),
    (r"zee ?5", "com.graymatrix.did"),
    (r"sony ?liv", "com.sonyliv"),
    (r"sun ?nxt", "com.suntv.sunnxt"),
    (r"gaana app", "com.gaana"),
    (r"spotify|ஸ்பாட்டிஃபை|स्पॉटिफाई", "com.spotify.music"),
)
_ON_YOUTUBE = re.compile(r"\b(?:on|in|from) (?:the )?you ?tube\b|யூடியூப|यूट्यूब")


def media_app_for(text: str) -> str | None:
    """The app for films or songs that [text] names, or None. "... on YouTube" names YouTube."""
    lower = text.lower()
    if _ON_YOUTUBE.search(lower):
        return None
    return next((package for names, package in MEDIA_APPS
                 if re.search(rf"(?<!\w)(?:{names})(?!\w)", lower)), None)


# "Calculate" is the task, whichever app it is done in.
_TASK_WORDS = frozenset({"calculate"})

# The app is the object of a system task here: it is not the place where the task is done.
_ABOUT_THE_APP = re.compile(
    r"\b(?:un)?install|\bupdate\b|\bremove\b|\bnotifications?\b|\bsettings?\b|\bpermissions?\b"
    r"|\bforce stop\b|\bstorage\b|\bplay ?store\b",
    re.IGNORECASE,
)


# "Open my photos": opening the app is the whole task. The phone opens its own maker's app when the
# one named here is not installed (PhoneApps.kt).
_EVERYDAY_APPS = {
    "photos": "com.google.android.apps.photos",
    "gallery": "com.google.android.apps.photos",
    "contacts": "com.google.android.contacts",
    "camera": "com.android.camera2",
    "clock": "com.google.android.deskclock",
    "calculator": "com.google.android.calculator",
    "messages": "com.google.android.apps.messaging",
    "files": "com.google.android.apps.nbu.files",
    "my files": "com.google.android.apps.nbu.files",
    "notes": "com.google.android.keep",
    "samsung notes": "com.samsung.android.app.notes",
    "google keep": "com.google.android.keep",
    "play store": "com.android.vending",
    "google play store": "com.android.vending",
    "chrome": "com.android.chrome",
    "google maps": "com.google.android.apps.maps",
    "maps": "com.google.android.apps.maps",
    "youtube": "com.google.android.youtube",
    "whatsapp": "com.whatsapp",
}
_OPEN_ONLY = re.compile(
    r"(?:please |can you |could you )?(?:open|show|start|launch) (?:me )?(?:the |my )?"
    r"(?P<app>[a-z ]+?)(?: app)?(?: please)?", re.IGNORECASE)


_OPEN_ONLY_ANY = re.compile(_OPEN_ONLY.pattern.replace("[a-z ]+?", ".+?"), re.IGNORECASE)


def app_said(goal: str) -> str | None:
    """The app's name as the user said it, when opening it is all that was asked."""
    found = _OPEN_ONLY_ANY.fullmatch(" ".join(goal.split()).strip(" .?!"))
    return found.group("app") if found else None


def only_opens(goal: str) -> str | None:
    """Package when opening one everyday app is all the goal asks for, or None."""
    found = _OPEN_ONLY.fullmatch(" ".join(goal.split()).strip(" .?!"))
    return _EVERYDAY_APPS.get(found.group("app").lower()) if found else None


def opens_only_app(goal: str, name: str) -> bool:
    """"Open Gmail": opening the app called [name] is all the goal asks for."""
    found = _OPEN_ONLY_ANY.fullmatch(" ".join(goal.split()).strip(" .?!"))
    return found is not None and found.group("app").casefold() == name.casefold()


def about_the_app(goal: str) -> bool:
    """"Uninstall Rapido", "notifications for Gmail": the app is not where the task is done."""
    return _ABOUT_THE_APP.search(goal) is not None


def explicit_app_search(goal: str) -> bool:
    """A complete search command can go straight to navigation, preserving the query."""
    match = re.fullmatch(
        r"(?:please )?search for (.+?) (?:on|in) ([a-z ]+)",
        " ".join(goal.split()).rstrip(".?!"), re.IGNORECASE,
    )
    if not match:
        return False
    query, app = match.groups()
    package = dict(LITERAL_APP_PACKAGES).get(app.lower())
    return (package in _NAMED_PACKAGES and package == named_app_for(goal)
            and named_app_for(query) is None
            and not re.search(r"\b(?:and|then|or)\b|[;,]", query, re.IGNORECASE))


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
    return media_app_for(text)
