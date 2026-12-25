"""Intent rung for action mode: requests that one Android intent can prefill, with no model call.

- OPEN_CALENDAR_EVENT: CalendarContract ACTION_INSERT with title, date, time (or all-day).
- SET_TIMER: AlarmClock ACTION_SET_TIMER with a length in seconds.
- SET_ALARM: AlarmClock ACTION_SET_ALARM with an hour and minute (the next time the clock shows it).
- SET_TORCH: the phone switches its own torch and reports the state it saw.
- DIAL and SEARCH: see action_lookups.py.
- WRITE_EMAIL: see action_email.py.

Dates are resolved against the phone's local date (sent with `action_start`), never the
server's clock. An ambiguous date or time returns a question instead of a guess.

English, Tamil (script and romanized) and Hindi (script and romanized) are covered.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.agent.action_email import match_email
from app.agent.action_lookups import match_dial, match_search
from app.agent.action_settings import match_torch

# Nothing is left to do once these have opened: no Save to press.
FINISHED_KINDS = frozenset({"SET_TIMER", "SET_ALARM", "SET_TORCH", "DIAL", "SEARCH", "WRITE_EMAIL"})

_MONTHS: dict[str, int] = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
    # Tamil
    "ஜனவரி": 1, "பிப்ரவரி": 2, "மார்ச்": 3, "ஏப்ரல்": 4, "மே": 5, "ஜூன்": 6, "ஜூலை": 7,
    "ஆகஸ்ட்": 8, "செப்டம்பர்": 9, "அக்டோபர்": 10, "நவம்பர்": 11, "டிசம்பர்": 12,
    # Hindi
    "जनवरी": 1, "फ़रवरी": 2, "फरवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5, "जून": 6,
    "जुलाई": 7, "अगस्त": 8, "सितंबर": 9, "सितम्बर": 9, "अक्टूबर": 10, "नवंबर": 11,
    "नवम्बर": 11, "दिसंबर": 12, "दिसम्बर": 12,
}

_WEEKDAYS: dict[str, int] = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5,
    "sunday": 6,
    "திங்கள்": 0, "செவ்வாய்": 1, "புதன்": 2, "வியாழன்": 3, "வெள்ளி": 4, "சனி": 5, "ஞாயிறு": 6,
    "सोमवार": 0, "मंगलवार": 1, "बुधवार": 2, "गुरुवार": 3, "शुक्रवार": 4, "शनिवार": 5,
    "रविवार": 6,
}

_CALENDAR_WORDS = (
    "calendar", "birthday", "anniversary", "appointment", "meeting", "event", "reminder",
    "remind me",
    "நாள்காட்டி", "காலண்டர்", "பிறந்தநாள்", "பிறந்த நாள்", "திருமண நாள்", "சந்திப்பு",
    "kalendar", "piranthanaal", "pirantha naal",
    "कैलेंडर", "जन्मदिन", "सालगिरह", "मीटिंग", "अपॉइंटमेंट", "janamdin", "janmdin",
)

_TIMER_WORDS = ("timer", "டைமர்", "टाइमर")
_ALARM_WORDS = ("alarm", "alaram", "wake me", "அலாரம்", "अलार्म", "ಅಲಾರಂ", "అలారం", "അലാറം")
# Changing or removing an alarm needs the clock app's own list.
_ALARM_OTHER = ("cancel", "delete", "remove", "stop", "off", "disable", "change", "edit", "snooze",
                "show", "every", "daily", "weekdays", "நீக்கு", "நிறுத்து", "அணை", "ஆஃப்", "தினமும்",
                "हटाओ", "बंद", "बदलो", "रोज", "रोज़", "band karo")

# A scheduling verb plus a date also means a calendar entry ("add dentist on 14 March").
_SCHEDULE_VERBS = (
    "add", "schedule", "put", "note", "mark", "remind", "save",
    "சேர்", "குறி", "நினைவூட்டு", "ஞாபகப்படுத்து", "serthu", "sethu", "ninaivoottu",
    "जोड़", "जोड़ो", "लिख", "लिखो", "याद दिला", "yaad dila", "jodo", "likho",
)

# Questions for an ambiguous request, in the user's language. The chip options are worded so
# that the goal plus the chosen option parses without ambiguity on the next attempt.
_QUESTIONS: dict[str, dict[str, tuple[str, list[str]]]] = {
    "which_date": {
        "en": ("Which day should I use?", ["Tomorrow", "Day after tomorrow"]),
        "ta": ("எந்த நாள் என்று சொல்லுங்கள்?", ["நாளை", "நாளை மறுநாள்"]),
        "ta_mixed": ("Endha naal-nu sollunga?", ["Naalai", "Naalai marunaal"]),
        "hi": ("कौन सा दिन रखूँ?", ["आने वाला कल", "आने वाला परसों"]),
        "kn": ("ಯಾವ ದಿನ ಇಡಲಿ?", ["Tomorrow", "Day after tomorrow"]),
        "te": ("ఏ రోజు పెట్టాలి?", ["Tomorrow", "Day after tomorrow"]),
        "ml": ("ഏത് ദിവസം വെക്കണം?", ["Tomorrow", "Day after tomorrow"]),
    },
    "am_pm": {
        "en": ("Morning or evening?", ["Morning", "Evening"]),
        "ta": ("காலையா மாலையா?", ["காலை", "மாலை"]),
        "ta_mixed": ("Kaalaiya maalaiya?", ["Kaalai", "Maalai"]),
        "hi": ("सुबह या शाम?", ["सुबह", "शाम"]),
        "kn": ("ಬೆಳಿಗ್ಗೆಯೋ ಸಂಜೆಯೋ?", ["Morning", "Evening"]),
        "te": ("ఉదయమా సాయంత్రమా?", ["Morning", "Evening"]),
        "ml": ("രാവിലെയോ വൈകുന്നേരമോ?", ["Morning", "Evening"]),
    },
    # NEEDS NATIVE REVIEW: kn, te, ml.
    "alarm_time": {
        "en": ("What time should the alarm ring?", ["6 am", "7 am", "8 am"]),
        "ta": ("அலாரம் எத்தனை மணிக்கு அடிக்க வேண்டும்?", ["6 am", "7 am", "8 am"]),
        "ta_mixed": ("Alarm ethana manikku?", ["6 am", "7 am", "8 am"]),
        "hi": ("अलार्म कितने बजे बजे?", ["6 am", "7 am", "8 am"]),
        "kn": ("ಅಲಾರಂ ಎಷ್ಟು ಗಂಟೆಗೆ?", ["6 am", "7 am", "8 am"]),
        "te": ("అలారం ఎన్ని గంటలకు?", ["6 am", "7 am", "8 am"]),
        "ml": ("അലാറം എത്ര മണിക്ക്?", ["6 am", "7 am", "8 am"]),
    },
    "email_text": {
        "en": ("What should the email say?", []),
        "ta": ("மின்னஞ்சலில் என்ன எழுத வேண்டும்?", []),
        "ta_mixed": ("Email-la enna ezhudhanum?", []),
        "hi": ("ईमेल में क्या लिखना है?", []),
        "kn": ("ಇಮೇಲ್‌ನಲ್ಲಿ ಏನು ಬರೆಯಬೇಕು?", []),
        "te": ("ఈమెయిల్‌లో ఏమి రాయాలి?", []),
        "ml": ("ഇമെയിലിൽ എന്താണ് എഴുതേണ്ടത്?", []),
    },
    "timer_length": {
        "en": ("How long should the timer be?", ["5 minutes", "10 minutes", "30 minutes"]),
        "ta": ("டைமர் எவ்வளவு நேரம்?", ["5 நிமிடம்", "10 நிமிடம்", "30 நிமிடம்"]),
        "ta_mixed": ("Timer evvalavu neram?", ["5 minutes", "10 minutes", "30 minutes"]),
        "hi": ("टाइमर कितनी देर का?", ["5 मिनट", "10 मिनट", "30 मिनट"]),
        "kn": ("ಟೈಮರ್ ಎಷ್ಟು ಹೊತ್ತು?", ["5 minutes", "10 minutes", "30 minutes"]),
        "te": ("టైమర్ ఎంత సేపు?", ["5 minutes", "10 minutes", "30 minutes"]),
        "ml": ("ടൈമർ എത്ര നേരം?", ["5 minutes", "10 minutes", "30 minutes"]),
    },
}


def _question(code: str, language: str) -> tuple[str, list[str]]:
    table = _QUESTIONS[code]
    q, opts = table.get(language) or table["en"]
    return q, list(opts)


@dataclass
class IntentMatch:
    """A prefillable intent, or a question when a needed detail is missing or ambiguous."""

    kind: str
    spec: dict[str, Any] = field(default_factory=dict)
    question: str | None = None
    options: list[str] = field(default_factory=list)


def _norm(text: str) -> str:
    return " ".join(text.lower().replace(",", " ").split())


def _contains_any(text: str, words: tuple[str, ...]) -> bool:
    for w in words:
        if w.isascii():
            if re.search(rf"\b{re.escape(w)}\b", text):
                return True
        elif w in text:
            return True
    return False


def _future_date(today: date, month: int, day: int, year: int | None) -> date | None:
    try:
        if year is not None:
            return date(year, month, day)
        candidate = date(today.year, month, day)
        if candidate < today:
            candidate = date(today.year + 1, month, day)
        return candidate
    except ValueError:
        return None


@dataclass
class _DateResult:
    value: date | None = None
    ambiguous: bool = False
    span: tuple[int, int] | None = None


def parse_date(text: str, today: date) -> _DateResult:
    """Find one date in the text. Relative words resolve against [today] (the phone's date)."""
    t = _norm(text)

    # "day after tomorrow" before "tomorrow".
    for words, delta in (
        (("day after tomorrow", "நாளை மறுநாள்", "naalai marunaal", "naalai maru naal",
          "आने वाला परसों", "aane wala parson"), 2),
        (("tomorrow", "நாளை", "naalai", "nalaikku", "நாளைக்கு", "आने वाला कल",
          "aane wala kal"), 1),
        (("today", "இன்று", "இன்னைக்கு", "indru", "innaikku", "आज", "aaj"), 0),
    ):
        for w in words:
            m = re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t)
            if m:
                return _DateResult(today + timedelta(days=delta), span=m.span())

    # Hindi "कल" / "परसों" mean both yesterday and tomorrow (and the day before/after): ask.
    for w in ("कल", "परसों", "kal", "parson"):
        m = re.search(rf"(?<!\w){re.escape(w)}(?!\w)", t)
        if m:
            return _DateResult(ambiguous=True, span=m.span())

    month_alt = "|".join(sorted((re.escape(k) for k in _MONTHS), key=len, reverse=True))
    # 14 March [2027] / 14th of March
    m = re.search(
        rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?\s+({month_alt})(?!\w)(?:\s+(\d{{4}}))?", t
    )
    if m:
        d = _future_date(today, _MONTHS[m.group(2)], int(m.group(1)),
                         int(m.group(3)) if m.group(3) else None)
        return _DateResult(d, ambiguous=d is None, span=m.span())
    # March 14[th] [2027]
    m = re.search(rf"(?<!\w)({month_alt})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?!\d)(?:\s+(\d{{4}}))?", t)
    if m:
        d = _future_date(today, _MONTHS[m.group(1)], int(m.group(2)),
                         int(m.group(3)) if m.group(3) else None)
        return _DateResult(d, ambiguous=d is None, span=m.span())
    # 14/3[/2027]: day/month, the Indian order.
    m = re.search(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}))?(?!\d)", t)
    if m:
        d = _future_date(today, int(m.group(2)), int(m.group(1)),
                         int(m.group(3)) if m.group(3) else None)
        return _DateResult(d, ambiguous=d is None, span=m.span())

    # next Friday / this Friday / Friday / வெள்ளிக்கிழமை / शुक्रवार
    day_alt = "|".join(sorted((re.escape(k) for k in _WEEKDAYS), key=len, reverse=True))
    m = re.search(rf"(?:(next|this|அடுத்த|अगले|agle)\s+)?({day_alt})", t)
    if m:
        target = _WEEKDAYS[m.group(2)]
        ahead = (target - today.weekday()) % 7
        if m.group(1) in ("next", "அடுத்த", "अगले", "agle") and ahead == 0:
            ahead = 7
        elif ahead == 0:
            ahead = 7  # "Friday" said on a Friday means the next one.
        return _DateResult(today + timedelta(days=ahead), span=m.span())
    return _DateResult()


