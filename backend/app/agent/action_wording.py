"""What Saarthi says during "Do it for me": one short sentence per step, and confirm questions that
name exactly what will happen.

Confirm questions are built from the user's own request and from what is on the screen, never from
the model's words: the user is agreeing to what the button will really do.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.agent.action_schemas import ConfirmDetails
from app.agent.schemas import Element, ScreenSnapshot

_HEADER_BOTTOM = 0.14  # app bars end above this fraction of the screen

_APP_NAMES = {
    "com.whatsapp": "WhatsApp",
    "com.whatsapp.w4b": "WhatsApp Business",
    "com.google.android.youtube": "YouTube",
    "com.google.android.apps.youtube.music": "YouTube Music",
    "com.instagram.android": "Instagram",
    "com.spotify.music": "Spotify",
    "org.telegram.messenger": "Telegram",
    "com.google.android.apps.messaging": "Messages",
    "com.samsung.android.messaging": "Messages",
    "com.google.android.apps.maps": "Google Maps",
    "com.android.chrome": "Chrome",
    "com.android.vending": "Play Store",
    "com.google.android.calculator": "Calculator",
}

_SETTINGS = {"en": "Settings", "ta": "அமைப்புகள்", "hi": "सेटिंग्स", "kn": "ಸೆಟ್ಟಿಂಗ್‌ಗಳು",
             "te": "సెట్టింగ్‌లు", "ml": "ക്രമീകരണങ്ങൾ"}

_TEXT: dict[str, dict[str, str]] = {
    "open": {
        "en": "Opening {x}.", "ta": "{x} திறக்கிறேன்.", "ta_mixed": "{x} open panren.",
        "hi": "{x} खोल रहा हूँ।", "kn": "{x} ತೆರೆಯುತ್ತಿದ್ದೇನೆ.", "te": "{x} తెరుస్తున్నాను.",
        "ml": "{x} തുറക്കുന്നു.",
    },
    "open_calendar": {
        "en": "Opening your calendar.", "ta": "உங்கள் காலண்டரைத் திறக்கிறேன்.",
        "ta_mixed": "Unga calendar open panren.", "hi": "आपका कैलेंडर खोल रहा हूँ।",
        "kn": "ನಿಮ್ಮ ಕ್ಯಾಲೆಂಡರ್ ತೆರೆಯುತ್ತಿದ್ದೇನೆ.", "te": "మీ క్యాలెండర్ తెరుస్తున్నాను.",
        "ml": "നിങ്ങളുടെ കലണ്ടർ തുറക്കുന്നു.",
    },
    "set_timer": {
        "en": "Setting the timer.", "ta": "டைமரை வைக்கிறேன்.", "ta_mixed": "Timer vekkiren.",
        "hi": "टाइमर लगा रहा हूँ।", "kn": "ಟೈಮರ್ ಇಡುತ್ತಿದ್ದೇನೆ.", "te": "టైమర్ పెడుతున్నాను.",
        "ml": "ടൈമർ വെക്കുന്നു.",
    },
    # NEEDS NATIVE REVIEW: kn, te, ml of set_alarm, search, turn_on and turn_off.
    "set_alarm": {
        "en": "Setting the alarm.", "ta": "அலாரம் வைக்கிறேன்.", "ta_mixed": "Alarm vekkiren.",
        "hi": "अलार्म लगा रहा हूँ।", "kn": "ಅಲಾರಂ ಇಡುತ್ತಿದ್ದೇನೆ.", "te": "అలారం పెడుతున్నాను.",
        "ml": "അലാറം വെക്കുന്നു.",
    },
    "search": {
        "en": "Searching in {x}.", "ta": "{x}-ல் தேடுகிறேன்.", "ta_mixed": "{x}-la thedren.",
        "hi": "{x} में ढूँढ रहा हूँ।", "kn": "{x} ನಲ್ಲಿ ಹುಡುಕುತ್ತಿದ್ದೇನೆ.",
        "te": "{x}లో వెతుకుతున్నాను.", "ml": "{x}-ൽ തിരയുന്നു.",
    },
    "turn_on": {
        "en": "Turning on {x}.", "ta": "{x} ஆன் செய்கிறேன்.", "ta_mixed": "{x} on panren.",
        "hi": "{x} चालू कर रहा हूँ।", "kn": "{x} ಆನ್ ಮಾಡುತ್ತಿದ್ದೇನೆ.",
        "te": "{x} ఆన్ చేస్తున్నాను.", "ml": "{x} ഓണാക്കുന്നു.",
    },
    "turn_off": {
        "en": "Turning off {x}.", "ta": "{x} ஆஃப் செய்கிறேன்.", "ta_mixed": "{x} off panren.",
        "hi": "{x} बंद कर रहा हूँ।", "kn": "{x} ಆಫ್ ಮಾಡುತ್ತಿದ್ದೇನೆ.",
        "te": "{x} ఆఫ్ చేస్తున్నాను.", "ml": "{x} ഓഫാക്കുന്നു.",
    },
    "tap": {
        "en": "Pressing {x}.", "ta": "{x} அழுத்துகிறேன்.", "ta_mixed": "{x} press panren.",
        "hi": "{x} दबा रहा हूँ।", "kn": "{x} ಒತ್ತುತ್ತಿದ್ದೇನೆ.", "te": "{x} నొక్కుతున్నాను.",
        "ml": "{x} അമർത്തുന്നു.",
    },
    "finding": {
        "en": "Looking for {x}.", "ta": "{x} தேடுகிறேன்.", "ta_mixed": "{x} thedren.",
        "hi": "{x} को ढूँढ रहा हूँ।", "kn": "{x} ಹುಡುಕುತ್ತಿದ್ದೇನೆ.", "te": "{x} కోసం వెతుకుతున్నాను.",
        "ml": "{x} തിരയുന്നു.",
    },
    "finding_self": {
        "en": "Looking for your own chat.", "ta": "உங்கள் சொந்த சாட்டைத் தேடுகிறேன்.",
        "ta_mixed": "Unga own chat thedren.", "hi": "आपकी अपनी चैट ढूँढ रहा हूँ।",
        "kn": "ನಿಮ್ಮ ಸ್ವಂತ ಚಾಟ್ ಹುಡುಕುತ್ತಿದ್ದೇನೆ.", "te": "మీ సొంత చాట్ వెతుకుతున్నాను.",
        "ml": "നിങ്ങളുടെ സ്വന്തം ചാറ്റ് തിരയുന്നു.",
    },
    "choosing": {
        "en": "Choosing {x}.", "ta": "{x} தேர்வு செய்கிறேன்.", "ta_mixed": "{x} select panren.",
        "hi": "{x} को चुन रहा हूँ।", "kn": "{x} ಆಯ್ಕೆ ಮಾಡುತ್ತಿದ್ದೇನೆ.", "te": "{x} ఎంచుకుంటున్నాను.",
        "ml": "{x} തിരഞ്ഞെടുക്കുന്നു.",
    },
    "own_chat": {
        "en": "your own chat", "ta": "உங்கள் சொந்த சாட்", "ta_mixed": "unga own chat",
        "hi": "आपकी अपनी चैट", "kn": "ನಿಮ್ಮ ಸ್ವಂತ ಚಾಟ್", "te": "మీ సొంత చాట్",
        "ml": "നിങ്ങളുടെ സ്വന്തം ചാറ്റ്",
    },
    "which_person": {
        "en": "There is more than one {x}. Please tap the right one yourself.",
        "ta": "{x} என்று பலர் இருக்கிறார்கள். சரியானவரை நீங்களே தொடுங்கள்.",
        "ta_mixed": "{x}-nu niraiya per irukkaanga. Sariyaanavara neengale thodunga.",
        "hi": "{x} नाम के एक से ज़्यादा लोग हैं। सही नाम आप ख़ुद दबाएँ।",
        "kn": "{x} ಹೆಸರಿನವರು ಹಲವರಿದ್ದಾರೆ. ಸರಿಯಾದವರನ್ನು ನೀವೇ ಒತ್ತಿ.",
        "te": "{x} పేరుతో ఒకరి కంటే ఎక్కువ ఉన్నారు. సరైన వారిని మీరే నొక్కండి.",
        "ml": "{x} എന്ന പേരിൽ ഒന്നിലധികം പേരുണ്ട്. ശരിയായ ആളെ നിങ്ങൾ തന്നെ അമർത്തൂ.",
    },
    "no_person": {
        "en": "I could not find {x}. Please say the name as it is saved in WhatsApp.",
        "ta": "{x} கிடைக்கவில்லை. WhatsApp-ல் உள்ள பெயரைச் சொல்லுங்கள்.",
        "ta_mixed": "{x} kidaikkala. WhatsApp-la irukkura pera sollunga.",
        "hi": "{x} नहीं मिला। WhatsApp में जो नाम है, वही बोलें।",
        "kn": "{x} ಸಿಗಲಿಲ್ಲ. WhatsApp ನಲ್ಲಿ ಇರುವ ಹೆಸರನ್ನೇ ಹೇಳಿ.",
        "te": "{x} దొరకలేదు. WhatsApp లో ఉన్న పేరే చెప్పండి.",
        "ml": "{x} കണ്ടെത്തിയില്ല. WhatsApp-ൽ ഉള്ള പേര് തന്നെ പറയൂ.",
    },
    # NEEDS NATIVE REVIEW: no_contact and ready_to_call.
    "no_contact": {
        "en": "I could not find {x} in your contacts.", "ta": "உங்கள் தொடர்புகளில் {x} கிடைக்கவில்லை.",
        "ta_mixed": "Unga contacts-la {x} kidaikkala.", "hi": "आपके कॉन्टैक्ट्स में {x} नहीं मिला।",
        "kn": "ನಿಮ್ಮ ಸಂಪರ್ಕಗಳಲ್ಲಿ {x} ಸಿಗಲಿಲ್ಲ.", "te": "మీ కాంటాక్ట్స్‌లో {x} దొరకలేదు.",
        "ml": "നിങ്ങളുടെ കോൺടാക്റ്റുകളിൽ {x} കണ്ടെത്തിയില്ല.",
    },
    "ready_to_call": {
        "en": "I found {x}. Press the green Call button to call.",
        "ta": "{x} கிடைத்தது. அழைக்க பச்சை Call பட்டனை அழுத்துங்கள்.",
        "ta_mixed": "{x} kidaichaachu. Call panna pachai Call button-a azhuthunga.",
        "hi": "{x} मिल गया। कॉल करने के लिए हरा Call बटन दबाएँ।",
        "kn": "{x} ಸಿಕ್ಕಿದೆ. ಕರೆ ಮಾಡಲು ಹಸಿರು Call ಬಟನ್ ಒತ್ತಿ.",
        "te": "{x} దొరికింది. కాల్ చేయడానికి ఆకుపచ్చ Call బటన్ నొక్కండి.",
        "ml": "{x} കണ്ടെത്തി. വിളിക്കാൻ പച്ച Call ബട്ടൺ അമർത്തൂ.",
    },
    "wrong_person": {
        "en": "Someone other than {x} is selected, so I stopped. Nothing was sent.",
        "ta": "{x} தவிர வேறு ஒருவர் தேர்வாகியுள்ளார். அதனால் நிறுத்திவிட்டேன். எதுவும் அனுப்பவில்லை.",
        "ta_mixed": "{x} illaama vera oruthar select aagirukkaanga. Niruthitten. Edhuvum anuppala.",
        "hi": "{x} के अलावा कोई और चुना हुआ है, इसलिए मैं रुक गया। कुछ भी नहीं भेजा गया।",
        "kn": "{x} ಅಲ್ಲದೆ ಬೇರೆಯವರು ಆಯ್ಕೆಯಾಗಿದ್ದಾರೆ. ಹಾಗಾಗಿ ನಿಲ್ಲಿಸಿದೆ. ಏನೂ ಕಳುಹಿಸಿಲ್ಲ.",
        "te": "{x} కాకుండా వేరొకరు ఎంపికయ్యారు. అందుకే ఆపేశాను. ఏమీ పంపలేదు.",
        "ml": "{x} അല്ലാതെ മറ്റൊരാൾ തിരഞ്ഞെടുക്കപ്പെട്ടു. അതിനാൽ നിർത്തി. ഒന്നും അയച്ചിട്ടില്ല.",
    },
    "sent": {
        "en": "Done. Your message is sent.", "ta": "முடிந்தது. உங்கள் செய்தி அனுப்பப்பட்டது.",
        "ta_mixed": "Mudinjidhu. Unga message anuppiyaachu.", "hi": "हो गया। आपका संदेश भेज दिया।",
        "kn": "ಆಯಿತು. ನಿಮ್ಮ ಸಂದೇಶ ಕಳುಹಿಸಲಾಗಿದೆ.", "te": "అయిపోయింది. మీ సందేశం పంపాను.",
        "ml": "കഴിഞ്ഞു. നിങ്ങളുടെ സന്ദേശം അയച്ചു.",
    },
    "ask_save": {
        "en": "Save “{x}” on {d}?", "ta": "“{x}” - {d}. சேமிக்கட்டுமா?",
        "ta_mixed": "“{x}” - {d}. Save pannattuma?", "hi": "“{x}” - {d}। सेव करूँ?",
        "kn": "“{x}” - {d}. ಉಳಿಸಲೇ?", "te": "“{x}” - {d}. సేవ్ చేయనా?",
        "ml": "“{x}” - {d}. സേവ് ചെയ്യട്ടെ?",
    },
    "ask_send_to": {
        "en": "Send “{x}” to {w} on {a}?", "ta": "{a}-ல் {w}-க்கு “{x}” அனுப்பட்டுமா?",
        "ta_mixed": "{a}-la {w}-kku “{x}” anuppattuma?", "hi": "{a} पर {w} को “{x}” भेजूँ?",
        "kn": "{a} ನಲ್ಲಿ {w} ಅವರಿಗೆ “{x}” ಕಳುಹಿಸಲೇ?", "te": "{a}లో {w}కి “{x}” పంపనా?",
        "ml": "{a}-ൽ {w}-ന് “{x}” അയക്കട്ടെ?",
    },
    "ask_send": {
        "en": "Send this message to {w}?", "ta": "இந்தச் செய்தியை {w}-க்கு அனுப்பட்டுமா?",
        "ta_mixed": "Indha message-a {w}-kku anuppattuma?", "hi": "यह संदेश {w} को भेजूँ?",
        "kn": "ಈ ಸಂದೇಶವನ್ನು {w} ಅವರಿಗೆ ಕಳುಹಿಸಲೇ?", "te": "ఈ సందేశం {w}కి పంపనా?",
        "ml": "ഈ സന്ദേശം {w}-ന് അയക്കട്ടെ?",
    },
    "ask_press": {
        "en": "Shall I press “{x}”?", "ta": "“{x}” அழுத்தட்டுமா?",
        "ta_mixed": "“{x}” press pannattuma?", "hi": "क्या मैं “{x}” दबाऊँ?",
        "kn": "“{x}” ಒತ್ತಲೇ?", "te": "“{x}” నొక్కనా?", "ml": "“{x}” അമർത്തട്ടെ?",
    },
}

_MONTHS: dict[str, tuple[str, ...]] = {
    "en": ("January", "February", "March", "April", "May", "June", "July", "August",
           "September", "October", "November", "December"),
    "ta": ("ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்",
           "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"),
    "hi": ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त",
           "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"),
    "kn": ("ಜನವರಿ", "ಫೆಬ್ರವರಿ", "ಮಾರ್ಚ್", "ಏಪ್ರಿಲ್", "ಮೇ", "ಜೂನ್", "ಜುಲೈ", "ಆಗಸ್ಟ್",
           "ಸೆಪ್ಟೆಂಬರ್", "ಅಕ್ಟೋಬರ್", "ನವೆಂಬರ್", "ಡಿಸೆಂಬರ್"),
    "te": ("జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు",
           "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"),
    "ml": ("ജനുവരി", "ഫെബ്രുവരി", "മാർച്ച്", "ഏപ്രിൽ", "മേയ്", "ജൂൺ", "ജൂലൈ", "ഓഗസ്റ്റ്",
           "സെപ്റ്റംബർ", "ഒക്ടോബർ", "നവംബർ", "ഡിസംബർ"),
}

_MAX_BODY = 300  # shown on the card, where it can scroll
_SPOKEN_BODY = 60  # longer messages are cut when read aloud

_SEND_LABELS = ("send", "அனுப்பு", "भेजें", "भेजो", "ಕಳುಹಿಸಿ", "పంపు", "పంపండి", "അയയ്ക്കുക")


def _say(code: str, language: str, **values: str) -> str:
    table = _TEXT[code]
    return (table.get(language) or table["en"]).format(**values)


def messaging_sentence(code: str, language: str, who: str, *, to_self: bool) -> str:
    """Progress lines and questions of the WhatsApp recipe."""
    if to_self:
        if code == "finding":
            return _say("finding_self", language)
        who = _say("own_chat", language)
    return _say(code, language, x=who)


def app_name(package: str | None) -> str | None:
    return _APP_NAMES.get(package or "")


def open_sentence(name: str, language: str) -> str:
    return _say("open", language, x=name)


def setting_sentence(name: str, direction: str, language: str) -> str:
    return _say("turn_off" if direction == "off" else "turn_on", language, x=name)


def step_sentence(step: dict[str, Any], language: str) -> str | None:
    """One short sentence for a step that no model described, or None when there is none."""
    action = step.get("action")
    if action == "open_app":
        package = str(step.get("package") or "")
        name = _APP_NAMES.get(package) or str(step.get("label") or "")[:40]
        if package == "com.android.settings":
            name = _SETTINGS.get(language, _SETTINGS["en"])
        return _say("open", language, x=name) if name else None
    if action == "open_intent":
        intent = step.get("intent") or {}
        kind = intent.get("kind")
        if kind == "OPEN_CALENDAR_EVENT":
            return _say("open_calendar", language)
        if kind == "SET_TIMER":
            return _say("set_timer", language)
        if kind == "SET_ALARM":
            return _say("set_alarm", language)
        if kind == "SET_TORCH":
            return setting_sentence("Torch", "on" if intent.get("on") else "off", language)
        if kind == "DIAL":
            return _say("open", language, x="Phone")
        if kind == "SEARCH":
            return _say("search", language, x=app_name(intent.get("package")) or "")
        if kind == "WRITE_EMAIL":
            return _say("open", language, x="Email")
        if kind == "SEND_TEXT":
            return _say("open", language, x="WhatsApp")
        return _say("open", language, x=_SETTINGS.get(language, _SETTINGS["en"]))
    if action == "tap" and step.get("label"):
        return _say("tap", language, x=str(step["label"])[:40])
    return None


def when_text(spec: dict[str, Any], language: str) -> str:
    """"14 March 2027, 9 am" for a calendar spec, in the user's language where we have it."""
    day = date.fromisoformat(str(spec["date"]))
    months = _MONTHS.get(language, _MONTHS["en"])
    text = f"{day.day} {months[day.month - 1]} {day.year}"
    raw = spec.get("time")
    if not raw:
        return text
    hour, minute = (int(x) for x in str(raw).split(":")[:2])
    if language not in ("en", "ta_mixed"):
        return f"{text}, {hour:02d}:{minute:02d}"
    clock = f"{hour % 12 or 12}" + (f":{minute:02d}" if minute else "")
    return f"{text}, {clock} {'am' if hour < 12 else 'pm'}"


