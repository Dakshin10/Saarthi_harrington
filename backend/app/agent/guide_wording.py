"""What Saarthi says when guide mode runs on action mode's loop: the user does every step.

"Tap Bluetooth", never "Pressing Bluetooth" or "Turning on Bluetooth". The sentences are made from
the step and from what is on the screen, never from the model's own words.
"""
from __future__ import annotations

from typing import Any

from app.agent.action_settings import switch_name
from app.agent.action_wording import open_sentence, step_sentence
from app.agent.schemas import Element, ScreenSnapshot

# NEEDS NATIVE REVIEW: every line except English.
TEXT: dict[str, dict[str, str]] = {
    "tap": {
        "en": "Tap {x}.", "ta": "{x} என்பதைத் தொடுங்கள்.", "ta_mixed": "{x}-a thodunga.",
        "hi": "{x} पर टैप करें।", "kn": "{x} ಒತ್ತಿ.", "te": "{x} నొక్కండి.",
        "ml": "{x} അമർത്തൂ.",
    },
    "tap_marked": {
        "en": "Tap the marked place.", "ta": "குறியிட்ட இடத்தைத் தொடுங்கள்.",
        "ta_mixed": "Mark panna edatha thodunga.", "hi": "निशान वाली जगह पर टैप करें।",
        "kn": "ಗುರುತು ಮಾಡಿದ ಜಾಗವನ್ನು ಒತ್ತಿ.", "te": "గుర్తు పెట్టిన చోట నొక్కండి.",
        "ml": "അടയാളപ്പെടുത്തിയ സ്ഥലത്ത് അമർത്തൂ.",
    },
    "hold": {
        "en": "Press and hold {x}.", "ta": "{x} என்பதை அழுத்திப் பிடியுங்கள்.",
        "ta_mixed": "{x}-a azhuthi pidinga.", "hi": "{x} को दबाकर रखें।",
        "kn": "{x} ಒತ್ತಿ ಹಿಡಿಯಿರಿ.", "te": "{x} నొక్కి పట్టుకోండి.",
        "ml": "{x} അമർത്തിപ്പിടിക്കൂ.",
    },
    "type": {
        "en": "Tap here and type: {x}", "ta": "இங்கே தொட்டு எழுதுங்கள்: {x}",
        "ta_mixed": "Inga thottu type pannunga: {x}", "hi": "यहाँ टैप करके लिखें: {x}",
        "kn": "ಇಲ್ಲಿ ಒತ್ತಿ ಬರೆಯಿರಿ: {x}", "te": "ఇక్కడ నొక్కి టైప్ చేయండి: {x}",
        "ml": "ഇവിടെ അമർത്തി ടൈപ്പ് ചെയ്യൂ: {x}",
    },
    "scroll_down": {
        "en": "Scroll down slowly.", "ta": "மெதுவாகக் கீழே நகர்த்துங்கள்.",
        "ta_mixed": "Medhuva keezha scroll pannunga.", "hi": "धीरे-धीरे नीचे स्क्रॉल करें।",
        "kn": "ನಿಧಾನವಾಗಿ ಕೆಳಗೆ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ.", "te": "నెమ్మదిగా కిందకు స్క్రోల్ చేయండి.",
        "ml": "പതുക്കെ താഴേക്ക് സ്ക്രോൾ ചെയ്യൂ.",
    },
    "scroll_up": {
        "en": "Scroll up slowly.", "ta": "மெதுவாக மேலே நகர்த்துங்கள்.",
        "ta_mixed": "Medhuva mela scroll pannunga.", "hi": "धीरे-धीरे ऊपर स्क्रॉल करें।",
        "kn": "ನಿಧಾನವಾಗಿ ಮೇಲೆ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ.", "te": "నెమ్మదిగా పైకి స్క్రోల్ చేయండి.",
        "ml": "പതുക്കെ മുകളിലേക്ക് സ്ക്രോൾ ചെയ്യൂ.",
    },
    "back": {
        "en": "Go back one page.", "ta": "ஒரு பக்கம் பின்னால் செல்லுங்கள்.",
        "ta_mixed": "Oru page pinnaadi ponga.", "hi": "एक पेज पीछे जाएँ।",
        "kn": "ಒಂದು ಪುಟ ಹಿಂದೆ ಹೋಗಿ.", "te": "ఒక పేజీ వెనక్కి వెళ్ళండి.",
        "ml": "ഒരു പേജ് പിന്നോട്ട് പോകൂ.",
    },
    "home": {
        "en": "Go to your home screen.", "ta": "முகப்புத் திரைக்குச் செல்லுங்கள்.",
        "ta_mixed": "Home screen-ku ponga.", "hi": "होम स्क्रीन पर जाएँ।",
        "kn": "ಹೋಮ್ ಪರದೆಗೆ ಹೋಗಿ.", "te": "హోమ్ స్క్రీన్‌కు వెళ్ళండి.",
        "ml": "ഹോം സ്ക്രീനിലേക്ക് പോകൂ.",
    },
    "wait": {
        "en": "One moment.", "ta": "ஒரு நிமிடம்.", "ta_mixed": "Oru nimisham.",
        "hi": "एक क्षण।", "kn": "ಒಂದು ಕ್ಷಣ.", "te": "ఒక్క క్షణం.", "ml": "ഒരു നിമിഷം.",
    },
    "warn": {
        "en": "Please check everything first. If it is right, tap {x} yourself.",
        "ta": "முதலில் எல்லாவற்றையும் சரிபாருங்கள். சரியாக இருந்தால் {x} என்பதை நீங்களே தொடுங்கள்.",
        "ta_mixed": "Mudhalla ellaam check pannunga. Sariyaa irundha {x}-a neengale thodunga.",
        "hi": "पहले सब कुछ जाँच लें। सही हो तो {x} ख़ुद दबाएँ।",
        "kn": "ಮೊದಲು ಎಲ್ಲವನ್ನೂ ಪರಿಶೀಲಿಸಿ. ಸರಿಯಿದ್ದರೆ {x} ನೀವೇ ಒತ್ತಿ.",
        "te": "ముందు అన్నీ సరిచూసుకోండి. సరిగ్గా ఉంటే {x} మీరే నొక్కండి.",
        "ml": "ആദ്യം എല്ലാം പരിശോധിക്കൂ. ശരിയാണെങ്കിൽ {x} നിങ്ങൾ തന്നെ അമർത്തൂ.",
    },
    "failed": {
        "en": "I could not find the next step. Please ask me again.",
        "ta": "அடுத்த படி கிடைக்கவில்லை. மீண்டும் கேளுங்கள்.",
        "ta_mixed": "Adutha step kidaikkala. Thirumba kelunga.",
        "hi": "मुझे अगला कदम नहीं मिला। कृपया फिर से पूछें।",
        "kn": "ಮುಂದಿನ ಹಂತ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಕೇಳಿ.",
        "te": "తర్వాతి అడుగు దొరకలేదు. దయచేసి మళ్ళీ అడగండి.",
        "ml": "അടുത്ത ഘട്ടം കണ്ടെത്താനായില്ല. ദയവായി വീണ്ടും ചോദിക്കൂ.",
    },
    "refused": {
        "en": "I cannot guide you on this page. Please be careful here.",
        "ta": "இந்தப் பக்கத்தில் என்னால் வழிகாட்ட முடியாது. இங்கே கவனமாக இருங்கள்.",
        "ta_mixed": "Indha page-la naan vazhi kaatta mudiyaadhu. Inga kavanama irunga.",
        "hi": "इस पेज पर मैं रास्ता नहीं दिखा सकता। कृपया यहाँ सावधान रहें।",
        "kn": "ಈ ಪುಟದಲ್ಲಿ ನಾನು ದಾರಿ ತೋರಿಸಲು ಆಗುವುದಿಲ್ಲ. ಇಲ್ಲಿ ಎಚ್ಚರಿಕೆಯಿಂದಿರಿ.",
        "te": "ఈ పేజీలో నేను దారి చూపలేను. దయచేసి ఇక్కడ జాగ్రత్తగా ఉండండి.",
        "ml": "ഈ പേജിൽ എനിക്ക് വഴി കാണിക്കാനാവില്ല. ദയവായി ഇവിടെ ശ്രദ്ധിക്കൂ.",
    },
    "unproven": {
        "en": "I cannot tell if this is finished. Please look at the screen.",
        "ta": "இது முடிந்ததா என்று எனக்குத் தெரியவில்லை. திரையைப் பாருங்கள்.",
        "ta_mixed": "Idhu mudinjidhaa-nu theriyala. Screen-a paarunga.",
        "hi": "मुझे पता नहीं कि यह पूरा हुआ या नहीं। कृपया स्क्रीन देखें।",
        "kn": "ಇದು ಮುಗಿಯಿತೇ ಎಂದು ನನಗೆ ಗೊತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಪರದೆ ನೋಡಿ.",
        "te": "ఇది పూర్తయిందో లేదో నాకు తెలియదు. దయచేసి స్క్రీన్ చూడండి.",
        "ml": "ഇത് പൂർത്തിയായോ എന്ന് എനിക്ക് അറിയില്ല. ദയവായി സ്ക്രീൻ നോക്കൂ.",
    },
}