@dataclass
class _TimeResult:
    hour: int | None = None
    minute: int = 0
    ambiguous: bool = False
    span: tuple[int, int] | None = None


_MORNING = ("morning", "காலை", "kaalai", "kalai", "सुबह", "subah", "सवेरे")
_AFTERNOON = ("afternoon", "மதியம்", "mathiyam", "दोपहर", "dopahar")
_EVENING = ("evening", "மாலை", "maalai", "शाम", "shaam", "sham")
_NIGHT = ("night", "இரவு", "iravu", "रात", "raat")


def parse_time(text: str) -> _TimeResult:
    t = _norm(text)
    m = re.search(r"(?<!\d)(\d{1,2})(?::|\.)?(\d{2})?\s*(a\.?m\.?|p\.?m\.?)(?!\w)", t)
    if m:
        hour = int(m.group(1)) % 12
        if m.group(3).startswith("p"):
            hour += 12
        return _TimeResult(hour, int(m.group(2) or 0), span=m.span())
    m = re.search(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)", t)
    if m:
        hour = int(m.group(1))
        # "6:30 in the evening" is 18:30.
        if 1 <= hour < 12 and _contains_any(t, _AFTERNOON + _EVENING + _NIGHT):
            hour += 12
        return _TimeResult(hour, int(m.group(2)), span=m.span())
    # "9 baje" / "9 बजे" / "9 மணி" / "at 9" with an optional part of day.
    m = re.search(r"(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(?:बजे|baje|மணிக்கு|மணி|mani|o'?clock)", t)
    if m is None:
        m = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?(?!\d)", t)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        if hour > 23:
            return _TimeResult(ambiguous=True, span=m.span())
        if hour >= 13 or hour == 0:
            return _TimeResult(hour, minute, span=m.span())
        if _contains_any(t, _MORNING):
            return _TimeResult(hour % 12, minute, span=m.span())
        if _contains_any(t, _AFTERNOON + _EVENING + _NIGHT):
            return _TimeResult(hour % 12 + 12, minute, span=m.span())
        return _TimeResult(ambiguous=True, span=m.span())
    return _TimeResult()


