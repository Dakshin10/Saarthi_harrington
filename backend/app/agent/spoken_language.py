"""A02: answer in the language she spoke this turn.

The transcript's script decides: Tamil letters give `ta`, Devanagari gives `hi`, Kannada
letters give `kn`, Telugu letters give `te`, Malayalam letters give `ml`.
Latin text decides nothing (Tanglish, Hinglish, English and "ok" all look alike), so
her saved language stays. Her saved setting is never changed: the result is a copy
used for this turn only.
"""

from __future__ import annotations

from typing import Literal

from app.agent.schemas import Preferences

SpokenLanguage = Literal["ta", "hi", "kn", "te", "ml"]

_TAMIL = (0x0B80, 0x0BFF)
_DEVANAGARI = (0x0900, 0x097F)
_KANNADA = (0x0C80, 0x0CFF)
_TELUGU = (0x0C00, 0x0C7F)
_MALAYALAM = (0x0D00, 0x0D7F)
# One stray letter (a mis-heard syllable) must not flip the reply language.
MIN_LETTERS = 2

_SCRIPT_BLOCKS: dict[SpokenLanguage, tuple[int, int]] = {
    "ta": _TAMIL,
    "hi": _DEVANAGARI,
    "kn": _KANNADA,
    "te": _TELUGU,
    "ml": _MALAYALAM,
}

_CAPTION_SCRIPT = {
    "ta": "tamil",
    "hi": "devanagari",
    "kn": "kannada",
    "te": "telugu",
    "ml": "malayalam",
}


def _count(text: str, block: tuple[int, int]) -> int:
    lo, hi = block
    return sum(1 for ch in text if lo <= ord(ch) <= hi)


def spoken_script_language(text: str) -> SpokenLanguage | None:
    """The language whose script is the only Indic script in the transcript; None otherwise."""
    counts = {lang: _count(text, block) for lang, block in _SCRIPT_BLOCKS.items()}
    present = [lang for lang, n in counts.items() if n > 0]
    if len(present) != 1:
        return None
    only = present[0]
    return only if counts[only] >= MIN_LETTERS else None


def prefs_for_turn(saved: Preferences, text: str) -> Preferences:
    """Her preferences for this turn: the spoken language when the script is clear."""
    spoken = spoken_script_language(text)
    if spoken is None or saved.language == spoken:
        return saved
    if spoken == "ta" and saved.language == "ta_mixed":
        return saved
    return saved.model_copy(
        update={"language": spoken, "caption_script": _CAPTION_SCRIPT[spoken]}
    )


# What each Saarthi language code means, for LLM prompts: a bare "kn" or "ml" is easy for a
# model to misread, so prompts name the language and the script the reply must be written in.
_LANGUAGE_LABELS = {
    "en": "en (English)",
    "ta": "ta (Tamil, in Tamil script)",
    "ta_mixed": "ta_mixed (Tamil in Tamil script, keeping common English app words)",
    "hi": "hi (Hindi, in Devanagari script)",
    "kn": "kn (Kannada, in Kannada script)",
    "te": "te (Telugu, in Telugu script)",
    "ml": "ml (Malayalam, in Malayalam script)",
}


def language_label(code: str | None) -> str:
    """Prompt-ready name of a Saarthi language code, e.g. 'kn (Kannada, in Kannada script)'."""
    low = (code or "en").strip().lower()
    return _LANGUAGE_LABELS.get(low, low or "en")
