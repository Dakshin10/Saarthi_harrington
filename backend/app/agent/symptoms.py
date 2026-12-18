"""Symptom fallback table for partial speech when the intent model is unavailable or times out.

Covers common elderly phone problems across 6 languages plus romanised Tamil and Hindi.
Never guesses payments, OTPs, deletions, or account changes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.agent.intent_fidelity import is_unsupported_action
from app.safety.policy import is_refused_intent


class Interpretation(BaseModel):
    app: str | None = None
    goal: str
    label: str
    confidence: float = Field(ge=0.0, le=1.0)


class SymptomMatch(BaseModel):
    intent_class: str = "task"
    app: str | None = None
    goal: str
    confidence: float
    interpretations: list[Interpretation] = Field(default_factory=list)
    understood_text: str | None = None


@dataclass(frozen=True)
class _SymptomRule:
    id: str
    patterns: tuple[str, ...]
    app: str | None
    goal: str
    confidence: float
    alternatives: tuple[tuple[str | None, str, dict[str, str], float], ...]
    understood: dict[str, str]


_WHOLE_PHONE_LABEL: dict[str, str] = {
    "en": "Whole phone",
    "ta": "போன் முழுவதும்",
    "ta_mixed": "Whole phone",
    "hi": "पूरा फ़ोन",
    "kn": "ಇಡೀ ಫೋನ್",  # NEEDS NATIVE REVIEW
    "te": "ఫోన్ మొత్తం",  # NEEDS NATIVE REVIEW
    "ml": "ഫോൺ മുഴുവൻ",  # NEEDS NATIVE REVIEW
}

_WHATSAPP_LABEL: dict[str, str] = {
    "en": "In WhatsApp",
    "ta": "வாட்ஸ்அப்பில்",
    "ta_mixed": "WhatsApp-la",
    "hi": "व्हाट्सऐप में",
    "kn": "WhatsApp ನಲ್ಲಿ",  # NEEDS NATIVE REVIEW
    "te": "WhatsApp లో",  # NEEDS NATIVE REVIEW
    "ml": "WhatsApp-ൽ",  # NEEDS NATIVE REVIEW
}


_RULES: tuple[_SymptomRule, ...] = (
    _SymptomRule(
        id="font_bigger_whatsapp",
        patterns=(
            r"\b(?:what?s?app|wattsapp|watsapp)\b.*\b(?:small|tiny|bigger|larger|font|text|letters?|can'?t\s+read|hard\s+to\s+read)\b",
            r"\b(?:small|tiny|bigger|larger|font|text|letters?)\b.*\b(?:what?s?app|wattsapp|watsapp)\b",
            r"(?:ezhuthu|chinnadha|perusa).*(?:what?s?app|wattsapp|watsapp)|(?:what?s?app|wattsapp|watsapp).*(?:ezhuthu|chinnadha|perusa|chote|chota|bada)",
            r"(?:what?s?app|wattsapp|watsapp|व्हाट्सऐप|व्हाट्सएप).*(?:अक्षर|फ़ॉन्ट|छोटा|बड़ा|छोटे|बड़े)|(?:अक्षर|फ़ॉन्ट).*(?:what?s?app|wattsapp|watsapp|व्हाट्सऐप|व्हाट्सएप)",
            r"வாட்ஸ்அப்.*(?:எழுத்து|சின்ன|பெரி)|(?:எழுத்து|சின்ன|பெரி).*வாட்ஸ்அப்",
            r"(?:what?s?app|wattsapp).*(?:ಅಕ್ಷರ|ಅಕ್ಷರದ)|(?:what?s?app|wattsapp).*(?:అక్షర|అక్షరాలు)|(?:what?s?app|wattsapp).*(?:അക്ഷര|അക്ഷരം)",
        ),
        app="WhatsApp",
        goal="increase font size",
        confidence=0.88,
        alternatives=(
            ("WhatsApp", "increase font size", _WHATSAPP_LABEL, 0.88),
        ),
        understood={
            "en": "I'll help you make the letters bigger in WhatsApp.",
            "ta": "வாட்ஸ்அப்பில் எழுத்தைப் பெரிதாக்க உதவுகிறேன்.",
            "ta_mixed": "WhatsApp-la ezhuthu perusa panna udhavuren.",
            "hi": "व्हाट्सऐप में अक्षर बड़े करने में मदद करती हूँ।",
            "kn": "WhatsApp ನಲ್ಲಿ ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "WhatsApp లో అక్షరాలు పెద్దవి చేయడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "WhatsApp-ൽ അക്ഷരങ്ങൾ വലുതാക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="font_smaller",
        patterns=(
            r"\b(?:font|text|letters?|words?)\b.*\b(?:too\s+big|smaller|shrink|reduce|decrease)\b",
            r"\bmake\b.*\bsmaller\b",
            r"சிறியதாக்கு|சின்னதா\s+பண்ணு|chinna\s*pannu|ezhuthu.*chinna\s*pannu",
            r"अक्षर.*छोटे\s+कर|फ़ॉन्ट.*छोटा\s+कर|chota\s*karo",
            r"ಅಕ್ಷರ.*ಚಿಕ್ಕದು\s+ಮಾಡಿ",
            r"అక్షరాలు.*చిన్నవి\s+చేయండి",
            r"അക്ഷരം.*ചെറുതാക്കൂ",
        ),
        app="Settings",
        goal="decrease font size",
        confidence=0.68,
        alternatives=(
            ("Settings", "decrease font size", _WHOLE_PHONE_LABEL, 0.68),
            ("WhatsApp", "decrease font size", _WHATSAPP_LABEL, 0.64),
        ),
        understood={
            "en": "Do you want smaller letters?",
            "ta": "எழுத்துகளைச் சிறிதாக்கவா?",
            "ta_mixed": "Ezhuthu chinna pannanuma?",
            "hi": "क्या आप अक्षर छोटे करना चाहते हैं?",
            "kn": "ಅಕ್ಷರಗಳನ್ನು ಚಿಕ್ಕದು ಮಾಡಬೇಕೆ?",  # NEEDS NATIVE REVIEW
            "te": "అక్షరాలను చిన్నవి చేయాలా?",  # NEEDS NATIVE REVIEW
            "ml": "അക്ഷരങ്ങൾ ചെറുതാക്കണോ?",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="font_bigger_ambiguous",
        patterns=(
            r"\b(?:letters?|text|font|words?|writing)\b.*\b(?:too\s+small|very\s+small|small|tiny|can'?t\s+read|hard\s+to\s+read|bigger|larger)\b",
            r"\b(?:can'?t|cannot|hard\s+to)\s+read\b.*\b(?:screen|text|letters?|messages?)\b",
            r"எழுத்து.*சிறி|எழுத்து.*பெரி|ezhuthu\s+chinnadha|ezhuthu\s+perusa",
            r"अक्षर.*(?:छोटे|बड़े)|दिखाई\s+नहीं\s+दे|padha\s+nahi\s+ja\s+raha|akshar\s+chote",
            r"ಅಕ್ಷರ.*(?:ಸಣ್ಣ|ಚಿಕ್ಕ|ದೊಡ್ಡ)",
            r"అక్షరాలు.*(?:చిన్న|పెద్ద)",
            r"അക്ഷരം.*(?:ചെറു|വലു)",
        ),
        app=None,
        goal="increase font size",
        confidence=0.66,
        alternatives=(
            ("WhatsApp", "increase font size", _WHATSAPP_LABEL, 0.66),
            ("Settings", "increase font size", _WHOLE_PHONE_LABEL, 0.64),
        ),
        understood={
            "en": "In WhatsApp, or on the whole phone?",
            "ta": "வாட்ஸ்அப்பில் எழுத்தைப் பெரிதாக்கவா, அல்லது போன் முழுவதுமா?",
            "ta_mixed": "WhatsApp-la ezhuthu perusa pannanuma, illa phone muzhuvadhumaa?",
            "hi": "व्हाट्सऐप में, या पूरे फ़ोन में?",
            "kn": "WhatsApp ನಲ್ಲಿಯೇ, ಅಥವಾ ಇಡೀ ಫೋನ್‌ನಲ್ಲಿಯೇ?",  # NEEDS NATIVE REVIEW
            "te": "WhatsApp లోనా, లేదా ఫోన్ మొత్తంలోనా?",  # NEEDS NATIVE REVIEW
            "ml": "WhatsApp-ലോ, അതോ ഫോൺ മുഴുവനുമാണോ?",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="volume_up",
        patterns=(
            r"\b(?:can'?t|cannot|not\s+able\s+to)\s+hear\b|\bno\s+sound\b|\bvery\s+quiet\b|\blow\s+volume\b|\bvolume\s+(?:up|high|increase|low)\b|\bno\s+audio\b",
            r"சத்தம்\s+கேட்கவில்லை|சத்தம்\s+இல்லை|குரல்\s+குறை|satham\s+kekala|sound\s+varala",
            r"आवाज़\s+नहीं|सुनाई\s+नहीं|आवाज़\s+कम|awaaz\s+nahi|awaz\s+nahi|awaaz\s+kam",
            r"ಶಬ್ದ\s+ಕೇಳುತ್ತಿಲ್ಲ|ಧ್ವನಿ\s+ಇಲ್ಲ|ಸೌಂಡ್\s+ಕಡಿಮೆ",
            r"శబ్దం\s+వినపడటం\s+లేదు|సౌండ్\s+రావడం\s+లేదు",
            r"ശബ്ദം\s+കേൾക്കുന്നില്ല|സൗണ്ട്\s+കുറവാണ്",
        ),
        app="Settings",
        goal="increase volume",
        confidence=0.86,
        alternatives=(
            ("Settings", "increase volume", {"en": "Increase volume"}, 0.86),
        ),
        understood={
            "en": "I'll help you turn up the phone volume.",
            "ta": "போனின் சத்தத்தை அதிகரிக்க உதவுகிறேன்.",
            "ta_mixed": "Phone sound adhigam panna udhavuren.",
            "hi": "फ़ोन की आवाज़ बढ़ाने में मदद करती हूँ।",
            "kn": "ಫೋನ್ ಶಬ್ದ ಹೆಚ್ಚಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "ఫోన్ సౌండ్ పెంచడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "ഫോണിന്റെ ശബ്ദം കൂട്ടാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="volume_down",
        patterns=(
            r"\btoo\s+loud\b|\bvery\s+loud\b|\bvolume\s+(?:down|low|decrease|reduce|lower)\b|\blower\s+the\s+sound\b",
            r"சத்தம்\s+அதிக|satham\s+adhigam|sound\s+jaasthi",
            r"आवाज़\s+बहुत\s+ज़्यादा|आवाज़\s+कम\s+कर|awaaz\s+zyada|awaaz\s+kam\s+kar",
            r"ಶಬ್ದ\s+ತುಂಬಾ\s+ಜಾಸ್ತಿ",
            r"శబ్దం\s+చాలా\s+ఎక్కువ",
            r"ശബ്ദം\s+വളരെ\s+കൂടുതലാണ്",
        ),
        app="Settings",
        goal="decrease volume",
        confidence=0.86,
        alternatives=(
            ("Settings", "decrease volume", {"en": "Lower volume"}, 0.86),
        ),
        understood={
            "en": "I'll help you lower the phone volume.",
            "ta": "போனின் சத்தத்தைக் குறைக்க உதவுகிறேன்.",
            "ta_mixed": "Phone sound kammi panna udhavuren.",
            "hi": "फ़ोन की आवाज़ कम करने में मदद करती हूँ।",
            "kn": "ಫೋನ್ ಶಬ್ದ ಕಡಿಮೆ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "ఫోన్ సౌండ్ తగ్గించడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "ഫോണിന്റെ ശബ്ദം കുറയ്ക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="brightness_up",
        patterns=(
            r"\b(?:very\s+dark|too\s+dark|screen\s+(?:is\s+)?dark|dim\s+screen|can'?t\s+see\s+screen|increase\s+brightness|more\s+brightness)\b",
            r"திரை\s+இருட்டா|வெளிச்சம்\s+இல்லை|screen\s+irutta|velicham\s+venum",
            r"स्क्रीन\s+अंधेरा|रोशनी\s+कम|चमक\s+बढ़ा|screen\s+andhera|roshni\s+badha",
            r"ಸ್ಕ್ರೀನ್\s+ಕತ್ತಲೆ|ಬೆಳಕು\s+ಕಡಿಮೆ",
            r"స్క్రీన్\s+చీకటిగా|వెలుతురు\s+పెంచు",
            r"സ്ക്രീൻ\s+ഇരുട്ടാണ്|വെളിച്ചം\s+കൂട്ടു",
        ),
        app="Settings",
        goal="increase brightness",
        confidence=0.86,
        alternatives=(
            ("Settings", "increase brightness", {"en": "Increase brightness"}, 0.86),
        ),
        understood={
            "en": "I'll help you make the screen brighter.",
            "ta": "திரையின் வெளிச்சத்தை அதிகரிக்க உதவுகிறேன்.",
            "ta_mixed": "Screen velicham adhigam panna udhavuren.",
            "hi": "स्क्रीन की रोशनी बढ़ाने में मदद करती हूँ।",
            "kn": "ಸ್ಕ್ರೀನ್ ಬೆಳಕು ಹೆಚ್ಚಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "స్క్రీన్ వెలుతురు పెంచడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "സ്ക്രീനിന്റെ വെളിച്ചം കൂട്ടാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="brightness_down",
        patterns=(
            r"\b(?:too\s+bright|hurts?\s+(?:my\s+)?eyes|glaring|decrease\s+brightness|lower\s+brightness|dim\s+the\s+screen)\b",
            r"வெளிச்சம்\s+அதிக|velicham\s+adhigam",
            r"रोशनी\s+बहुत\s+ज़्यादा|रोशनी\s+कम\s+कर",
            r"ಬೆಳಕು\s+ತುಂಬಾ\s+ಜಾಸ್ತಿ",
            r"వెలుతురు\s+చాలా\s+ఎక్కువ",
            r"വെളിച്ചം\s+വളരെ\s+കൂടുതലാണ്",
        ),
        app="Settings",
        goal="decrease brightness",
        confidence=0.84,
        alternatives=(
            ("Settings", "decrease brightness", {"en": "Lower brightness"}, 0.84),
        ),
        understood={
            "en": "I'll help you lower the screen brightness.",
            "ta": "திரையின் வெளிச்சத்தைக் குறைக்க உதவுகிறேன்.",
            "ta_mixed": "Screen velicham kammi panna udhavuren.",
            "hi": "स्क्रीन की रोशनी कम करने में मदद करती हूँ।",
            "kn": "ಸ್ಕ್ರೀನ್ ಬೆಳಕು ಕಡಿಮೆ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "స్క్రీన్ వెలుతురు తగ్గించడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "സ്ക്രീനിന്റെ വെളിച്ചം കുറയ്ക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="internet_wifi",
        patterns=(
            r"\b(?:internet|net|wi-?fi|network)\b.*\b(?:not\s+coming|not\s+working|no\s+connection|off|down|stopped)\b|\b(?:turn\s+on|connect)\s+(?:wi-?fi|internet)\b",
            r"இணையம்\s+வரவில்லை|நெட்\s+வரவில்லை|wifi\s+varala|net\s+varala",
            r"इंटरनेट\s+नहीं|नेट\s+नहीं\s+आ|वाई-?फाई\s+नहीं|net\s+nahi\s+aa\s+raha|internet\s+nahi",
            r"ಇಂಟರ್ನೆಟ್\s+ಬರುತ್ತಿಲ್ಲ|ನೆಟ್\s+ಇಲ್ಲ",
            r"ఇంటర్నెట్\s+రావడం\s+లేదు|నెట్\s+లేదు",
            r"ഇന്റർനെറ്റ്\s+കിട്ടുന്നില്ല|നെറ്റ്\s+ഇല്ല",
        ),
        app="Settings",
        goal="check Wi-Fi or mobile data",
        confidence=0.84,
        alternatives=(
            ("Settings", "check Wi-Fi or mobile data", {"en": "Wi-Fi & network"}, 0.84),
        ),
        understood={
            "en": "I'll help you check Wi-Fi and mobile data in Settings.",
            "ta": "அமைப்புகளில் Wi-Fi மற்றும் நெட்டைச் சரிபார்க்க உதவுகிறேன்.",
            "ta_mixed": "Settings-la Wi-Fi matrum net check panna udhavuren.",
            "hi": "सेटिंग्स में वाई-फ़ाई और नेट जाँचने में मदद करती हूँ।",
            "kn": "ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ Wi-Fi ಮತ್ತು ನೆಟ್ ಪರಿಶೀಲಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "సెట్టింగ్స్‌లో Wi-Fi మరియు నెట్ చూడటానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "സെറ്റിംഗ്സിൽ Wi-Fi-യും നെറ്റും പരിശോധിക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="bluetooth",
        patterns=(
            r"\b(?:bluetooth|earphone|headphones|speaker)\b.*\b(?:connect|pair|not\s+connecting|turn\s+on|on)\b|\bturn\s+on\s+bluetooth\b",
            r"புளூடூத்|bluetooth\s+on",
            r"ब्लूटूथ",
            r"ಬ್ಲೂಟೂತ್",
            r"బ్లూటూత్",
            r"ബ്ലൂടൂത്ത്",
        ),
        app="Settings",
        goal="turn on Bluetooth",
        confidence=0.82,
        alternatives=(
            ("Settings", "turn on Bluetooth", {"en": "Bluetooth"}, 0.82),
        ),
        understood={
            "en": "I'll help you open Bluetooth in Settings.",
            "ta": "அமைப்புகளில் புளூடூத்தைத் திறக்க உதவுகிறேன்.",
            "ta_mixed": "Settings-la Bluetooth open panna udhavuren.",
            "hi": "सेटिंग्स में ब्लूटूथ खोलने में मदद करती हूँ।",
            "kn": "ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಬ್ಲೂಟೂತ್ ತೆರೆಯಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "సెట్టింగ్స్‌లో బ్లూటూత్ తెరవడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "സെറ്റിംഗ്സിൽ ബ്ലൂടൂത്ത് തുറക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="video_call_whatsapp",
        patterns=(
            r"\bvideo\s*call\b|\bsee\s+(?:my\s+)?(?:son|daughter|family|grandson|granddaughter)\b",
            r"வீடியோ\s*கால்|video\s*call",
            r"वीडियो\s*कॉल",
            r"ವಿಡಿಯೋ\s*ಕಾಲ್",
            r"వీడియో\s*కాల్",
            r"വീഡിയോ\s*കോൾ",
        ),
        app="WhatsApp",
        goal="start a video call",
        confidence=0.84,
        alternatives=(
            ("WhatsApp", "start a video call", {"en": "WhatsApp video call"}, 0.84),
        ),
        understood={
            "en": "I'll help you start a video call in WhatsApp.",
            "ta": "வாட்ஸ்அப்பில் வீடியோ கால் செய்ய உதவுகிறேன்.",
            "ta_mixed": "WhatsApp-la video call panna udhavuren.",
            "hi": "व्हाट्सऐप पर वीडियो कॉल करने में मदद करती हूँ।",
            "kn": "WhatsApp ನಲ್ಲಿ ವಿಡಿಯೋ ಕಾಲ್ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "WhatsApp లో వీడియో కాల్ చేయడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "WhatsApp-ൽ വീഡിയോ കോൾ ചെയ്യാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="send_photo_whatsapp",
        patterns=(
            r"\bsend\s+(?:a\s+)?(?:photo|picture|image|pic)s?\b|\bshare\s+(?:a\s+)?photo\b",
            r"புகைப்படம்\s+அனுப்பு|photo\s+anuppu",
            r"फ़ोटो\s+भेज|photo\s+bhej",
            r"ಫೋಟೋ\s+ಕಳುಹಿಸ",
            r"ఫోటో\s+పంపు",
            r"ഫോട്ടോ\s+അയക്ക",
        ),
        app="WhatsApp",
        goal="send a photo",
        confidence=0.84,
        alternatives=(
            ("WhatsApp", "send a photo", {"en": "Send on WhatsApp"}, 0.84),
        ),
        understood={
            "en": "I'll help you send a photo on WhatsApp.",
            "ta": "வாட்ஸ்அப்பில் புகைப்படம் அனுப்ப உதவுகிறேன்.",
            "ta_mixed": "WhatsApp-la photo anuppa udhavuren.",
            "hi": "व्हाट्सऐप पर फ़ोटो भेजने में मदद करती हूँ।",
            "kn": "WhatsApp ನಲ್ಲಿ ಫೋಟೋ ಕಳುಹಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "WhatsApp లో ఫోటో పంపడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "WhatsApp-ൽ ഫോട്ടോ അയക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="battery_draining",
        patterns=(
            r"\bbattery\b.*\b(?:fast|drain|dying|low|saving|saver|check)\b",
            r"பேட்டரி.*சீக்கிரம்|battery\s+seekiram",
            r"बैटरी.*जल्दी\s+ख़त्म|बैटरी\s+कम",
            r"ಬ್ಯಾಟರಿ\s+ಬೇಗ",
            r"బ్యాటరీ\s+త్వరగా",
            r"ബാറ്ററി\s+വേഗം",
        ),
        app="Settings",
        goal="check battery settings",
        confidence=0.80,
        alternatives=(
            ("Settings", "check battery settings", {"en": "Battery settings"}, 0.80),
        ),
        understood={
            "en": "I'll help you check battery settings.",
            "ta": "அமைப்புகளில் பேட்டரி நிலையைப் பார்க்க உதவுகிறேன்.",
            "ta_mixed": "Settings-la battery check panna udhavuren.",
            "hi": "सेटिंग्स में बैटरी जाँचने में मदद करती हूँ।",
            "kn": "ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ಬ್ಯಾಟರಿ ಪರಿಶೀಲಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "సెట్టింగ్స్‌లో బ్యాటరీ చూడటానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "സെറ്റിംഗ്സിൽ ബാറ്ററി പരിശോധിക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="flashlight",
        patterns=(
            r"\b(?:flashlight|torch|dark\s+here)\b",
            r"டார்ச்|torch\s+on",
            r"टॉर्च|फ्लैशलाइट",
            r"ಟಾರ್ಚ್",
            r"టార్చ్",
            r"ടോർച്ച്",
        ),
        app="Settings",
        goal="turn on flashlight",
        confidence=0.82,
        alternatives=(
            ("Settings", "turn on flashlight", {"en": "Flashlight"}, 0.82),
        ),
        understood={
            "en": "I'll help you turn on the flashlight.",
            "ta": "டார்ச் லைட்டை இயக்க உதவுகிறேன்.",
            "ta_mixed": "Torch light on panna udhavuren.",
            "hi": "टॉर्च चालू करने में मदद करती हूँ।",
            "kn": "ಟಾರ್ಚ್ ಆನ್ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "టార్చ్ ఆన్ చేయడానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "ടോർച്ച് ഓൺ ചെയ്യാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
    _SymptomRule(
        id="ringtone_notifications",
        patterns=(
            r"\b(?:ringtone|phone\s+not\s+ringing|didn'?t\s+ring|missed\s+calls?\s+sound)\b",
            r"போன்\s+மணி\s+அடிக்கவில்லை|ring\s+aagala",
            r"फ़ोन\s+नहीं\s+बज|रिंगटोन",
            r"ರಿಂಗ್‌ಟೋನ್|ಫೋನ್\s+ರಿಂಗ್\s+ಆಗುತ್ತಿಲ್ಲ",
            r"రింగ్‌టోన్|ఫోన్\s+మోగడం\s+లేదు",
            r"റിംഗ്‌ടോൺ|ഫോൺ\s+അടിക്കുന്നില്ല",
        ),
        app="Settings",
        goal="check ringtone volume",
        confidence=0.80,
        alternatives=(
            ("Settings", "check ringtone volume", {"en": "Sound & ringtone"}, 0.80),
        ),
        understood={
            "en": "I'll help you check ringtone and sound in Settings.",
            "ta": "அமைப்புகளில் ரிங்டோன் சத்தத்தைச் சரிபார்க்க உதவுகிறேன்.",
            "ta_mixed": "Settings-la ringtone sound check panna udhavuren.",
            "hi": "सेटिंग्स में रिंगटोन की आवाज़ जाँचने में मदद करती हूँ।",
            "kn": "ಸೆಟ್ಟಿಂಗ್ಸ್‌ನಲ್ಲಿ ರಿಂಗ್‌ಟೋನ್ ಶಬ್ದ ಪರಿಶೀಲಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",  # NEEDS NATIVE REVIEW
            "te": "సెట్టింగ్స్‌లో రింగ్‌టోన్ శబ్దం చూడటానికి సహాయం చేస్తాను.",  # NEEDS NATIVE REVIEW
            "ml": "സെറ്റിംഗ്സിൽ റിംഗ്‌ടോൺ ശബ്ദം പരിശോധിക്കാൻ സഹായിക്കാം.",  # NEEDS NATIVE REVIEW
        },
    ),
)


def _pick_lang(table: dict[str, str], language: str) -> str:
    return table.get(language) or table.get("en", "")


def lookup_symptom_intent(
    transcript: str,
    *,
    language: str = "en",
    previous_task: dict[str, str] | None = None,
) -> SymptomMatch | None:
    """Match a partial symptom utterance when the LLM failed or timed out."""
    clean = transcript.strip()
    if not clean or is_refused_intent(clean) or is_unsupported_action(clean):
        return None
    lower = clean.lower()

    # Follow-up direction words like "bigger" / "smaller" with a previous font/volume task.
    if previous_task and re.fullmatch(
        r"(?:make\s+it\s+)?(?:bigger|larger|smaller|louder|softer|quieter|brighter|dimmer)\.?",
        lower,
    ):
        prev_app = previous_task.get("app") or "Settings"
        prev_goal = previous_task.get("goal") or ""
        if any(w in lower for w in ("smaller", "softer", "quieter", "dimmer")):
            goal = re.sub(r"\b(?:increase|bigger|larger)\b", "decrease", prev_goal, flags=re.I)
            if goal == prev_goal:
                goal = "decrease " + prev_goal if prev_goal else "decrease size"
        else:
            goal = re.sub(r"\b(?:decrease|smaller|lower)\b", "increase", prev_goal, flags=re.I)
            if goal == prev_goal:
                goal = "increase " + prev_goal if prev_goal else "increase size"
        return SymptomMatch(
            app=prev_app,
            goal=goal.strip(),
            confidence=0.85,
            interpretations=[
                Interpretation(app=prev_app, goal=goal.strip(), label=prev_app, confidence=0.85)
            ],
            understood_text=None,
        )

    for rule in _RULES:
        if any(re.search(pat, clean, re.IGNORECASE) for pat in rule.patterns):
            interps = [
                Interpretation(
                    app=alt_app,
                    goal=alt_goal,
                    label=_pick_lang(alt_labels, language),
                    confidence=alt_conf,
                )
                for alt_app, alt_goal, alt_labels, alt_conf in rule.alternatives
            ]
            return SymptomMatch(
                app=rule.app,
                goal=rule.goal,
                confidence=rule.confidence,
                interpretations=interps,
                understood_text=_pick_lang(rule.understood, language),
            )
    return None
