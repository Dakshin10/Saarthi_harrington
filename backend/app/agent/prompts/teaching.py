"""Zero-LLM 'why this step' teaching helpers and completion encouragement (T1 / T4)."""
from __future__ import annotations

import re

# (keywords, {language: reason}). Every entry carries en, ta, hi, kn, te, ml.
_CONTROL_REASONS: tuple[tuple[tuple[str, ...], dict[str, str]], ...] = (
    (
        ("more options", "three dots", "overflow", "menu"),
        {
            "en": "This opens hidden menu options.",
            "ta": "இது கூடுதல் விருப்பங்கள் உள்ள மெனுவைத் திறக்கும்.",
            "hi": "यह अतिरिक्त विकल्पों वाला मेनू खोलता है।",
            "kn": "ಇದು ಹೆಚ್ಚುವರಿ ಆಯ್ಕೆಗಳಿರುವ ಮೆನುವನ್ನು ತೆರೆಯುತ್ತದೆ.",
            "te": "ఇది అదనపు ఎంపికలు ఉన్న మెనూను తెరుస్తుంది.",
            "ml": "ഇത് കൂടുതൽ ഓപ്ഷനുകളുള്ള മെനു തുറക്കും.",
        },
    ),
    (
        ("settings", "preferences", "gear"),
        {
            "en": "This opens settings to change options.",
            "ta": "இது விருப்பங்களை மாற்ற அமைப்புகளைத் திறக்கும்.",
            "hi": "यह बदलाव करने के लिए सेटिंग्स खोलता है।",
            "kn": "ಆಯ್ಕೆಗಳನ್ನು ಬದಲಾಯಿಸಲು ಇದು ಸೆಟ್ಟಿಂಗ್ಸ್ ತೆರೆಯುತ್ತದೆ.",
            "te": "మార్పులు చేయడానికి ఇది సెట్టింగ్స్ తెరుస్తుంది.",
            "ml": "മാറ്റങ്ങൾ വരുത്താൻ ഇത് സെറ്റിംഗ്സ് തുറക്കും.",
        },
    ),
    (
        ("search", "find", "magnifying"),
        {
            "en": "This lets you search without scrolling.",
            "ta": "இது ஸ்க்ரோல் செய்யாமல் தேட உதவும்.",
            "hi": "यह बिना स्क्रॉल किए खोजने में मदद करता है।",
            "kn": "ಸ್ಕ್ರಾಲ್ ಮಾಡದೆ ಹುಡುಕಲು ಇದು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
            "te": "స్క్రోల్ చేయకుండా వెతకడానికి ఇది సహాయపడుతుంది.",
            "ml": "സ്ക്രോൾ ചെയ്യാതെ തിരയാൻ ഇത് സഹായിക്കും.",
        },
    ),
    (
        ("captions", "subtitles", "cc"),
        {
            "en": "This turns video text captions on.",
            "ta": "இது வீடியோவில் எழுத்து விளக்கத்தை இயக்கும்.",
            "hi": "यह वीडियो में कैप्शन चालू करता है।",
            "kn": "ಇದು ವಿಡಿಯೋದಲ್ಲಿ ಉಪಶೀರ್ಷಿಕೆಗಳನ್ನು ಆನ್ ಮಾಡುತ್ತದೆ.",
            "te": "ఇది వీడియోలో ఉపశీర్షికలను ఆన్ చేస్తుంది.",
            "ml": "ഇത് വീഡിയോയിൽ സബ്ടൈറ്റിലുകൾ ഓൺ ചെയ്യും.",
        },
    ),
    (
        ("back", "navigate up", "close"),
        {
            "en": "This takes you back safely one screen.",
            "ta": "இது உங்களை பாதுகாப்பாக முந்தைய திரைக்கு அழைத்துச் செல்லும்.",
            "hi": "यह आपको सुरक्षित रूप से पिछली स्क्रीन पर ले जाता है।",
            "kn": "ಇದು ನಿಮ್ಮನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಹಿಂದಿನ ಪರದೆಗೆ ಕರೆದೊಯ್ಯುತ್ತದೆ.",
            "te": "ఇది మిమ్మల్ని సురక్షితంగా వెనుకటి స్క్రీన్ కి తీసుకెళ్తుంది.",
            "ml": "ഇത് നിങ്ങളെ സുരക്ഷിതമായി മുമ്പത്തെ സ്ക്രീനിലേക്ക് കൊണ്ടുപോകും.",
        },
    ),
    (
        ("font size", "display size", "text size"),
        {
            "en": "This lets you make text bigger.",
            "ta": "இது எழுத்துக்களைப் பெரிதாக்க உதவும்.",
            "hi": "यह अक्षरों को बड़ा करने में मदद करता है।",
            "kn": "ಅಕ್ಷರಗಳನ್ನು ದೊಡ್ಡದಾಗಿಸಲು ಇದು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
            "te": "అక్షరాలను పెద్దగా చేయడానికి ఇది సహాయపడుతుంది.",
            "ml": "അക്ഷരങ്ങൾ വലുതാക്കാൻ ഇത് സഹായിക്കും.",
        },
    ),
)

