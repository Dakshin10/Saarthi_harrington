"""Warm AI-transparent persona and non-phone/health warm decline helpers."""
from __future__ import annotations

import re
from typing import Any

from app.agent.intent_fidelity import resolve_literal_package
from app.agent.schemas import AskDirective, SpeakDirective

_IDENTITY_RE = re.compile(
    r"(?:"
    r"are\s+you\s+(?:a\s+)?(?:real\s+)?(?:person|human|doctor|robot|bot|ai)"
    r"|who\s+are\s+you"
    r"|நீங்கள்\s+யார்"
    r"|நீ\s+மனிதனா"
    r"|आप\s+कौन\s+हैं"
    r"|क्या\s+आप\s+(?:इंसान|डॉक्टर)"
    r"|ನೀವು\s+ಯಾರು|ತಾವು\s+ಯಾರು"
    r"|మీరు\s+ఎవరు|నువ్వు\s+ఎవరు"
    r"|നിങ്ങൾ\s+ആര്|നീ\s+ആര്"
    r")",
    re.I,
)

_PHONE_TASK_ALLOW_RE = re.compile(
    r"\b(?:alarm|timer|clock|dialer|call|phone\s+app|set\s+reminder|open\s+[a-z]+)\b"
    r"|அலாரம்|கால்|திற"
    r"|अलार्म|कॉल|खोलें"
    r"|ಅಲಾರಂ|ಕಾಲ್|ತೆರೆಯಿರಿ"
    r"|అలారం|కాల్|తెరవండి"
    r"|അലാറം|കോൾ|തുറക്കൂ",
    re.I,
)

_HEALTH_MEDICAL_RE = re.compile(
    r"(?:"
    r"\b(?:medicine|medicines|tablet|tablets|pill|pills|dosage|dose|paracetamol|dolo"
    r"|ibuprofen|antibiotic|fever|headache|chest\s+pain|stomach\s+pain|blood\s+pressure"
    r"|diabetes|insulin|symptom|symptoms|prescription|diagnosed|take\s+this\s+drug)\b"
    r"|மாத்திரை|மருந்து|காய்ச்சல்|தலைவலி|நெஞ்சு\s*வலி|சர்க்கரை\s*நோய்"
    r"|दवा|दवाई|गोली|बुखार|सिरदर्द|सीने\s*में\s*दर्द|शुगर|ब्लड\s*प्रेशर"
    r"|ಮಾತ್ರೆ|ಔಷಧ|ಜ್ವರ|ತಲೆನೋವು|ಎದೆ\s*ನೋವು|ಸಕ್ಕರೆ\s*ಕಾಯಿಲೆ"
    # "మాత్రలు", not "మాత్ర": "మాత్రమే" (only) starts with the same letters.
    r"|మాత్రలు|మందులు|జ్వరం|తలనొప్పి|ఛాతీ\s*నొప్పి|షుగర్"
    # "പനി" (fever) also ends "കമ്പനി" (company), so it must start a word.
    r"|ഗുളിക|മരുന്ന്|(?<![\u0D00-\u0D7F])പനി|തലവേദന|നെഞ്ചു\s*വേദന|പ്രമേഹം"
    r")",
    re.I,
)


def _health_refusal_chips(language: str) -> list[str]:
    lang = (language or "en").lower()
    if lang in ("ta", "ta_mixed"):
        return ["Clock-la alarm veikka", "Doctor alladhu family-ku call"]
    if lang == "hi":
        return ["Clock में अलार्म लगाएँ", "डॉक्टर या परिवार को कॉल करें"]
    if lang == "kn":
        return ["Clock ನಲ್ಲಿ ಅಲಾರಂ ಇಡಿ", "ಡಾಕ್ಟರ್ ಅಥವಾ ಕುಟುಂಬಕ್ಕೆ ಕರೆ ಮಾಡಿ"]
    if lang == "te":
        return ["Clock లో అలారం పెట్టండి", "డాక్టర్ లేదా కుటుంబానికి కాల్ చేయండి"]
    if lang == "ml":
        return ["Clock-ൽ അലാറം വെക്കൂ", "ഡോക്ടറെയോ കുടുംബത്തെയോ വിളിക്കൂ"]
    return ["Set medicine alarm in Clock", "Call a family member"]


