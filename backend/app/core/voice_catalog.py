"""Sarvam Bulbul V4 voices: the one place that names Saarthi's TTS model, languages and voices.

Saarthi has two voice profiles, chosen by the elder on the phone ("daughter" / "son"):

- Ishita (female): `ishita_enhi_companion`
- Manan (male):   `manan_hi_conversational`

Both are V4 persona IDs (`<name>_<language>_<style>`) from Sarvam's official V4 catalog
(docs.sarvam.ai, text-to-speech/voices). V3 bare names such as `ishita` / `manan` are not
valid on bulbul:v4-flash.

The catalog has Manan only in Hindi and Ishita only in Hindi / English / Hindi-English, and no
Tamil, Telugu, Kannada or Malayalam persona for either. Sarvam documents that any V4 persona
speaks Malayalam (the language code selects the language). For Tamil, Telugu and Kannada the
same personas are used with the target language code: eval/voice_lab/probe_v4.py checked all 12
language x voice combinations live on 2026-12-12 (HTTP 200, and Sarvam STT read every clip
back word for word). Accent quality was not judged by ear.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

SARVAM_TTS_MODEL = "bulbul:v4-flash"

# Saarthi language code -> Sarvam target_language_code.
LANGUAGES: dict[str, str] = {
    "en": "en-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "te": "te-IN",
    "ml": "ml-IN",
    "kn": "kn-IN",
}


@dataclass(frozen=True)
class VoiceProfile:
    label: str
    gender: Literal["female", "male"]
    app_voice: Literal["daughter", "son"]  # the value the phone sends
    speaker: str  # Bulbul V4 persona ID, used for every language


ISHITA = VoiceProfile(
    label="Ishita", gender="female", app_voice="daughter", speaker="ishita_enhi_companion"
)
MANAN = VoiceProfile(
    label="Manan", gender="male", app_voice="son", speaker="manan_hi_conversational"
)

VOICE_PROFILES: dict[str, VoiceProfile] = {"ishita": ISHITA, "manan": MANAN}