def _typed_message(snap: ScreenSnapshot, handed: str | None) -> str | None:
    """The message in the box. The phone masks it, so the text we opened the list with is used."""
    fields = [e for e in snap.elements if e.role.value == "edit_text" and (e.text or "").strip()
              and e.bounds_norm[3] > _HEADER_BOTTOM]  # not a search box in the app bar
    if len(fields) != 1:
        return None
    text = (fields[0].text or "").strip()
    if handed and text == "[chat_row]":
        return handed
    return None if "[" in text or "***" in text else text


def _chat_name(snap: ScreenSnapshot, opened: list[str]) -> str | None:
    """Who the message goes to, read from the screen itself: the person picked, else the title."""
    shown = {(e.text or "").strip().lower(): (e.text or "").strip()
             for e in snap.elements if e.role.value != "edit_text"}
    for label in reversed(opened):
        if label and label != "Search" and label.lower() in shown:
            return shown[label.lower()]
    header: list[Element] = [
        e for e in snap.elements if (e.text or "").strip() and e.bounds_norm[3] <= _HEADER_BOTTOM
        and e.role.value != "edit_text"
    ]
    return (header[0].text or "").strip()[:40] if header else None


def confirm_details(
    step: dict[str, Any],
    snap: ScreenSnapshot | None,
    language: str,
    *,
    calendar: dict[str, Any] | None = None,
    opened: list[str] | None = None,
    handed: str | None = None,
) -> ConfirmDetails:
    """What will happen, part by part, for the card on the phone."""
    label = str(step.get("label") or "").strip()
    if calendar and calendar.get("date"):
        return ConfirmDetails(
            kind="save",
            body=str(calendar.get("title") or label)[:_MAX_BODY],
            when=when_text(calendar, language),
        )
    if snap is not None and any(label.lower() == s for s in _SEND_LABELS):
        who = _chat_name(snap, opened or [])
        if who == "(You)":
            who = _say("own_chat", language)
        if who:
            message = _typed_message(snap, handed)
            return ConfirmDetails(
                kind="send",
                app=_APP_NAMES.get(snap.package),
                to=who,
                body=message[:_MAX_BODY] if message else None,
            )
    return ConfirmDetails(kind="press", body=label or None)


def confirm_question(details: ConfirmDetails, language: str) -> str:
    """The question read aloud: the same facts as the card, in one sentence."""
    body = details.body or ""
    if details.kind == "save" and details.when:
        return _say("ask_save", language, x=body, d=details.when)
    if details.kind == "send" and details.to:
        if body and details.app:
            return _say("ask_send_to", language, x=body[:_SPOKEN_BODY], w=details.to, a=details.app)
        return _say("ask_send", language, w=details.to)
    return _say("ask_press", language, x=body or "?")
