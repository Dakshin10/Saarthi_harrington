"""Bulbul V4 voice catalog: Ishita and Manan speak all six languages on bulbul:v4-flash."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.voice_catalog import ISHITA, LANGUAGES, MANAN, SARVAM_TTS_MODEL, VOICE_PROFILES
from app.integrations.voice.providers import SarvamTts
from app.integrations.voice.service import _sarvam_voice

# Verified against Sarvam's V4 catalog and live-probed by eval/voice_lab/probe_v4.py.
VERIFIED = {"ishita": "ishita_enhi_companion", "manan": "manan_hi_conversational"}


def _settings() -> Settings:
    return Settings(database_url="sqlite+aiosqlite://", jwt_secret="x")  # type: ignore[call-arg]


def test_model_is_v4_flash() -> None:
    assert SARVAM_TTS_MODEL == "bulbul:v4-flash"


def test_six_languages_map_to_sarvam_codes() -> None:
    assert LANGUAGES == {
        "en": "en-IN", "ta": "ta-IN", "hi": "hi-IN", "te": "te-IN", "ml": "ml-IN", "kn": "kn-IN"
    }


def test_profiles_use_verified_v4_persona_ids() -> None:
    assert {k: p.speaker for k, p in VOICE_PROFILES.items()} == VERIFIED
    assert (ISHITA.gender, ISHITA.app_voice) == ("female", "daughter")
    assert (MANAN.gender, MANAN.app_voice) == ("male", "son")
    for profile in VOICE_PROFILES.values():
        name, _lang, _style = profile.speaker.split("_", 2)  # <name>_<language>_<style>
        assert name == profile.label.lower()


@pytest.mark.parametrize("locale", sorted(LANGUAGES.values()))
@pytest.mark.parametrize(
    ("voice", "speaker"), [("daughter", ISHITA.speaker), ("son", MANAN.speaker)]
)
def test_every_language_and_voice_resolves_to_v4(locale: str, voice: str, speaker: str) -> None:
    model, models, speakers = _sarvam_voice(_settings(), voice)  # type: ignore[arg-type]
    tts = SarvamTts(
        None,  # type: ignore[arg-type]
        api_key="k",
        model=model,
        models=models,
        speakers=speakers,
        base_url="https://api.sarvam.ai",
    )
    assert tts.settings_tag(locale, 1.0) == f"bulbul:v4-flash|{speaker}|1.0"
