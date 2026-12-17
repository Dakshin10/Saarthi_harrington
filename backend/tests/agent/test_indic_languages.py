"""Kannada, Telugu and Malayalam in the agent: script detection, copy, prompts and schemas."""

from __future__ import annotations

import re

import pytest

from app.agent.nodes.grounded_plan import (
    build_grounded_confirm_chips,
    build_grounded_confirm_speech,
)
from app.agent.nodes.intent import _secret_code_warning
from app.agent.nodes.live_agent import (
    _localized_hold_msg,
    _localized_medium_cue,
    _localized_scroll_msg,
)
from app.agent.nodes.plan import _natural_confirm_text
from app.agent.nodes.recover import _localized_recovery_copy
from app.agent.normalizer import RuleBasedTranscriptNormalizer
from app.agent.prompts.messages import MESSAGE_CATALOGUE, get_message
from app.agent.prompts.persona import (
    build_health_refusal_directive,
    build_identity_directive,
    build_non_phone_response,
    build_out_of_scope_directive,
)
from app.agent.prompts.scam_guard import _scam_warning_copy, classify_scam_text
from app.agent.prompts.teaching import synthesize_why_text
from app.agent.schemas import Preferences
from app.agent.spoken_language import (
    language_label,
    prefs_for_turn,
    spoken_script_language,
)
from app.api.v1.sessions import _locale_to_language, caption_script_for

NEW = ("kn", "te", "ml")
_BLOCKS = {"kn": (0x0C80, 0x0CFF), "te": (0x0C00, 0x0C7F), "ml": (0x0D00, 0x0D7F)}
_SCRIPT = {"kn": "kannada", "te": "telugu", "ml": "malayalam"}
_SAMPLE = {"kn": "ವಾಟ್ಸಾಪ್ ತೆರೆಯಿರಿ", "te": "వాట్సాప్ తెరవండి", "ml": "വാട്സാപ്പ് തുറക്കൂ"}


def _native(text: str, lang: str) -> bool:
    lo, hi = _BLOCKS[lang]
    return any(lo <= ord(ch) <= hi for ch in text)


# ---- script detection ---------------------------------------------------------------------


@pytest.mark.parametrize("lang", NEW)
def test_script_decides_new_language(lang: str) -> None:
    assert spoken_script_language(_SAMPLE[lang]) == lang
    assert spoken_script_language(f"WhatsApp {_SAMPLE[lang]}") == lang


def test_scripts_never_mix() -> None:
    assert spoken_script_language(_SAMPLE["kn"] + " " + _SAMPLE["te"]) is None
    assert spoken_script_language(_SAMPLE["ml"] + " मदद") is None
    assert spoken_script_language("WhatsApp ಕ") is None  # one stray letter


@pytest.mark.parametrize("lang", NEW)
def test_turn_prefs_switch_to_spoken_new_language(lang: str) -> None:
    saved = Preferences(language="en", caption_script="english")
    turn = prefs_for_turn(saved, _SAMPLE[lang])
    assert (turn.language, turn.caption_script) == (lang, _SCRIPT[lang])
    assert saved.language == "en"


@pytest.mark.parametrize("lang", NEW)
def test_preferences_accept_new_language_and_script(lang: str) -> None:
    prefs = Preferences(language=lang, caption_script=_SCRIPT[lang])  # type: ignore[arg-type]
    assert prefs.language == lang


# ---- LLM prompt labels ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "name"), [("kn", "Kannada"), ("te", "Telugu"), ("ml", "Malayalam"), ("hi", "Hindi")]
)
def test_language_label_names_language_and_script(code: str, name: str) -> None:
    label = language_label(code)
    assert label.startswith(code) and name in label and "script" in label


def test_language_label_passes_unknown_codes_through() -> None:
    assert language_label(None) == "en (English)"
    assert language_label("fr") == "fr"


# ---- fixed copy -------------------------------------------------------------------------------


def test_message_catalogue_has_native_new_languages() -> None:
    for key, entry in MESSAGE_CATALOGUE.items():
        for lang in NEW:
            assert _native(entry[lang]["speech"], lang), (key, lang)
            assert _native(entry[lang]["caption"], lang), (key, lang)
            assert get_message(key, lang) == entry[lang]


@pytest.mark.parametrize("lang", NEW)
def test_persona_directives_are_native(lang: str) -> None:
    for build in (build_health_refusal_directive, build_identity_directive):
        directive = build(lang)
        assert _native(directive["speech_text"], lang)
        assert _native(directive["caption_text"], lang)
    assert _native(build_out_of_scope_directive("what is the capital", lang)["speech_text"], lang)
    chips = build_health_refusal_directive(lang)["chips"]
    assert all(_native(c, lang) for c in chips)


