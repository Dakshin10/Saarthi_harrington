"""Dialer and search requests that one Android intent can open, with no model call.

- DIAL: the phone's dialer with the number typed in. The user presses the call button.
- SEARCH: the results page of YouTube, Google Maps, the Play Store or the web for the user's own
  words.

Both only open a page. Whole sentences must match: a longer request goes to the model.
"""
from __future__ import annotations

import re
from typing import Any

YOUTUBE = "com.google.android.youtube"
MAPS = "com.google.android.apps.maps"
CHROME = "com.android.chrome"
PLAY_STORE = "com.android.vending"

# Short numbers are emergency and service lines: never prefilled from a possible mishearing.
_NUMBER = re.compile(r"(?<![\d+])\+?\d(?:[\s-]?\d){6,14}(?!\d)")
_CALL_WORDS = re.compile(r"\b(?:call|dial|ring|phone)\b|அழை|கால்|போன்|कॉल|फोन|फ़ोन|ಕರೆ|కాల్|വിളി")
_DIAL_FILLER = frozenset(
    "please can you could the a this number to on at make now for me mobile phone call dial ring "
    "karo kar do ko par pannu pannunga க்கு எண்ணுக்கு நம்பருக்கு பண்ணு பண்ணுங்க செய் செய்யுங்கள் "
    "அழை அழைக்கவும் அழையுங்கள் கால் போன் इस नंबर को पर कॉल फोन फ़ोन करो कर करें कीजिए दो "
    "ಕರೆ ಮಾಡಿ ಮಾಡು గెకు కాల్ చేయి చేయండి കാൾ വിളിക്കൂ വിളിക്കുക".split()
)

_APPS: tuple[tuple[str, str], ...] = (
    (r"(?:google )?play ?store|प्ले स्टोर|பிளே ஸ்டோர்", PLAY_STORE),
    (r"you ?tube|यूट्यूब|யூடியூப்|யூட்யூப்|யூடியூப(?=ில்)", YOUTUBE),
    (r"(?:google )?maps?|गूगल मैप्स?|मैप्स?|கூகுள் மேப்ஸ்?|மேப்ஸ்?", MAPS),
    (r"(?:google )?chrome|google|the (?:web|internet)|क्रोम|गूगल|குரோம்|கூகுள்", CHROME),
)
_POLITE = r"(?:please |can you |could you )?"
_FIND = r"(?:search(?: for)?|find(?: me)?|look (?:up|for)|show(?: me)?)"
_PATTERNS = (
    _POLITE + r"(?:open|go to|start) (?:the )?(?:{app})(?: app)?(?: and| then|,)* " + _FIND
    + r" (?P<q>.+)",
    _POLITE + _FIND + r" (?P<q>.+?) (?:on|in|using|with) (?:the )?(?:{app})(?: app)?",
    _POLITE + r"(?:search|look on|look in) (?:the )?(?:{app})(?: app)? for (?P<q>.+)",
    r"(?:{app})\s?(?:पर|में|par|mein|ில்|இல்|ல்|la)? (?P<q>.+?) "
    r"(?:खोजो|खोजें|ढूंढो|ढूँढो|सर्च करो|search karo|khojo|தேடு|தேடுங்கள்|தேடுங்க|search pannu"
    r"|search pannunga)",
)
# The sentence goes on after the search, or asks about the app itself.
_MORE = re.compile(
    r"\b(?:and|then)\b.*\b(?:play|open|send|share|click|tap|press|call|book|start|navigate)\b"
    r"|\b(?:settings?|notifications?|history|subscriptions?|my (?:videos|chats|places))\b"
)
MAX_QUERY = 100


def match_dial(goal: str) -> dict[str, Any] | None:
    text = " ".join(goal.lower().split()).strip(" .?!")
    numbers = list(_NUMBER.finditer(text))
    if len(numbers) != 1 or not _CALL_WORDS.search(text):
        return None
    found = numbers[0]
    rest = f"{text[:found.start()]} {text[found.end():]}".replace("-", " ").split()
    if any(word not in _DIAL_FILLER for word in rest):
        return None
    return {"kind": "DIAL", "number": re.sub(r"[\s-]", "", found.group(0))}


def match_search(goal: str) -> dict[str, Any] | None:
    text = " ".join(goal.split()).strip(" .?!")
    if _MORE.search(text.lower()):
        return None
    for names, package in _APPS:
        for pattern in _PATTERNS:
            m = re.fullmatch(pattern.replace("{app}", names), text, re.IGNORECASE)
            if m and 0 < len(m.group("q")) <= MAX_QUERY:
                return {"kind": "SEARCH", "package": package, "query": m.group("q").strip()}
    return None