_TITLE_PREFIX = re.compile(
    r"^(please\s+)?(can you\s+)?(add|create|put|save|set|schedule|make|mark|note)"
    r"(\s+an?|\s+the)?(\s+(calendar\s+)?(event|entry|reminder))?(\s+(for|of))?\s+",
    re.IGNORECASE,
)
_TITLE_TAIL = re.compile(
    r"\s+(to|in|on|into)\s+(my\s+|the\s+)?calendar\b.*$|\s+(on|at|for)\s*$", re.IGNORECASE
)


def _extract_title(text: str, spans: list[tuple[int, int]]) -> str:
    t = _norm(text)
    for start, end in sorted((s for s in spans if s), reverse=True):
        t = t[:start] + " | " + t[end:]
    # A preposition that introduced a removed date or time goes with it ("at 5 pm").
    t = re.sub(r"\b(on|at|for|by|from)\s+\|", " ", t).replace("|", " ")
    t = re.sub(r"^(please\s+)?remind me(\s+(to|about|of))?\s+", "", t.strip())
    # Ambiguous day words that a later answer resolved are not part of the title.
    t = re.sub(r"(?<!\w)(kal|कल|parson|परसों)(?!\w)", " ", t)
    t = re.sub(r"\b(on|at|for|in the|in)\s+(on|at|for)\b", " ", t)
    for words in (_MORNING, _AFTERNOON, _EVENING, _NIGHT):
        for w in words:
            t = re.sub(rf"(?<!\w){re.escape(w)}(?!\w)", " ", t)
    t = " ".join(t.split())
    t = _TITLE_PREFIX.sub("", t)
    t = _TITLE_TAIL.sub("", t)
    t = re.sub(r"\s+(on|at|for|in)$", "", t).strip(" .")
    t = re.sub(r"^(on|at|for)\s+", "", t)
    if not t:
        return "Event"
    return t[:1].upper() + t[1:80]


