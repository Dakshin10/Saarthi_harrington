"""Dialer and search requests that one Android intent can open, with no model call.

- DIAL: the phone's dialer with the number typed in. The user presses the call button.
- SEARCH: the results page of YouTube, Google Maps, the Play Store or the web for the user's own
  words. With "play", the YouTube video itself.

Both only open a page. Whole sentences must match: a longer request goes to the model.
"""
from __future__ import annotations

import re
from typing import Any

from app.agent.action_apps import media_app_for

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
    r"\b(?:and|then)\b.*\b(?:play|open|send|share|click|tap|press|call|book|start|navigate|"
    r"type|write|post|select)\b"
    r"|\b(?:settings?|notifications?|history|subscriptions?|my (?:videos|chats|places))\b"
)
MAX_QUERY = 100

# Only split an explicit search followed by a separate instruction. Never send
# the rest of a compound request (e.g. a private draft) to a search provider.
_SEARCH_FIRST = re.compile(
    r"(?P<search>(?:open |go to |start )?(?:the )?(?:you ?tube|google maps|play store|chrome)"
    r"(?: app)?(?: and| then|,)* search(?: for)? (?P<query>.+?))"
    r"(?:,? (?:and |then )+|, )(?P<rest>.+)", re.IGNORECASE,
)


def initial_search(goal: str) -> dict[str, Any] | None:
    """A non-terminal search. Only use the original, explicitly delimited query."""
    parts = _SEARCH_FIRST.fullmatch(" ".join(goal.split()))
    if not parts or not re.match(r"(?:open|play|tap|select)\s", parts["rest"], re.I):
        return None
    if re.search(r"[,;:]|\b(?:send|post|type|write|comment|password|otp|pin)\b",
                 parts["query"], re.I):
        return None
    return match_search(parts["search"])


def quoted_comment(goal: str) -> str | None:
    """An explicit final draft, with no subsequent instruction to send it."""
    match = re.search(
        r"\bcomments?\b[^\n]*?\btype\s+(?:this comment\s*)?"
        r"(?:'([^'\n]{1,300})'|\"([^\"\n]{1,300})\"|“([^”\n]{1,300})”)"
        r"(?: in(?:to)? the comments? (?:box|field|section|editor))?"
        r"(?:,? (?:but )?(?:without|do not|don't) (?:post|send|submit|publish)(?:ing)?"
        r"(?: it| the comment)?)?\.?$",
        goal, re.I,
    )
    return next(filter(None, match.groups()), None) if match else None


_IN_APP = re.compile(
    _POLITE + r"(?:search(?: for)?|find(?: me)?|look (?:up|for)) (?:the |some )?(?!(?:for |some |the )*my\b)(?P<q>.+) "
    r"(?:on|in|using) (?:the )?[\w' ]+?(?: app)?", re.IGNORECASE)


def words_searched_in_app(goal: str) -> str | None:
    """What to look for in "search for biryani on Zomato", whichever app it names."""
    text = " ".join(goal.split()).strip(" .?!")
    found = None if _MORE.search(text.lower()) else _IN_APP.fullmatch(text)
    return found.group("q").strip() if found else None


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
        return _match_video(text)  # "open YouTube and play ..." is one request
    for names, package in _APPS:
        for pattern in _PATTERNS:
            m = re.fullmatch(pattern.replace("{app}", names), text, re.IGNORECASE)
            if m and 0 < len(m.group("q")) <= MAX_QUERY:
                return {"kind": "SEARCH", "package": package, "query": m.group("q").strip()}
    return _match_video(text)


# "Open Stranger Things video": a title to look up on YouTube and play. NEEDS NATIVE REVIEW: every
# word but the English, Tamil and Hindi ones.
_PLAY = r"(?:play|watch|open|show(?: me)?|put on|start)"
_TUBE = _APPS[1][0]
_ON_TUBE = rf"(?: (?:on|in|from) (?:the )?(?:{_TUBE})(?: app)?)?"
_THING = r"(?:trailers?|songs?|movies?|episodes?)"
_VIDEO_PATTERNS = (
    _POLITE + _PLAY + r" (?:the |a )?(?P<q>.+?) videos?" + _ON_TUBE,
    _POLITE + _PLAY + r" (?:the |a )?(?P<q>.+? " + _THING + r")" + _ON_TUBE,
    _POLITE + r"(?:play|watch) (?P<q>.+?) (?:on|in|from) (?:the )?(?:" + _TUBE + r")(?: app)?",
    _POLITE + r"(?:open|go to|start) (?:the )?(?:" + _TUBE + r")(?: app)?(?: and| then|,)* "
    r"(?:play|watch) (?P<q>.+?)(?: videos?)?",
    r"(?P<q>.+?) (?:video|வீடியோவை|வீடியோ) (?:podu|podunga|kaattu|open pannu|play pannu|"
    r"open pannunga|play pannunga|போடு|போடுங்க|போடுங்கள்|காட்டு|திற|திறங்கள்|ப்ளே பண்ணு)",
    r"(?P<q>.+?)(?: का| की| के| ka| ki)? (?:video|वीडियो|विडियो) (?:chalao|lagao|dikhao|kholo|"
    r"चलाओ|चलाइए|लगाओ|दिखाओ|खोलो|खोलिए)",
    r"(?P<q>.+?) (?:video|ವೀಡಿಯೊ|ವಿಡಿಯೋ) (?:haaku|ಹಾಕು|ಹಾಕಿ|ತೋರಿಸು|ತೋರಿಸಿ|ತೆರೆಯಿರಿ|ಪ್ಲೇ ಮಾಡಿ)",
    r"(?P<q>.+?) (?:video|వీడియో) (?:pettu|పెట్టు|పెట్టండి|చూపించు|చూపించండి|తెరవండి|ప్లే చేయండి)",
    r"(?P<q>.+?) (?:video|വീഡിയോ) (?:vekku|വെക്കൂ|കാണിക്കൂ|തുറക്കൂ|പ്ലേ ചെയ്യൂ)",
)
# A video on the phone or in a chat, one that is already open, or no title at all.
_NOT_A_TITLE = re.compile(
    r"\b(?:my|our|this|that|last|first|next|gallery|camera|photos?|whats ?app|facebook|instagram|"
    r"telegram|status|calls?|recorded|downloaded|sent|and)\b|^(?:an?|the|some|any|new|music|"
    r"(?:the |a |some )?(?:songs?|videos?|movies?|music|trailers?|episodes?))$", re.IGNORECASE)


# "Open prime video" names an app, and "how to make a video" is a question cut in half.
_APP_OR_HALF = re.compile(
    rf"(?:{_TUBE}|yt|(?:amazon )?prime|mx(?: player)?|vlc)|.+ (?:an?|the)", re.IGNORECASE)


def _match_video(text: str) -> dict[str, Any] | None:
    if media_app_for(text) is not None:
        return None  # "open Hotstar movies" names its own app
    for pattern in _VIDEO_PATTERNS:
        m = re.fullmatch(pattern, text, re.IGNORECASE)
        query = m.group("q").strip() if m else ""
        if query and len(query) <= MAX_QUERY and not (
                _NOT_A_TITLE.search(query) or _APP_OR_HALF.fullmatch(query)):
            return {"kind": "SEARCH", "package": YOUTUBE, "query": query, "play": True}
    return None