# Kannada / Telugu / Malayalam copy: (speech_text, caption_text). NEEDS NATIVE REVIEW.
_HEALTH_REFUSAL_COPY: dict[str, tuple[str, str]] = {
    "kn": (
        "ನಾನು ಸಾರಥಿ AI, ಡಾಕ್ಟರ್ ಅಲ್ಲ. ಔಷಧದ ಬಗ್ಗೆ ಡಾಕ್ಟರ್ ಅಥವಾ ಕುಟುಂಬದವರನ್ನು ಕೇಳಿ.",
        "ನಾನು ಸಾರಥಿ AI, ಡಾಕ್ಟರ್ ಅಲ್ಲ. ಔಷಧದ ಸಲಹೆಗೆ ದಯವಿಟ್ಟು ಡಾಕ್ಟರ್ ಅಥವಾ ಕುಟುಂಬದವರೊಂದಿಗೆ "
        "ಮಾತನಾಡಿ. ಫೋನಿನಲ್ಲಿ ಅಲಾರಂ ಇಡುವುದು ಅಥವಾ ಕರೆ ಮಾಡುವುದನ್ನು ನಾನು ಕಲಿಸಬಲ್ಲೆ.",
    ),
    "te": (
        "నేను సారథి AI ని, డాక్టర్ ని కాదు. మందుల గురించి డాక్టర్ లేదా కుటుంబాన్ని అడగండి.",
        "నేను సారథి AI ని, డాక్టర్ ని కాదు. మందుల సలహా కోసం దయచేసి డాక్టర్ లేదా కుటుంబంతో "
        "మాట్లాడండి. ఫోన్ లో అలారం పెట్టడం లేదా కాల్ చేయడం నేను నేర్పించగలను.",
    ),
    "ml": (
        "ഞാൻ സാരഥി AI ആണ്, ഡോക്ടർ അല്ല. മരുന്നിനെക്കുറിച്ച് ഡോക്ടറോടോ കുടുംബത്തോടോ ചോദിക്കൂ.",
        "ഞാൻ സാരഥി AI ആണ്, ഡോക്ടർ അല്ല. മരുന്നിന്റെ ഉപദേശത്തിന് ദയവായി ഡോക്ടറോടോ "
        "കുടുംബത്തോടോ സംസാരിക്കൂ. ഫോണിൽ അലാറം വെക്കാനോ വിളിക്കാനോ ഞാൻ പഠിപ്പിക്കാം.",
    ),
}

_IDENTITY_COPY: dict[str, tuple[str, str]] = {
    "kn": (
        "ನಮಸ್ಕಾರ! ನಾನು ಸಾರಥಿ AI, ನಿಮ್ಮ ಫೋನ್ ಮಾರ್ಗದರ್ಶಿ. ಹೇಳಿ, ಏನು ಸಹಾಯ ಮಾಡಲಿ?",
        "ನಮಸ್ಕಾರ! ನಾನು ಸಾರಥಿ AI (ಮನುಷ್ಯ ಅಥವಾ ಡಾಕ್ಟರ್ ಅಲ್ಲ). "
        "ಫೋನಿನಲ್ಲಿ ಏನು ಮಾಡಬೇಕು ಹೇಳಿ, ಪ್ರತಿ ಹೆಜ್ಜೆ ತೋರಿಸುತ್ತೇನೆ.",
    ),
    "te": (
        "నమస్కారం! నేను సారథి AI ని, మీ ఫోన్ గైడ్ ని. చెప్పండి, ఏం సహాయం చేయాలి?",
        "నమస్కారం! నేను సారథి AI ని (మనిషిని లేదా డాక్టర్ ని కాదు). "
        "ఫోన్ లో ఏం చేయాలో చెప్పండి, ప్రతి అడుగు చూపిస్తాను.",
    ),
    "ml": (
        "നമസ്കാരം! ഞാൻ സാരഥി AI ആണ്, നിങ്ങളുടെ ഫോൺ ഗൈഡ്. പറയൂ, എന്ത് സഹായം വേണം?",
        "നമസ്കാരം! ഞാൻ സാരഥി AI ആണ് (മനുഷ്യനോ ഡോക്ടറോ അല്ല). "
        "ഫോണിൽ എന്ത് ചെയ്യണമെന്ന് പറയൂ, ഓരോ ഘട്ടവും കാണിച്ചുതരാം.",
    ),
}