_TIMER = re.compile(
    r"(\d{1,3})\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|நிமிடம்|நிமிஷம்|மணி\s*நேரம்|"
    r"मिनट|घंटे|घंटा|सेकंड)"
)


def match_timer(text: str, language: str = "en") -> IntentMatch | None:
    t = _norm(text)
    if not _contains_any(t, _TIMER_WORDS):
        return None
    m = _TIMER.search(t)
    if m is None:
        q, opts = _question("timer_length", language)
        return IntentMatch("SET_TIMER", question=q, options=opts)
    n = int(m.group(1))
    unit = m.group(2)
    if unit.startswith(("hour", "hr", "மணி", "घंट")):
        seconds = n * 3600
    elif unit.startswith(("min", "நிமி", "मिनट")):
        seconds = n * 60
    else:
        seconds = n
    if not 1 <= seconds <= 24 * 3600:
        q, opts = _question("timer_length", language)
        return IntentMatch("SET_TIMER", question=q, options=opts)
    return IntentMatch("SET_TIMER", spec={"kind": "SET_TIMER", "seconds": seconds})


_PART_OF_DAY = re.compile(r"(?<!\w)[ap]\.?m\.?(?!\w)")


def match_alarm(text: str, today: date, language: str = "en") -> IntentMatch | None:
    t = _norm(text)
    if not _contains_any(t, _ALARM_WORDS) or _contains_any(t, _ALARM_OTHER):
        return None
    day = parse_date(text, today)
    if day.ambiguous or (day.value is not None and (day.value - today).days > 1):
        return None  # an alarm rings the next time the clock shows it, not on a later date
    tm = parse_time(re.sub(r"\bfor (?=\d)", "at ", t))
    if tm.hour is None and not tm.ambiguous:
        return IntentMatch("SET_ALARM", question=_question("alarm_time", language)[0],
                           options=_question("alarm_time", language)[1])
    said = _PART_OF_DAY.search(t) or _contains_any(t, _MORNING + _AFTERNOON + _EVENING + _NIGHT)
    if tm.hour is None or (1 <= tm.hour <= 12 and not said):
        q, opts = _question("am_pm", language)
        return IntentMatch("SET_ALARM", question=q, options=opts)
    return IntentMatch("SET_ALARM",
                       spec={"kind": "SET_ALARM", "hour": tm.hour, "minutes": tm.minute})


