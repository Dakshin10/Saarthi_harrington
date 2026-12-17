"""Bulbul V4 Flash persona probe: can Manan and Ishita speak all six Saarthi languages?

Sarvam's V4 catalog has Manan only in Hindi and Ishita only in Hindi/English, so this checks
each persona with every language code. Round trip per case: REST TTS (WAV, 24 kHz) -> WAV on
disk -> Sarvam STT -> character similarity with the input text. Similarity is a rough
intelligibility check, not a pronunciation verdict: listen to the WAVs before shipping.

Usage (from repo root):
    backend/.venv/Scripts/python eval/voice_lab/probe_v4.py
Outputs: eval/voice_lab/out/v4/*.wav and eval/voice_lab/out/v4/probe_v4.json. Keys never printed.
"""
from __future__ import annotations

import base64
import difflib
import json
import os
import sys
import time
import unicodedata
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "out" / "v4"
SARVAM = "https://api.sarvam.ai"
MODEL = "bulbul:v4-flash"
STT_MODEL = "saaras:v4"
RATE = 24_000

SAMPLES = {
    "en-IN": "Hello! I'm Saarthi. Tap the green button at the bottom to call your son.",
    "ta-IN": "வணக்கம்! நான் சாரதி. உங்கள் மகனை அழைக்க கீழே உள்ள பச்சை பட்டனை அழுத்துங்கள்.",
    "hi-IN": "नमस्ते! मैं सारथी हूँ। अपने बेटे को कॉल करने के लिए नीचे हरा बटन दबाइए।",
    "te-IN": "నమస్కారం! నేను సారథి. మీ అబ్బాయికి కాల్ చేయడానికి కింద ఉన్న ఆకుపచ్చ బటన్ నొక్కండి.",
    "ml-IN": "നമസ്കാരം! ഞാൻ സാരഥി. മകനെ വിളിക്കാൻ താഴെയുള്ള പച്ച ബട്ടൺ അമർത്തൂ.",
    "kn-IN": "ನಮಸ್ಕಾರ! ನಾನು ಸಾರಥಿ. ನಿಮ್ಮ ಮಗನಿಗೆ ಕರೆ ಮಾಡಲು ಕೆಳಗಿನ ಹಸಿರು ಬಟನ್ ಒತ್ತಿ.",
}

# Personas from the official V4 catalog (docs.sarvam.ai .../text-to-speech/voices).
MANAN = "manan_hi_conversational"
ISHITA = ["ishita_enhi_companion", "ishita_hi_social", "ishita_en_social"]
# Native V4 personas, for comparison only (different identities).
NATIVE = {
    "ta-IN": "vijay_ta_narration",
    "te-IN": "kavitha_te_conversation",
    "kn-IN": "chaitra_kn_conversation",
}


def load_key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "")
    for env_file in (ROOT / "backend" / ".env", ROOT / ".env"):
        if key or not env_file.is_file():
            continue
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "SARVAM_API_KEY" and value.strip():
                key = value.strip().strip('"')
    if not key:
        sys.exit("missing SARVAM_API_KEY")
    return key


def tts(c: httpx.Client, key: str, text: str, lang: str, speaker: str) -> tuple[int, bytes | str]:
    body = {
        "text": text,
        "target_language_code": lang,
        "model": MODEL,
        "speaker": speaker,
        "speech_sample_rate": RATE,
        "output_audio_codec": "wav",
        "pace": 1.0,
    }
    r = c.post(f"{SARVAM}/text-to-speech", headers={"api-subscription-key": key}, json=body)
    if r.status_code != 200:
        return r.status_code, r.text[:300]
    audios = r.json().get("audios") or []
    if not audios:
        return 200, "empty audios"
    return 200, base64.b64decode(audios[0])


def stt(c: httpx.Client, key: str, wav: bytes, lang: str) -> str:
    r = c.post(
        f"{SARVAM}/speech-to-text",
        headers={"api-subscription-key": key},
        data={"model": STT_MODEL, "language_code": lang, "mode": "transcribe"},
        files={"file": ("a.wav", wav, "audio/wav")},
    )
    if r.status_code != 200:
        return f"<stt {r.status_code}>"
    return str(r.json().get("transcript") or "")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    return "".join(ch for ch in s if ch.isalnum() or unicodedata.category(ch).startswith("M"))


def similarity(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio(), 2)


def cases() -> list[tuple[str, str, str]]:
    out = []
    for lang in SAMPLES:
        out.append(("manan", lang, MANAN))
        for persona in ISHITA:
            out.append(("ishita", lang, persona))
        if lang in NATIVE:
            out.append(("native", lang, NATIVE[lang]))
    return out


def main() -> None:
    key = load_key()
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    with httpx.Client(timeout=40.0) as c:
        for profile, lang, speaker in cases():
            started = time.perf_counter()
            status, audio = tts(c, key, SAMPLES[lang], lang, speaker)
            ms = round((time.perf_counter() - started) * 1000)
            row = {"profile": profile, "lang": lang, "speaker": speaker, "status": status, "ms": ms}
            if isinstance(audio, bytes):
                path = OUT / f"{lang}_{speaker}.wav"
                path.write_bytes(audio)
                heard = stt(c, key, audio, lang)
                score = similarity(SAMPLES[lang], heard)
                row.update(bytes=len(audio), heard=heard, similarity=score)
            else:
                row["error"] = audio
            results.append(row)
            print(json.dumps({k: v for k, v in row.items() if k != "heard"}, ensure_ascii=False))
    (OUT / "probe_v4.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")


if __name__ == "__main__":
    main()