_SCROLL_REASON = {
    "ta": "கீழே மறைந்திருக்கும் விருப்பங்களைப் பார்க்க ஸ்க்ரோல் செய்கிறோம்.",
    "hi": "नीचे छिपे विकल्प देखने के लिए स्क्रॉल कर रहे हैं।",
    "kn": "ಕೆಳಗೆ ಅಡಗಿರುವ ಆಯ್ಕೆಗಳನ್ನು ನೋಡಲು ಸ್ಕ್ರಾಲ್ ಮಾಡುತ್ತಿದ್ದೇವೆ.",
    "te": "కింద దాగి ఉన్న ఎంపికలు చూడడానికి స్క్రోల్ చేస్తున్నాం.",
    "ml": "താഴെ മറഞ്ഞിരിക്കുന്ന ഓപ്ഷനുകൾ കാണാൻ സ്ക്രോൾ ചെയ്യുന്നു.",
}

# {label} is the on-screen label, kept as shown.
_GENERIC_REASON = {
    "ta": "அடுத்த படிக்குச் செல்ல '{label}' உதவுகிறது.",
    "hi": "आगे बढ़ने के लिए '{label}' विकल्प मदद करता है।",
    "kn": "ಮುಂದಿನ ಹೆಜ್ಜೆಗೆ ಹೋಗಲು '{label}' ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
    "te": "తర్వాతి అడుగుకు వెళ్ళడానికి '{label}' సహాయపడుతుంది.",
    "ml": "അടുത്ത ഘട്ടത്തിലേക്ക് പോകാൻ '{label}' സഹായിക്കും.",
}


def _cap_words(text: str, max_words: int = 12) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    words = cleaned.split(" ")
    if len(words) <= max_words:
        return cleaned
    return " ".join(words[:max_words]).rstrip(",;:") + "."


def synthesize_why_text(
    *,
    action: str = "tap",
    target_label: str | None = None,
    language: str = "en",
    existing_why: str | None = None,
) -> str:
    """Return a concise <=12-word teaching rationale in EN/TA/HI/KN/TE/ML (ta_mixed: EN)."""
    if existing_why and existing_why.strip():
        return _cap_words(existing_why)

    lang = (language or "en").strip().lower()
    lbl = (target_label or "").strip()
    low = lbl.lower()

    if action in ("scroll_down", "scroll_up"):
        return _SCROLL_REASON.get(lang, "This brings hidden options into view on screen.")

    for keywords, reasons in _CONTROL_REASONS:
        if any(kw in low for kw in keywords):
            return reasons.get(lang, reasons["en"])

    short_lbl = lbl[:28].strip() if lbl else "this button"
    if lang in _GENERIC_REASON:
        return _GENERIC_REASON[lang].format(label=short_lbl)
    return _cap_words(f"This opens {short_lbl} so we can do the next step.")


_UNSAFE_PRACTICE_IDS = frozenset(
    {
        "wa.send_photo",
        "wa.voice_message",
        "wa.video_call",
        "wa.voice_call",
        "wa.block_contact",
        "phone.call_contact",
        "photos.share_to_whatsapp",
        "contacts.save_number",
    }
)
_UNSAFE_PRACTICE_WORDS = (
    "call ",
    "send ",
    "voice message",
    "share ",
    "block ",
    "delete",
    "pay",
    "transfer",
    "otp",
    "password",
)
_SAFE_PRACTICE_PACKAGES = frozenset(
    {"com.android.settings", "com.google.android.youtube"}
)
_SAFE_PRACTICE_WORDS = (
    "font",
    "text size",
    "brightness",
    "torch",
    "flashlight",
    "wi-fi",
    "wifi",
    "volume",
    "ringtone",
    "captions",
    "notification",
    "dark mode",
    "display size",
)


def is_safe_practice_task(
    package: str | None,
    goal: str | None,
    recipe_id: str | None = None,
) -> bool:
    """Return True only when a guided task is safe and reversible for self-replay (T3)."""
    rid = (recipe_id or "").strip().lower()
    if rid in _UNSAFE_PRACTICE_IDS:
        return False
    low_goal = f" {(goal or '').strip().lower()} "
    if any(w in low_goal for w in _UNSAFE_PRACTICE_WORDS):
        return False
    pkg = (package or "").strip().lower()
    if pkg in _SAFE_PRACTICE_PACKAGES:
        return True
    return any(w in low_goal for w in _SAFE_PRACTICE_WORDS)

