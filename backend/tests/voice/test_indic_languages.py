"""Kannada, Telugu and Malayalam in the voice layer: STT codes, TTS text, speakers, warm lines."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.integrations.voice.service import (
    _ACKS,
    _CELEBRATION,
    _STARTUP_LANGUAGES,
    _eleven_voices,
    _sarvam_voice,
    ack_text,
    startup_lines,
)
from app.integrations.voice.stt import _short_language
from app.integrations.voice.text import (
    DEFAULT_TONE,
    locale_for,
    normalize_for_tts,
    reconcile_tts_language,
    tone_for,
)

NEW = ("kn", "te", "ml")
_BLOCKS = {"kn": (0x0C80, 0x0CFF), "te": (0x0C00, 0x0C7F), "ml": (0x0D00, 0x0D7F)}


def _settings() -> Settings:
    return Settings(database_url="sqlite+aiosqlite://", jwt_secret="x")  # type: ignore[call-arg]


def _in_script(text: str, lang: str) -> bool:
    lo, hi = _BLOCKS[lang]
    return any(lo <= ord(ch) <= hi for ch in text)


@pytest.mark.parametrize(
    ("code", "short"),
    [
        ("kn-IN", "kn"),
        ("te-IN", "te"),
        ("ml-IN", "ml"),
        ("kn", "kn"),
        ("KAN", "kn"),
        ("tel", "te"),
        ("mal", "ml"),
        ("ta-IN", "ta"),
        ("hin", "hi"),
        ("fr-FR", None),
        (None, None),
    ],
)
def test_stt_short_language_maps_new_languages(code: str | None, short: str | None) -> None:
    assert _short_language(code) == short


@pytest.mark.parametrize(
    ("locale", "first", "last"),
    [
        ("kn-IN", "ಸೊನ್ನೆ", "ಒಂಬತ್ತು"),
        ("te-IN", "సున్నా", "తొమ్మిది"),
        ("ml-IN", "പൂജ്യം", "ഒമ്പത്"),
    ],
)
def test_long_number_is_read_digit_by_digit_in_new_languages(
    locale: str, first: str, last: str
) -> None:
    spoken = normalize_for_tts("OTP 09 0 0 9", locale)  # short runs stay as digits
    assert "09" in spoken
    spoken = normalize_for_tts("Code 0123456789", locale)
    words = spoken.removeprefix("Code ").split(" ")
    assert len(words) == 10
    assert words[0] == first and words[-1] == last


@pytest.mark.parametrize(
    ("locale", "single", "ranged"),
    [
        ("kn-IN", "500 ರೂಪಾಯಿ", "500 ರಿಂದ 1000 ರೂಪಾಯಿ"),
        ("te-IN", "500 రూపాయలు", "500 నుండి 1000 రూపాయలు"),
        ("ml-IN", "500 രൂപ", "500 മുതൽ 1000 രൂപ"),
    ],
)
def test_rupee_and_range_words(locale: str, single: str, ranged: str) -> None:
    assert normalize_for_tts("₹500", locale) == single
    assert normalize_for_tts("Rs. 500 - 1000", locale) == ranged


def test_amount_followed_by_new_rupee_word_is_not_spelled_out() -> None:
    assert normalize_for_tts("₹12500", "kn-IN") == "12500 ರೂಪಾಯಿ"


@pytest.mark.parametrize(
    ("text", "pref", "expected"),
    [
        ("WhatsApp ತೆರೆಯಿರಿ", "kn", "kn"),
        ("WhatsApp తెరవండి", "te", "te"),
        ("WhatsApp തുറക്കൂ", "ml", "ml"),
        ("WhatsApp തുറക്കൂ", "en", "ml"),
        ("ಸರಿ", "hi", "kn"),
        ("open settings", "kn", "en"),
        ("வணக்கம்", "ml", "ta"),
        ("ठीक है", "te-IN", "hi"),
    ],
)
def test_reconcile_detects_new_scripts(text: str, pref: str, expected: str) -> None:
    assert reconcile_tts_language(text, pref) == expected


def test_tone_rules_cover_new_languages() -> None:
    assert tone_for("ಇದು ಮೋಸ. OTP ಹೇಳಬೇಡಿ") == "[serious, firm but kind]"
    assert tone_for("ఇది మోసం") == "[serious, firm but kind]"
    assert tone_for("ഇത് തട്ടിപ്പ് ആണ്") == "[serious, firm but kind]"
    assert tone_for("ക്ഷമിക്കണം") == "[softly, apologetic]"
    assert tone_for("శభాష్!") == "[warmly, happy]"
    assert tone_for("ಮುಂದಿನ ಬಟನ್ ಒತ್ತಿ") == DEFAULT_TONE


@pytest.mark.parametrize("lang", NEW)
def test_sarvam_speaker_and_model_maps_cover_new_locales(lang: str) -> None:
    settings = _settings()
    locale = locale_for(lang)
    model, models, speakers = _sarvam_voice(settings, "daughter")
    assert model == settings.sarvam_tts_model
    assert speakers[locale] == "ishita_enhi_companion"
    assert not models[locale]  # blank: the V4 Flash model for every language
    son_model, _, son_speakers = _sarvam_voice(settings, "son")
    assert son_model == "bulbul:v4-flash"
    assert son_speakers[locale] == "manan_hi_conversational"
    assert _eleven_voices(settings, "daughter")[locale]
    assert _eleven_voices(settings, "son")[locale] == settings.elevenlabs_voice_son


def test_new_locale_speakers_are_settings_driven() -> None:
    settings = _settings().model_copy(
        update={"sarvam_tts_speaker_te": "anushka", "sarvam_tts_model_te": "bulbul:v2"}
    )
    _, models, speakers = _sarvam_voice(settings, "daughter")
    assert speakers["te-IN"] == "anushka"
    assert models["te-IN"] == "bulbul:v2"


@pytest.mark.parametrize("lang", NEW)
def test_startup_lines_are_native_for_new_languages(lang: str) -> None:
    assert lang in _STARTUP_LANGUAGES
    lines = startup_lines(lang)
    assert len(lines) == len(_ACKS[lang]) + 1 + len(_CELEBRATION[lang])
    assert all(_in_script(line, lang) for line in lines)
    assert _in_script(ack_text(lang), lang)