_MAX_LABEL = 40
_BACK_ARROWS = frozenset({"navigate up", "back"})  # read by screen readers, not shown

# Apps opened for the user that action mode has no name for (it uses an intent there).
_APPS = {
    "com.google.android.deskclock": "Clock",
    "com.google.android.calendar": "Calendar",
    "com.google.android.dialer": "Phone",
    "com.google.android.contacts": "Contacts",
}


def say(code: str, language: str, **values: str) -> str:
    table = TEXT[code]
    return (table.get(language) or table["en"]).format(**values)


def _text(el: Element) -> str:
    return (el.text or el.desc or "").strip()


def shown_name(step: dict[str, Any], snap: ScreenSnapshot | None) -> str:
    """What the user can read on the control: a switch by its row, a button by its own text."""
    named = str(step.get("label") or "").strip()
    element_id = step.get("element_id")
    if snap is None or element_id is None:
        return named[:_MAX_LABEL]
    switch = switch_name(element_id, snap)
    if switch is not None:
        row = next((_text(e) for e in snap.elements if _text(e).lower() == switch), switch)
        return (named or row)[:_MAX_LABEL]
    inside = [e for e in snap.elements if e.visible and _text(e)
              and element_id in (e.id, e.clickable_ancestor_id)]
    inside.sort(key=lambda e: e.id != element_id)
    texts = [_text(e) for e in inside]
    return (named if named in texts or not texts else texts[0])[:_MAX_LABEL]


def guide_sentence(step: dict[str, Any], snap: ScreenSnapshot | None, language: str) -> str:
    """One short instruction for the step the user is about to do."""
    action = str(step.get("action"))
    if action == "type_text":
        return say("type", language, x=str(step.get("text") or ""))
    if action in ("scroll_down", "scroll_up", "back", "home", "wait"):
        return say(action, language)
    if action in ("open_app", "open_intent"):
        app = _APPS.get(str(step.get("package") or ""))
        if app is not None:
            return open_sentence(app, language)
        return step_sentence(step, language) or say("wait", language)
    name = shown_name(step, snap)
    if name.lower() in _BACK_ARROWS:
        return say("back", language)
    if not name:
        return say("tap_marked", language)
    return say("hold" if action == "long_press" else "tap", language, x=name)


def guide_warning(step: dict[str, Any], snap: ScreenSnapshot | None, language: str) -> str:
    """For Send, Save, Delete and the like: the user presses it herself, after checking."""
    return say("warn", language, x=shown_name(step, snap) or "OK")