_OUT_OF_SCOPE_COPY: dict[str, tuple[str, str]] = {
    "kn": (
        "ನಾನು ಸಾರಥಿ AI. ನಾನು ಫೋನ್ ಬಳಸುವುದನ್ನು ಮಾತ್ರ ಕಲಿಸುತ್ತೇನೆ.",
        "ನಾನು ಸಾರಥಿ AI, ಫೋನಿನ ಆಪ್ ಮತ್ತು ಸೆಟ್ಟಿಂಗ್ಸ್ ಮಾತ್ರ ಕಲಿಸುತ್ತೇನೆ. "
        "ಬೇರೆ ಪ್ರಶ್ನೆಗಳಿಗೆ ದಯವಿಟ್ಟು ಕುಟುಂಬದವರನ್ನು ಕೇಳಿ.",
    ),
    "te": (
        "నేను సారథి AI ని. ఫోన్ వాడటం మాత్రమే నేర్పిస్తాను.",
        "నేను సారథి AI ని, ఫోన్ యాప్స్ మరియు సెట్టింగ్స్ మాత్రమే నేర్పిస్తాను. "
        "ఇతర ప్రశ్నలకు దయచేసి కుటుంబ సభ్యులను అడగండి.",
    ),
    "ml": (
        "ഞാൻ സാരഥി AI ആണ്. ഫോൺ ഉപയോഗിക്കാൻ മാത്രമേ ഞാൻ പഠിപ്പിക്കൂ.",
        "ഞാൻ സാരഥി AI ആണ്, ഫോണിലെ ആപ്പുകളും സെറ്റിംഗ്സും മാത്രം പഠിപ്പിക്കുന്നു. "
        "മറ്റ് ചോദ്യങ്ങൾക്ക് ദയവായി കുടുംബാംഗങ്ങളോട് ചോദിക്കൂ.",
    ),
}


def build_health_refusal_directive(language: str = "en") -> dict[str, Any]:
    """Decline medical Q&A warmly, refer to doctor/family, and offer safe phone teaching."""
    lang = (language or "en").lower()
    chips = _health_refusal_chips(lang)
    if lang in ("ta", "ta_mixed"):
        return AskDirective(
            speech_text="Naan AI phone guide, maruthuvar illai. Doctor alladhu family-a kelunga.",
            caption_text=(
                "I am Saarthi AI, not a doctor. Please ask your doctor or family about "
                "medicines. I can teach you to set a medicine alarm or call them."
            ),
            chips=chips,
        ).model_dump()
    if lang == "hi":
        return AskDirective(
            speech_text="मैं सारथी AI हूँ, डॉक्टर नहीं। दवा के लिए डॉक्टर या परिवार से पूछें।",
            caption_text=(
                "मैं सारथी AI हूँ, डॉक्टर नहीं। दवा की सलाह के लिए कृपया डॉक्टर या परिवार से बात करें। "
                "मैं आपको फ़ोन पर अलार्म लगाना या कॉल करना सिखा सकता हूँ।"
            ),
            chips=chips,
        ).model_dump()
    if lang in _HEALTH_REFUSAL_COPY:
        speech, caption = _HEALTH_REFUSAL_COPY[lang]
        return AskDirective(speech_text=speech, caption_text=caption, chips=chips).model_dump()
    return AskDirective(
        speech_text="I am an AI phone guide, not a doctor. Ask your doctor or family.",
        caption_text=(
            "I am Saarthi AI, not a doctor or pharmacist, so I cannot give medical advice. "
            "Please ask your doctor or family — and I can teach you how to set an alarm "
            "or call them."
        ),
        chips=chips,
    ).model_dump()


