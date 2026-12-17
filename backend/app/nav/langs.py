"""Language keys, script detection and schema-tolerant builders for the Navigation KB.

Saarthi speaks English, Tamil, Hindi, Kannada, Telugu and Malayalam. Every per-language
map in app.nav / app.recipes keys off the tuples below so adding a language is one edit.

`NavDescriptions` / `LocalizedText` live in app.agent.schemas. The builders here only pass
the language keys those models actually declare, so KB code never crashes on a model that
has not grown a language yet, and picks the new keys up automatically once it does.
"""
from __future__ import annotations

import re
from typing import Any

from app.agent.schemas import LocalizedText, NavDescriptions

# Native (non-English) languages, in the order they are listed everywhere.
NATIVE_LANGS: tuple[str, ...] = ("ta", "hi", "kn", "te", "ml")
# Every KB language key.
KB_LANGS: tuple[str, ...] = ("en", *NATIVE_LANGS)
# Plan / step-copy languages: every KB language plus Tamil code-mixed speech.
PLAN_LANGS: tuple[str, ...] = (*KB_LANGS, "ta_mixed")

# Romanized (code-mixed, Latin script) description key per native language.
ROMAN_KEYS: dict[str, str] = {lang: f"{lang}_roman" for lang in NATIVE_LANGS}
# Seed-file utterance bucket holding the romanized form of each native language.
SEED_ROMAN_BUCKETS: dict[str, str] = {
    "ta": "tanglish",
    "hi": "hinglish",
    "kn": "kanglish",
    "te": "tenglish",
    "ml": "manglish",
}

# Unicode blocks. Hindi is checked by Devanagari.
_SCRIPT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ta", re.compile(r"[஀-௿]")),
    ("hi", re.compile(r"[ऀ-ॿ]")),
    ("kn", re.compile(r"[ಀ-೿]")),
    ("te", re.compile(r"[ఀ-౿]")),
    ("ml", re.compile(r"[ഀ-ൿ]")),
)


def script_lang(text: str | None) -> str:
    """Return the KB language whose script appears in `text`, else 'en'."""
    if not text:
        return "en"
    for lang, pattern in _SCRIPT_PATTERNS:
        if pattern.search(text):
            return lang
    return "en"


def base_lang(language: str | None) -> str:
    """Map a language/locale tag ('ta_mixed', 'kn-IN', 'te', 'ml_IN') to a KB language key."""
    if not language:
        return "en"
    low = language.strip().lower().replace("_", "-")
    for lang in NATIVE_LANGS:
        if low == lang or low.startswith(f"{lang}-"):
            return lang
    for name, lang in _LANGUAGE_NAMES.items():
        if low.startswith(name):
            return lang
    # Legacy tags such as 'ta_mixed', 'tanglish' or 'hinglish'.
    for lang in NATIVE_LANGS:
        if low.startswith(lang):
            return lang
    return "en"


_LANGUAGE_NAMES: dict[str, str] = {
    "tamil": "ta",
    "hindi": "hi",
    "kannada": "kn",
    "telugu": "te",
    "malayalam": "ml",
    "kanglish": "kn",
    "tenglish": "te",
    "manglish": "ml",
}


def _supported(model: type[Any], data: dict[str, Any]) -> dict[str, Any]:
    fields = model.model_fields
    return {k: v for k, v in data.items() if k in fields}


def make_nav_descriptions(data: dict[str, list[str]]) -> NavDescriptions:
    """Build NavDescriptions keeping only the language keys the model declares.

    When the model has a native key ('kn') but no romanized key ('kn_roman'), the
    romanized phrases join the native list so code-mixed requests stay searchable.
    """
    fields = NavDescriptions.model_fields
    merged: dict[str, list[str]] = {k: list(v) for k, v in data.items() if k in fields}
    for lang, roman_key in ROMAN_KEYS.items():
        roman = data.get(roman_key)
        if roman and roman_key not in fields and lang in fields:
            existing = merged.setdefault(lang, [])
            existing.extend(r for r in roman if r not in existing)
    return NavDescriptions(**merged)


def make_localized_text(data: dict[str, str | None]) -> LocalizedText:
    """Build LocalizedText keeping only the language keys the model declares."""
    return LocalizedText(**_supported(LocalizedText, data))


def localized(text: LocalizedText, lang: str) -> str | None:
    """Read one language off LocalizedText, tolerating models without that key."""
    value = getattr(text, lang, None)
    return value if isinstance(value, str) else None


def descriptions_in(descs: NavDescriptions, key: str) -> list[str]:
    """Read one description list (e.g. 'kn' or 'kn_roman'), [] when the model lacks it."""
    value = getattr(descs, key, None)
    return list(value) if isinstance(value, list) else []


def all_roman_descriptions(descs: NavDescriptions) -> list[str]:
    """Every romanized (code-mixed Latin) description across languages."""
    out: list[str] = []
    for key in ROMAN_KEYS.values():
        out.extend(descriptions_in(descs, key))
    return out


def all_descriptions(descs: NavDescriptions) -> list[str]:
    """Every description: each KB language in order, then every romanized list."""
    out: list[str] = []
    for lang in KB_LANGS:
        out.extend(descriptions_in(descs, lang))
    out.extend(all_roman_descriptions(descs))
    return out


def descriptions_for_lang(descs: NavDescriptions, lang: str) -> list[str]:
    """Native + romanized descriptions for `lang`; English for 'en'.

    Falls back to English when a native language has no descriptions yet so a
    Kannada/Telugu/Malayalam user is never left with zero search candidates.
    """
    if lang in NATIVE_LANGS:
        native = [*descriptions_in(descs, lang), *descriptions_in(descs, ROMAN_KEYS[lang])]
        if native:
            return native
    return list(descs.en)