@pytest.mark.parametrize(
    ("text", "lang", "kind"),
    [
        ("ನೀವು ಯಾರು", "kn", "chitchat"),
        ("మీరు ఎవరు", "te", "chitchat"),
        ("നിങ്ങൾ ആര്", "ml", "chitchat"),
        ("ನನಗೆ ಜ್ವರ ಇದೆ", "kn", "out_of_scope"),
        ("నాకు తలనొప్పి ఉంది", "te", "out_of_scope"),
        ("എനിക്ക് പനി ഉണ്ട്", "ml", "out_of_scope"),
    ],
)
def test_identity_and_health_are_recognised_in_new_scripts(
    text: str, lang: str, kind: str
) -> None:
    result = build_non_phone_response(text, language=lang)
    assert result is not None and result[0] == kind


@pytest.mark.parametrize("text", ["ఇది మాత్రమే చూపించు", "ഞാൻ കമ്പനിയിൽ ആണ്"])
def test_common_words_are_not_mistaken_for_health(text: str) -> None:
    assert build_non_phone_response(text, language="en") is None


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("ನಿಮ್ಮ ಕೆವೈಸಿ ಬ್ಲಾಕ್ ಆಗಿದೆ", "fake_kyc"),
        ("మీ ఓటీపీ చెప్పండి", "apk_or_otp"),
        ("ഡിജിറ്റൽ അറസ്റ്റ് ചെയ്യും", "digital_arrest"),
        ("ಲಾಟರಿ ಗೆದ್ದಿದ್ದೀರಿ, ಶುಲ್ಕ ಕಟ್ಟಿ", "lottery_prize"),
    ],
)
def test_scam_rules_cover_new_scripts(text: str, category: str) -> None:
    verdict = classify_scam_text(text)
    assert (verdict.level, verdict.category) == ("high", category)


@pytest.mark.parametrize("lang", NEW)
def test_node_copy_is_native(lang: str) -> None:
    speech, caption = _scam_warning_copy(lang, "fake_kyc")
    assert _native(speech, lang) and _native(caption, lang)
    assert _native(_secret_code_warning(lang)[0], lang)
    assert all(_native(c, lang) for c in build_grounded_confirm_chips(lang))
    assert _native(build_grounded_confirm_speech("open WhatsApp", 4, lang)[0], lang)
    assert _native(_localized_medium_cue(lang), lang)
    assert all(_native(t, lang) for t in _localized_scroll_msg(lang))
    assert all(_native(t, lang) for t in _localized_hold_msg(lang))
    assert _native(_natural_confirm_text(lang, "make text bigger", "Settings", 3), lang)
    assert _native(synthesize_why_text(action="scroll_down", language=lang), lang)
    assert _native(synthesize_why_text(target_label="Settings", language=lang), lang)
    generic = synthesize_why_text(target_label="Wallpaper", language=lang)
    assert "'Wallpaper'" in generic and _native(generic, lang)


@pytest.mark.parametrize("lang", NEW)
@pytest.mark.parametrize(
    "kind",
    [
        "too_many_directives",
        "repeated_failures",
        "left_app",
        "unexpected_dialog",
        "pip_window",
        "notification_shade",
        "permission_dialog",
        "wrong_subscreen",
        "menu_closed",
        "something_else",
    ],
)
def test_recovery_copy_is_native_with_filled_placeholders(lang: str, kind: str) -> None:
    speech, caption = _localized_recovery_copy(lang, kind, "Allow")
    assert _native(speech, lang)
    assert not re.search(r"\{\w+\}", speech + caption)


@pytest.mark.parametrize("lang", NEW)
def test_normalizer_writes_native_script(lang: str) -> None:
    native = RuleBasedTranscriptNormalizer().normalize("turn on alarm", lang).native_script
    assert _native(native, lang)


def test_nav_descriptions_take_romanized_lists_for_new_languages() -> None:
    from app.agent.schemas import NavDescriptions

    d = NavDescriptions(kn_roman=["tegeyiri"], te_roman=["teravandi"], ml_roman=["thurakku"])
    assert (d.kn_roman, d.te_roman, d.ml_roman) == (["tegeyiri"], ["teravandi"], ["thurakku"])


# ---- session language mapping ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("locale", "lang"),
    [("kn-IN", "kn"), ("te_IN", "te"), ("ml", "ml"), ("ta-IN", "ta"), ("hi", "hi"), ("fr", None)],
)
def test_ui_locale_maps_to_language(locale: str, lang: str | None) -> None:
    assert _locale_to_language(locale) == lang


@pytest.mark.parametrize("lang", NEW)
def test_caption_script_for_new_languages(lang: str) -> None:
    assert caption_script_for(lang) == _SCRIPT[lang]
