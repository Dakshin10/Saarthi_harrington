"""Text preparation before neural TTS.

- Language reconcile: speak in the script actually present in the text.
- Numbers: 5+ digit runs (OTP, phone, account) are read digit by digit;
  rupee amounts are read as amounts.
- Tone: an unspoken audio tag for expressive models (ElevenLabs v3), from a small rule table.

Ported from Maga voice/common.py (Hindi-only there) and extended to Tamil, Kannada,
Telugu, Malayalam and English.
"""

from __future__ import annotations

import re

_LOCALES = {
    "en": "en-IN",
    "ta": "ta-IN",
    "ta_mixed": "ta-IN",
    "hi": "hi-IN",
    "kn": "kn-IN",
    "te": "te-IN",
    "ml": "ml-IN",
}

_DIGIT_WORDS = {
    "hi-IN": ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ"],
    "ta-IN": ["பூஜ்ஜியம்", "ஒன்று", "இரண்டு", "மூன்று", "நான்கு", "ஐந்து", "ஆறு", "ஏழு", "எட்டு", "ஒன்பது"],
    "kn-IN": ["ಸೊನ್ನೆ", "ಒಂದು", "ಎರಡು", "ಮೂರು", "ನಾಲ್ಕು", "ಐದು", "ಆರು", "ಏಳು", "ಎಂಟು", "ಒಂಬತ್ತು"],
    "te-IN": ["సున్నా", "ఒకటి", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు", "ఏడు", "ఎనిమిది", "తొమ్మిది"],
    "ml-IN": ["പൂജ്യം", "ഒന്ന്", "രണ്ട്", "മൂന്ന്", "നാല്", "അഞ്ച്", "ആറ്", "ഏഴ്", "എട്ട്", "ഒമ്പത്"],
}
_RUPEES = {
    "en-IN": "rupees",
    "hi-IN": "रुपये",
    "ta-IN": "ரூபாய்",
    "kn-IN": "ರೂಪಾಯಿ",
    "te-IN": "రూపాయలు",
    "ml-IN": "രൂപ",
}
_RANGE_WORD = {
    "en-IN": "to",
    "hi-IN": "से",
    "ta-IN": "முதல்",
    "kn-IN": "ರಿಂದ",
    "te-IN": "నుండి",
    "ml-IN": "മുതൽ",
}

# Unicode block of each Indic script Saarthi speaks, keyed by Saarthi language code.
_SCRIPT_BLOCKS: dict[str, tuple[str, str]] = {
    "ta": ("\u0b80", "\u0bff"),
    "hi": ("\u0900", "\u097f"),
    "kn": ("\u0c80", "\u0cff"),
    "te": ("\u0c00", "\u0c7f"),
    "ml": ("\u0d00", "\u0d7f"),
}

_AMOUNT = r"\d+(?:,\d+)*(?:\.\d+)?"
_MONEY_RE = re.compile(
    rf"(?:₹|\bRs\.?|\bINR)\s*({_AMOUNT})(?:\s*[-–]\s*(?:₹|\bRs\.?)?\s*({_AMOUNT}))?",
    re.IGNORECASE,
)
_RUPEE_WORDS = "|".join(re.escape(w) for w in _RUPEES.values())
# A 5+ digit run that is not part of a decimal or grouped number,
# and not an amount already followed by its currency word.
_LONG_DIGITS_RE = re.compile(
    rf"(?<!\d)(?<!\d[.,])\d{{5,}}(?!\d)(?![.,]\d)(?!\s*(?:{_RUPEE_WORDS}))"
)

DEFAULT_TONE = "[warmly]"
# First match wins. English uses word boundaries; Indic scripts use plain substrings
# (Python's \b is unreliable around combining vowel signs).
_TONES: list[tuple[str, re.Pattern[str]]] = [
    (
        "[serious, firm but kind]",
        re.compile(
            r"\bscam|\bfraud|\bdon'?t share|\bdo not share|\bnever share"
            r"|धोखा|फ्रॉड|शेयर मत|मत बताइए|மோசடி|பகிர வேண்டாம்|சொல்ல வேண்டாம்"
            r"|ಮೋಸ|ಹಂಚಿಕೊಳ್ಳಬೇಡಿ|ಹೇಳಬೇಡಿ|మోసం|షేర్ చేయకండి|చెప్పకండి"
            r"|തട്ടിപ്പ്|പങ്കിടരുത്|പറയരുത്",
            re.IGNORECASE,
        ),
    ),
    (
        "[calm, reassuring]",
        re.compile(
            r"\bstop here\b|\bplease wait\b|रुकिए|காத்திருங்கள்|நிறுத்துங்கள்"
            r"|ಸ್ವಲ್ಪ ಕಾಯಿರಿ|ನಿಲ್ಲಿಸಿ|ఆగండి|వేచి ఉండండి|കാത്തിരിക്കൂ|നിർത്തൂ",
            re.IGNORECASE,
        ),
    ),
    (
        "[softly, apologetic]",
        re.compile(
            r"\bsorry\b|माफ़|माफ|மன்னிக்கவும்|ಕ್ಷಮಿಸಿ|క్షమించండి|ക്ഷമിക്കണം", re.IGNORECASE
        ),
    ),
    (
        "[warmly, happy]",
        re.compile(
            r"\bwell done\b|\bgreat\b|\bdone\b|शाबाश|बहुत बढ़िया|हो गया|முடிந்தது|சூப்பர்"
            r"|ಶಭಾಷ್|ಮುಗಿಯಿತು|ಆಯಿತು|శభాష్|అయిపోయింది|పూర్తయింది|കൊള്ളാം|കഴിഞ്ഞു|പൂർത്തിയായി",
            re.IGNORECASE,
        ),
    ),
]


def _scripts_present(text: str) -> set[str]:
    """Saarthi language codes whose Indic script has at least one letter in text."""
    found: set[str] = set()
    for ch in text:
        for code, (lo, hi) in _SCRIPT_BLOCKS.items():
            if lo <= ch <= hi:
                found.add(code)
                break
    return found


def reconcile_tts_language(text: str, language: str) -> str:
    """Ensure TTS language matches the actual script present in text (presence, not majority)."""
    low = language.strip().lower()
    short = "ta" if low == "ta_mixed" else low.split("-")[0]
    present = _scripts_present(text)
    if short in present:
        return short
    # No letter of her own script: speak whichever Indic script is there (fixed order).
    for code in ("ta", "hi", "kn", "te", "ml"):
        if code in present:
            return code
    return "en"


def locale_for(language: str) -> str:
    """Saarthi language code (en, ta, ta_mixed, hi, kn, te, ml) -> BCP-47 provider locale."""
    return _LOCALES.get(language.strip().lower(), "en-IN")


def _speak_digits(run: str, locale: str) -> str:
    words = _DIGIT_WORDS.get(locale)
    if words is None:
        return " ".join(run)
    return " ".join(words[int(d)] for d in run)


def normalize_for_tts(text: str, locale: str) -> str:
    """Rupee amounts -> '<n> rupees'; 5+ digit runs -> digit by digit.

    Shorter numbers are left to the provider.
    """
    rupees = _RUPEES.get(locale, _RUPEES["en-IN"])
    range_word = _RANGE_WORD.get(locale, _RANGE_WORD["en-IN"])

    def money(m: re.Match[str]) -> str:
        low = m.group(1).replace(",", "")
        if m.group(2):
            return f"{low} {range_word} {m.group(2).replace(',', '')} {rupees}"
        return f"{low} {rupees}"

    text = _MONEY_RE.sub(money, text)
    return _LONG_DIGITS_RE.sub(lambda m: _speak_digits(m.group(0), locale), text)


def tone_for(text: str) -> str:
    """Audio tag for expressive TTS models; rule-based and instant, never spoken."""
    return next((tag for tag, rx in _TONES if rx.search(text)), DEFAULT_TONE)


# ---- B03: clause-by-clause synthesis ------------------------------------------------------

# Lines shorter than this are synthesised whole: splitting buys no time.
CLAUSE_SPLIT_FROM = 80
# A clause shorter than this joins its neighbour, so a "Yes." is never its own request.
MIN_CLAUSE = 30
# A sentence end (".", "?", "!", Hindi danda) followed by space. "2.5" and "8.30" never match.
_CLAUSE_END_RE = re.compile(r"(?<=[.?!।])\s+")


def split_clauses(text: str) -> list[str]:
    """Sentence-sized pieces of a long line, in order; joining them with spaces gives the line."""
    line = text.strip()
    if len(line) < CLAUSE_SPLIT_FROM:
        return [line] if line else []
    parts: list[str] = []
    buffer = ""
    for piece in _CLAUSE_END_RE.split(line):
        buffer = f"{buffer} {piece}" if buffer else piece
        if len(buffer) >= MIN_CLAUSE:
            parts.append(buffer)
            buffer = ""
    if buffer:
        if parts:
            parts[-1] = f"{parts[-1]} {buffer}"
        else:
            parts.append(buffer)
    return parts