def match_calendar(text: str, today: date, language: str = "en") -> IntentMatch | None:
    t = _norm(text)
    d = parse_date(text, today)
    if d.value is None and not d.ambiguous:
        return None  # no date at all: not a one-intent request
    if not (_contains_any(t, _CALENDAR_WORDS) or _contains_any(t, _SCHEDULE_VERBS)):
        return None
    if d.ambiguous or d.value is None:
        q, opts = _question("which_date", language)
        return IntentMatch("OPEN_CALENDAR_EVENT", question=q, options=opts)
    tm = parse_time(text)
    if tm.ambiguous:
        q, opts = _question("am_pm", language)
        return IntentMatch("OPEN_CALENDAR_EVENT", question=q, options=opts)
    title = _extract_title(text, [s for s in (d.span, tm.span) if s])
    spec: dict[str, Any] = {
        "kind": "OPEN_CALENDAR_EVENT",
        "title": title,
        "date": d.value.isoformat(),
        "all_day": tm.hour is None,
    }
    if tm.hour is not None:
        spec["time"] = f"{tm.hour:02d}:{tm.minute:02d}"
        spec["duration_minutes"] = 60
    return IntentMatch("OPEN_CALENDAR_EVENT", spec=spec)


def match_intent(text: str, today: date, language: str = "en") -> IntentMatch | None:
    """The intent rung: a prefillable request, or None (go to the next rung)."""
    email = match_email(text)
    if email is not None:
        if email["text"]:
            return IntentMatch("WRITE_EMAIL", spec=email)
        question, _ = _question("email_text", language)
        return IntentMatch("WRITE_EMAIL", spec=email, question=question)
    spec = match_dial(text) or match_search(text)
    if spec is not None:
        return IntentMatch(spec["kind"], spec=spec)
    torch = match_torch(text)
    if torch is not None:
        return IntentMatch("SET_TORCH", spec={"kind": "SET_TORCH", "on": torch == "on"})
    return (match_timer(text, language) or match_alarm(text, today, language)
            or match_calendar(text, today, language))