def build_identity_directive(language: str = "en") -> dict[str, Any]:
    """Identify transparently as Saarthi AI phone teacher."""
    lang = (language or "en").lower()
    if lang in ("ta", "ta_mixed"):
        return SpeakDirective(
            speech_text="Naan Saarthi AI, ungal phone guide. Enna app-la udhavi venum?",
            caption_text=(
                "Vanakkam! I am Saarthi AI, an automated phone guide — not a human or doctor. "
                "Tell me what you want to do on your phone, and I will show each tap."
            ),
        ).model_dump()
    if lang == "hi":
        return SpeakDirective(
            speech_text="नमस्ते! मैं सारथी AI हूँ, आपका फ़ोन गाइड। बताइए क्या मदद करूँ?",
            caption_text=(
                "नमस्ते! मैं सारथी AI हूँ (इंसान या डॉक्टर नहीं)। "
                "बताइए फ़ोन में क्या करना है, मैं हर कदम दिखाऊँगा।"
            ),
        ).model_dump()
    if lang in _IDENTITY_COPY:
        speech, caption = _IDENTITY_COPY[lang]
        return SpeakDirective(speech_text=speech, caption_text=caption).model_dump()
    return SpeakDirective(
        speech_text="Hi! I am Saarthi AI, your phone teacher. Ask me any phone task.",
        caption_text=(
            "Hi! I am Saarthi AI, an automated phone teacher (not a human or doctor). "
            "Tell me what you want to do on your phone, and I will highlight where to tap."
        ),
    ).model_dump()


def build_out_of_scope_directive(transcript: str, language: str = "en") -> dict[str, Any]:
    """Redirect general non-phone Q&A warmly while keeping AI identity transparent."""
    if _HEALTH_MEDICAL_RE.search(transcript or ""):
        return build_health_refusal_directive(language)
    lang = (language or "en").lower()
    if lang in ("ta", "ta_mixed"):
        return SpeakDirective(
            speech_text="Naan AI phone guide. Phone apps matrum settings pathi mattum solluven.",
            caption_text=(
                "I am Saarthi AI — I only teach how to use your phone step by step. "
                "For other topics, please ask a trusted family member."
            ),
        ).model_dump()
    if lang == "hi":
        return SpeakDirective(
            speech_text="मैं सारथी AI हूँ। मैं केवल फ़ोन चलाना सिखाता हूँ।",
            caption_text=(
                "मैं सारथी AI हूँ और सिर्फ़ फ़ोन के ऐप व सेटिंग्स सिखाता हूँ। "
                "अन्य सवालों के लिए कृपया परिवार के किसी सदस्य से पूछें।"
            ),
        ).model_dump()
    if lang in _OUT_OF_SCOPE_COPY:
        speech, caption = _OUT_OF_SCOPE_COPY[lang]
        return SpeakDirective(speech_text=speech, caption_text=caption).model_dump()
    return SpeakDirective(
        speech_text="I am Saarthi AI, a phone teacher. Ask me about any phone app.",
        caption_text=(
            "I am Saarthi AI, a phone-teaching guide rather than a general assistant. "
            "Ask a family member about outside topics, or ask me how to use any app."
        ),
    ).model_dump()


def build_non_phone_response(
    transcript: str, *, language: str = "en"
) -> tuple[str, dict[str, Any]] | None:
    """Handle explicit identity and non-phone medical queries before task routing."""
    cleaned = (transcript or "").strip()
    if not cleaned:
        return None
    if _IDENTITY_RE.search(cleaned):
        return ("chitchat", build_identity_directive(language))

    # Do not block genuine phone tasks like "Set medicine alarm in Clock".
    if _HEALTH_MEDICAL_RE.search(cleaned):
        if _PHONE_TASK_ALLOW_RE.search(cleaned) or resolve_literal_package(cleaned) is not None:
            return None
        return ("out_of_scope", build_health_refusal_directive(language))
    return None
