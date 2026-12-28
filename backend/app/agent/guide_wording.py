"""What Saarthi says when guide mode runs on action mode's loop: the user does every step.

"Tap Bluetooth", never "Pressing Bluetooth" or "Turning on Bluetooth". The sentences are made from
the step and from what is on the screen, never from the model's own words.
"""
from __future__ import annotations

import re
from typing import Any

from app.agent.action_settings import switch_name
from app.agent.action_wording import app_name, open_sentence, step_sentence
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
    "slider_up": {
        "en": "Slide {x} to the right.", "ta": "{x} பட்டையை வலது பக்கம் நகர்த்துங்கள்.",
        "ta_mixed": "{x} slider-a right side thallunga.", "hi": "{x} को दाईं ओर सरकाएँ।",
        "kn": "{x} ಅನ್ನು ಬಲಕ್ಕೆ ಸರಿಸಿ.", "te": "{x} ను కుడి వైపుకు జరపండి.",
        "ml": "{x} വലത്തോട്ട് നീക്കൂ.",
    },
    "slider_down": {
        "en": "Slide {x} to the left.", "ta": "{x} பட்டையை இடது பக்கம் நகர்த்துங்கள்.",
        "ta_mixed": "{x} slider-a left side thallunga.", "hi": "{x} को बाईं ओर सरकाएँ।",
        "kn": "{x} ಅನ್ನು ಎಡಕ್ಕೆ ಸರಿಸಿ.", "te": "{x} ను ఎడమ వైపుకు జరపండి.",
        "ml": "{x} ഇടത്തോട്ട് നീക്കൂ.",
    },
    "torch": {
        "en": "Swipe down from the top right corner of the screen. Then tap Torch.",
        "ta": "திரையின் மேல் வலது மூலையிலிருந்து கீழே இழுங்கள். பிறகு டார்ச்சைத் தொடுங்கள்.",
        "ta_mixed": "Screen-oda mela right corner-la irundhu keezha izhunga. "
                    "Apram Torch-a thodunga.",
        "hi": "स्क्रीन के ऊपर दाएँ कोने से नीचे स्वाइप करें। फिर टॉर्च पर टैप करें।",
        "kn": "ಪರದೆಯ ಮೇಲಿನ ಬಲ ಮೂಲೆಯಿಂದ ಕೆಳಗೆ ಎಳೆಯಿರಿ. ನಂತರ ಟಾರ್ಚ್ ಒತ್ತಿ.",
        "te": "స్క్రీన్ పై కుడి మూల నుండి కిందకు లాగండి. తర్వాత టార్చ్ నొక్కండి.",
        "ml": "സ്ക്രീനിന്റെ മുകളിൽ വലത് മൂലയിൽ നിന്ന് താഴേക്ക് വലിക്കൂ. പിന്നെ ടോർച്ച് അമർത്തൂ.",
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
    "warn_marked": {
        "en": "Please check everything first. If it is right, tap the marked button yourself.",
        "ta": "முதலில் எல்லாவற்றையும் சரிபாருங்கள். சரியாக இருந்தால் குறியிட்ட பட்டனை நீங்களே தொடுங்கள்.",
        "ta_mixed": "Mudhalla ellaam check pannunga. Sariyaa irundha mark panna button-a neengale "
                    "thodunga.",
        "hi": "पहले सब कुछ जाँच लें। सही हो तो निशान वाला बटन ख़ुद दबाएँ।",
        "kn": "ಮೊದಲು ಎಲ್ಲವನ್ನೂ ಪರಿಶೀಲಿಸಿ. ಸರಿಯಿದ್ದರೆ ಗುರುತು ಮಾಡಿದ ಬಟನ್ ನೀವೇ ಒತ್ತಿ.",
        "te": "ముందు అన్నీ సరిచూసుకోండి. సరిగ్గా ఉంటే గుర్తు పెట్టిన బటన్ మీరే నొక్కండి.",
        "ml": "ആദ്യം എല്ലാം പരിശോധിക്കൂ. ശരിയാണെങ്കിൽ അടയാളപ്പെടുത്തിയ ബട്ടൺ നിങ്ങൾ തന്നെ അമർത്തൂ.",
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
    "choose_video": {
        "en": "Here are the videos. Tap the one you want to see.",
        "ta": "வீடியோக்கள் இதோ. நீங்கள் பார்க்க விரும்புவதைத் தொடுங்கள்.",
        "ta_mixed": "Videos idho. Neenga paaka virumbaradha thodunga.",
        "hi": "ये रहे वीडियो। जो देखना हो उस पर टैप करें।",
        "kn": "ವೀಡಿಯೊಗಳು ಇಲ್ಲಿವೆ. ನೀವು ನೋಡಬೇಕಾದುದನ್ನು ಒತ್ತಿ.",
        "te": "వీడియోలు ఇవిగో. మీరు చూడాలనుకున్నది నొక్కండి.",
        "ml": "വീഡിയോകൾ ഇതാ. കാണേണ്ടത് അമർത്തൂ.",
    },
    "app_not_installed": {
        "en": "Okay. {x} is not on this phone, so I stopped here.",
        "ta": "சரி. {x} இந்த ஃபோனில் இல்லை, அதனால் இங்கே நிறுத்திவிட்டேன்.",
        "ta_mixed": "Sari. {x} indha phone-la illa, adhanaala inga niruthitten.",
        "hi": "ठीक है। {x} इस फ़ोन में नहीं है, इसलिए मैं यहीं रुक गया।",
        "kn": "ಸರಿ. {x} ಈ ಫೋನ್‌ನಲ್ಲಿ ಇಲ್ಲ, ಆದ್ದರಿಂದ ಇಲ್ಲಿಗೆ ನಿಲ್ಲಿಸಿದೆ.",
        "te": "సరే. {x} ఈ ఫోన్‌లో లేదు, అందుకే ఇక్కడ ఆపాను.",
        "ml": "ശരി. {x} ഈ ഫോണിൽ ഇല്ല, അതിനാൽ ഇവിടെ നിർത്തി.",
    },
    "app_store_page": {
        "en": "This is the page for {x}. Install it only if you want it.",
        "ta": "இது {x} பக்கம். உங்களுக்கு வேண்டுமானால் மட்டும் இன்ஸ்டால் செய்யுங்கள்.",
        "ta_mixed": "Idhu {x} page. Ungalukku venumna mattum install pannunga.",
        "hi": "यह {x} का पेज है। चाहिए तभी इंस्टॉल करें।",
        "kn": "ಇದು {x} ಪುಟ. ನಿಮಗೆ ಬೇಕಿದ್ದರೆ ಮಾತ್ರ ಇನ್‌ಸ್ಟಾಲ್ ಮಾಡಿ.",
        "te": "ఇది {x} పేజీ. మీకు కావాలంటేనే ఇన్‌స్టాల్ చేయండి.",
        "ml": "ഇത് {x} പേജാണ്. വേണമെങ്കിൽ മാത്രം ഇൻസ്റ്റാൾ ചെയ്യൂ.",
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
    "com.google.android.apps.photos": "Photos",
    "com.google.android.apps.nbu.files": "Files",
    "com.google.android.keep": "Notes",
    "com.samsung.android.app.notes": "Samsung Notes",
    "com.android.camera2": "Camera",
}


def guide_app_name(package: str | None) -> str | None:
    """What the user is told the app is called, when the phone has no name for it."""
    return _APPS.get(package or "") or app_name(package)


def say(code: str, language: str, **values: str) -> str:
    table = TEXT[code]
    return (table.get(language) or table["en"]).format(**values)


def _text(el: Element) -> str:
    return (el.text or el.desc or "").strip()


def short_title(title: str) -> str:
    """A video's title as it is said aloud: its first part, cut between words."""
    first = title.split(" | ")[0].strip()
    if len(first) <= _MAX_LABEL:
        return first
    return first[:_MAX_LABEL + 1].rsplit(" ", 1)[0].rstrip(" ,:-")


# "Double tap to open search page" is said by screen readers: the user reads "Search" there.
_READER_WORDS = re.compile(r"^(?:double[- ]?tap|click) to (?=\w)", re.IGNORECASE)
# "Scooty ride. Estimated fare ₹97 in 3 mins": the first sentence is the name.
_MORE_SENTENCES = re.compile(r"(?<=\w{4})\.\s+\S.*$", re.DOTALL)
_HINT = re.compile(r"(?:type to |open )search\b|search\s*['\"‘“]|try\s*['\"‘“]|search (?:for|in|here|by|restaurants?|products?|dishes)\b")
# NEEDS NATIVE REVIEW: every one except English.
_SEARCH_BOX = {
    "en": "the search box", "ta": "தேடல் பெட்டி", "ta_mixed": "search box",
    "hi": "खोज बॉक्स", "kn": "ಹುಡುಕಾಟ ಬಾಕ್ಸ್", "te": "సెర్చ్ బాక్స్",
    "ml": "സെർച്ച് ബോക്സ്",
}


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
    name = _READER_WORDS.sub("", named if named in texts or not texts else texts[0])
    name = _MORE_SENTENCES.sub("", name)
    return short_title(name[:1].upper() + name[1:])


_SAYS_SEARCH = re.compile(r"\bsearch\b|தேட|खोज|सर्च", re.IGNORECASE)
_WIDE, _FLAT = 0.4, 0.08  # the shape of a search box, as shares of the screen


def _is_search_hint(name: str, step: dict[str, Any], snap: ScreenSnapshot | None, reason: str) -> bool:
    """"Try 'Pizza'", "Search for dishes", or Flipkart's "shoes" that the model calls the search bar:
    a hint that changes, not the name of a button."""
    if _HINT.match(name.lower()):
        return True
    el = next((e for e in snap.elements if e.id == step.get("element_id")), None) if snap else None
    if el is None:
        return False
    if el.role.value == "edit_text" and "search" in name.lower():
        return True
    left, top, right, bottom = el.bounds_norm
    return (_SAYS_SEARCH.search(reason) is not None and not el.in_list
            and right - left >= _WIDE and bottom - top <= _FLAT)


def _is_nameless_icon(step: dict[str, Any], snap: ScreenSnapshot | None) -> bool:
    """The step's label is what the icon is taken for, and is not written on it."""
    el = next((e for e in snap.elements if e.id == step.get("element_id")), None) if snap else None
    return (el is not None and bool(step.get("label"))
            and el.role.value not in ("edit_text", "switch", "checkbox", "radio")
            and not any(_text(e) for e in snap.elements  # type: ignore[union-attr]
                        if el.id in (e.id, e.clickable_ancestor_id)))


def guide_sentence(step: dict[str, Any], snap: ScreenSnapshot | None, language: str,
                   reason: str = "") -> str:
    """One short instruction for the step the user is about to do. [reason] is the model's own line."""
    action = str(step.get("action"))
    if action == "type_text":
        return say("type", language, x=str(step.get("text") or ""))
    if action in ("scroll_down", "scroll_up", "back", "home", "wait"):
        return say(action, language)
    if action in ("slider_up", "slider_down"):
        return say(action, language, x=str(step.get("label") or shown_name(step, snap)))
    if (step.get("intent") or {}).get("kind") == "WAIT_TORCH":
        return say("torch", language)
    if action in ("open_app", "open_intent"):
        app = _APPS.get(str(step.get("package") or ""))
        if app is not None:
            return open_sentence(app, language)
        return step_sentence(step, language) or say("wait", language)
    if step.get("point_norm"):
        return say("warn_marked", language)
    name = shown_name(step, snap)
    if _is_nameless_icon(step, snap):
        return say("tap_marked", language)  # there is no word to read on it
    if name.lower() in _BACK_ARROWS:
        return say("back", language)
    if not name:
        return say("tap_marked", language)
    if action == "tap" and _is_search_hint(name, step, snap, reason):
        return say("tap", language, x=_SEARCH_BOX.get(language, _SEARCH_BOX["en"]))
    return say("hold" if action == "long_press" else "tap", language, x=name.rstrip("?!. "))


def guide_warning(step: dict[str, Any], snap: ScreenSnapshot | None, language: str) -> str:
    """For Send, Save, Delete and the like: the user presses it herself, after checking."""
    name = shown_name(step, snap)
    return say("warn", language, x=name) if name else say("warn_marked", language)
