"""Localized user-utterance expansion (EN, TA, HI, KN, TE, ML and romanized code-mix).

Strictly expands user query phrasing in NavDestination / synthetic_utterances_json
for retrieval training & recall. Never translates or modifies NavEdge UI labels,
and strictly holds out original seed utterances to guarantee zero train/eval leakage.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import NavDestinationRow
from app.nav.ingest import detect_pii_reason
from app.nav.seed_importer import DEFAULT_SEED_PATH, load_kb_seed
from app.nav.seed_schema import SeedTask, is_runtime_placeholder

BUCKETS: tuple[str, ...] = (
    "en",
    "ta",
    "hi",
    "kn",
    "te",
    "ml",
    "tanglish",
    "hinglish",
    "kanglish",
    "tenglish",
    "manglish",
)

# Curated domain concept stems (user phrasing only, never UI control labels) per task id.
# Deliberately uses varied phrasing so held-out seed utterances remain unseen test queries.
_TASK_CONCEPTS: dict[str, dict[str, list[str]]] = {
    "sys.font_size": {
        "en": [
            "bigger font",
            "phone text size",
            "enlarge system letters",
            "readable words",
            "large font setting",
        ],
        "ta": ["எழுத்து பெரிதாக்க", "போன் எழுத்து சைஸ்", "எழுத்துக்களை பெரிதுபடுத்த", "படிக்க எளிதாக எழுத்து"],
        "hi": ["फ़ॉन्ट का आकार", "फोन के अक्षर बड़ा", "लिखावट बड़ी", "टेक्स्ट साइज बड़ा"],
        "tanglish": [
            "phone letters perusa",
            "ezhuthu size change",
            "words perusa theriya",
            "font zoom",
        ],
        "hinglish": [
            "phone font size badhana",
            "akshar bade karna",
            "text size change",
            "bada dikhna",
        ],
        "kn": [
            "ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಲು",
            "ಫೋನ್ ಅಕ್ಷರದ ಸೈಜ್",
            "ಅಕ್ಷರಗಳನ್ನು ದೊಡ್ಡದಾಗಿಸಲು",
            "ಓದಲು ಸುಲಭವಾದ ಅಕ್ಷರ",
        ],
        "te": [
            "అక్షరాలు పెద్దవి చేయడం",
            "ఫోన్ అక్షరాల సైజు",
            "అక్షరాలను పెద్దగా చేయడం",
            "చదవడానికి సులభమైన అక్షరాలు",
        ],
        "ml": [
            "അക്ഷരം വലുതാക്കാൻ",
            "ഫോണിലെ അക്ഷര വലിപ്പം",
            "അക്ഷരങ്ങൾ വലുതാക്കാൻ",
            "വായിക്കാൻ എളുപ്പമുള്ള അക്ഷരം",
        ],
        "kanglish": [
            "phone akshara dodda",
            "font size jaasti",
            "words dodda kaanbeku",
            "font zoom",
        ],
        "tenglish": [
            "phone aksharalu pedda",
            "font size penchu",
            "words pedda ga kanipinchali",
            "font zoom",
        ],
        "manglish": [
            "phone aksharam valuthakkan",
            "font size koottan",
            "words valuthayi kaananam",
            "font zoom",
        ],
    },
    "sys.display_size": {
        "en": [
            "screen zoom",
            "larger display icons",
            "scale screen up",
            "bigger UI buttons",
            "enlarge whole display",
        ],
        "ta": ["திரை அளவு", "ஐகான்களை பெரிதாக்க", "ஸ்கிரீன் ஜூம்", "பட்டன் சைஸ் பெரிதாக்க"],
        "hi": ["स्क्रीन ज़ूम", "आइकन बड़े", "डिस्प्ले साइज", "बटन बड़े दिखाओ"],
        "tanglish": [
            "icons perusa panna",
            "display zoom pannu",
            "screen items big",
            "button size perusa",
        ],
        "hinglish": [
            "screen zoom badhana",
            "icons bade dikhe",
            "display size bada",
            "sab kuch bada",
        ],
        "kn": ["ಸ್ಕ್ರೀನ್ ಗಾತ್ರ", "ಐಕಾನ್ ದೊಡ್ಡದು ಮಾಡಲು", "ಸ್ಕ್ರೀನ್ ಜೂಮ್", "ಬಟನ್ ಸೈಜ್ ದೊಡ್ಡದು"],
        "te": ["స్క్రీన్ సైజు", "ఐకాన్లు పెద్దవి చేయడం", "స్క్రీన్ జూమ్", "బటన్ సైజు పెంచడం"],
        "ml": ["സ്ക്രീൻ വലിപ്പം", "ഐക്കണുകൾ വലുതാക്കാൻ", "സ്ക്രീൻ സൂം", "ബട്ടൺ സൈസ് കൂട്ടാൻ"],
        "kanglish": [
            "icons dodda maadodu",
            "display zoom maadi",
            "screen items dodda",
            "button size dodda",
        ],
        "tenglish": [
            "icons pedda cheyyadam",
            "display zoom cheyyi",
            "screen items pedda",
            "button size pedda",
        ],
        "manglish": [
            "icons valuthakkan",
            "display zoom cheyyan",
            "screen items valuthu",
            "button size valuthu",
        ],
    },
    "sys.bluetooth_on": {
        "en": [
            "enable bluetooth",
            "pair wireless headset",
            "switch bluetooth on",
            "bluetooth settings",
            "connect speaker",
        ],
        "ta": ["ப்ளூடூத் இயக்க", "ஹெட்செட் இணைக்க", "ப்ளூடூத் செட்டிங்ஸ்", "ஸ்பீக்கர் கனெக்ட்"],
        "hi": ["ब्लूटूथ ऑन", "ईयरफोन जोड़ना", "ब्लूटूथ सेटिंग", "हेडफोन कनेक्ट"],
        "tanglish": ["bluetooth podu", "earphone pair panna", "wireless speaker connect", "bt on"],
        "hinglish": ["bluetooth chalu", "earphone jodo", "bluetooth connect", "headphone lagao"],
        "kn": ["ಬ್ಲೂಟೂತ್ ಆನ್ ಮಾಡಲು", "ಇಯರ್ ಫೋನ್ ಜೋಡಿಸಲು", "ಬ್ಲೂಟೂತ್ ಸೆಟ್ಟಿಂಗ್", "ಸ್ಪೀಕರ್ ಕನೆಕ್ಟ್"],
        "te": ["బ్లూటూత్ ఆన్ చేయడం", "ఇయర్ ఫోన్ కలపడం", "బ్లూటూత్ సెట్టింగ్", "స్పీకర్ కనెక్ట్"],
        "ml": [
            "ബ്ലൂടൂത്ത് ഓണാക്കാൻ",
            "ഇയർഫോൺ കണക്ട് ചെയ്യാൻ",
            "ബ്ലൂടൂത്ത് സെറ്റിംഗ്",
            "സ്പീക്കർ കണക്ട്",
        ],
        "kanglish": [
            "bluetooth haaku",
            "earphone pair maadodu",
            "wireless speaker connect",
            "bt on",
        ],
        "tenglish": [
            "bluetooth pettu",
            "earphone pair cheyyadam",
            "wireless speaker connect",
            "bt on",
        ],
        "manglish": ["bluetooth idu", "earphone pair cheyyan", "wireless speaker connect", "bt on"],
    },
    "sys.wifi_connect": {
        "en": [
            "join wifi",
            "internet wifi setup",
            "connect wireless network",
            "open wifi list",
            "turn wifi on",
        ],
        "ta": ["வை-ஃபை இணைக்க", "இன்டர்நெட் வைஃபை", "நெட்வொர்க் தேர்ந்தெடுக்க", "வைஃபை ஆன்"],
        "hi": ["वाई-फ़ाई जोड़ना", "इंटरनेट वाईफाई", "नेटवर्क चुनना", "वाईफाई चालू"],
        "tanglish": ["wifi join panna", "home wifi connect", "net podu", "wifi list open"],
        "hinglish": ["wifi lagana", "internet wifi jodo", "wifi chalu", "router se connect"],
        "kn": ["ವೈಫೈ ಜೋಡಿಸಲು", "ಇಂಟರ್ನೆಟ್ ವೈಫೈ", "ನೆಟ್ ವರ್ಕ್ ಆಯ್ಕೆ", "ವೈಫೈ ಆನ್"],
        "te": ["వైఫై కలపడం", "ఇంటర్నెట్ వైఫై", "నెట్ వర్క్ ఎంచుకోవడం", "వైఫై ఆన్"],
        "ml": [
            "വൈഫൈ കണക്ട് ചെയ്യാൻ",
            "ഇന്റർനെറ്റ് വൈഫൈ",
            "നെറ്റ്‌വർക്ക് തിരഞ്ഞെടുക്കാൻ",
            "വൈഫൈ ഓൺ",
        ],
        "kanglish": ["wifi join maadodu", "mane wifi connect", "net haaku", "wifi list open"],
        "tenglish": ["wifi join cheyyadam", "intlo wifi connect", "net pettu", "wifi list open"],
        "manglish": ["wifi join cheyyan", "veettile wifi connect", "net idu", "wifi list open"],
    },
    "sys.brightness": {
        "en": [
            "screen brightness",
            "brighten display",
            "adjust light level",
            "dim or bright screen",
            "sunlight visibility",
        ],
        "ta": ["திரை வெளிச்சம்", "பிரகாசம் கூட்ட", "ஸ்கிரீன் லைட்", "வெளிச்ச அளவு"],
        "hi": ["स्क्रीन की रोशनी", "ब्राइटनेस बढ़ाना", "डिस्प्ले चमक", "रोशनी तेज"],
        "tanglish": [
            "screen light jaasthi",
            "brightness kootu",
            "velicham kammiya irukku",
            "display bright",
        ],
        "hinglish": [
            "screen roshni badhao",
            "brightness tej karo",
            "light kam dikh rahi",
            "display chamak",
        ],
        "kn": ["ಸ್ಕ್ರೀನ್ ಬೆಳಕು", "ಬ್ರೈಟ್ ನೆಸ್ ಜಾಸ್ತಿ ಮಾಡಲು", "ಸ್ಕ್ರೀನ್ ಲೈಟ್", "ಬೆಳಕಿನ ಮಟ್ಟ"],
        "te": ["స్క్రీన్ వెలుతురు", "బ్రైట్ నెస్ పెంచడం", "స్క్రీన్ లైట్", "వెలుతురు స్థాయి"],
        "ml": ["സ്ക്രീൻ വെളിച്ചം", "ബ്രൈറ്റ്നസ് കൂട്ടാൻ", "സ്ക്രീൻ ലൈറ്റ്", "വെളിച്ചത്തിന്റെ അളവ്"],
        "kanglish": [
            "screen light jaasti",
            "brightness jaasti maadu",
            "belaku kammi ide",
            "display bright",
        ],
        "tenglish": [
            "screen light ekkuva",
            "brightness penchu",
            "veluturu takkuva undi",
            "display bright",
        ],
        "manglish": [
            "screen light kooduthal",
            "brightness koottu",
            "velicham kuravaanu",
            "display bright",
        ],
    },
    "sys.volume_ring": {
        "en": [
            "ring volume loud",
            "call sound louder",
            "raise ringer level",
            "increase incoming sound",
            "ringtone volume",
        ],
        "ta": ["ரிங் சத்தம் கூட்ட", "கால் வால்யூம்", "அழைப்பு ஒலி பெரிதாக்க", "சவுண்ட் அதிகரிக்க"],
        "hi": ["रिंग आवाज़ तेज", "कॉल वॉल्यूम", "घंटी की आवाज़", "साउंड बढ़ाना"],
        "tanglish": ["call ring sound jasthi", "volume kootu", "mani satham", "sound full vai"],
        "hinglish": ["ghanti awaaz tej", "ring volume badhao", "call sound full", "awaaz kam hai"],
        "kn": ["ರಿಂಗ್ ಸದ್ದು ಜಾಸ್ತಿ", "ಕಾಲ್ ವಾಲ್ಯೂಮ್", "ಕರೆ ಸದ್ದು ದೊಡ್ಡದು", "ಸೌಂಡ್ ಜಾಸ್ತಿ ಮಾಡಲು"],
        "te": ["రింగ్ శబ్దం పెంచడం", "కాల్ వాల్యూమ్", "కాల్ శబ్దం పెద్దగా", "సౌండ్ పెంచడం"],
        "ml": ["റിംഗ് ശബ്ദം കൂട്ടാൻ", "കോൾ വോളിയം", "വിളിയുടെ ശബ്ദം കൂട്ടാൻ", "സൗണ്ട് കൂട്ടാൻ"],
        "kanglish": [
            "call ring saddu jaasti",
            "volume jaasti maadu",
            "phone saddu kelsalla",
            "sound full maadi",
        ],
        "tenglish": [
            "call ring sound ekkuva",
            "volume penchu",
            "phone sound vinapadatledu",
            "sound full cheyyi",
        ],
        "manglish": [
            "call ring sound kooduthal",
            "volume koottu",
            "phone sound kelkkunnilla",
            "sound full aakku",
        ],
    },
    "sys.ringtone_change": {
        "en": [
            "pick new ringtone",
            "set incoming call tone",
            "change phone ring sound",
            "audio ringtone",
            "call melody",
        ],
        "ta": ["புதிய ரிங்டோன்", "அழைப்பு இசை மாற்ற", "கால் டோன் செட்", "ரிங் சவுண்ட் மாற்ற"],
        "hi": ["नई रिंगटोन लगाना", "कॉल टोन बदलना", "फ़ोन की घंटी", "रिंगटोन चुनना"],
        "tanglish": [
            "call paatu maathu",
            "ringtone set panna",
            "new tune vai",
            "ring sound change",
        ],
        "hinglish": [
            "ringtone lagani hai",
            "naya gaana ringtone",
            "call tune badalna",
            "ring sound",
        ],
        "kn": ["ಹೊಸ ರಿಂಗ್ ಟೋನ್", "ಕರೆ ಹಾಡು ಬದಲಿಸಲು", "ಕಾಲ್ ಟೋನ್ ಸೆಟ್", "ರಿಂಗ್ ಸೌಂಡ್ ಬದಲಿಸಲು"],
        "te": ["కొత్త రింగ్ టోన్", "కాల్ పాట మార్చడం", "కాల్ టోన్ సెట్", "రింగ్ సౌండ్ మార్చడం"],
        "ml": ["പുതിയ റിംഗ്ടോൺ", "കോൾ പാട്ട് മാറ്റാൻ", "കോൾ ടോൺ സെറ്റ്", "റിംഗ് സൗണ്ട് മാറ്റാൻ"],
        "kanglish": [
            "call haadu badlisu",
            "ringtone set maadodu",
            "hosa tune haaku",
            "ring sound change",
        ],
        "tenglish": [
            "call paata marchu",
            "ringtone set cheyyadam",
            "kotha tune pettu",
            "ring sound change",
        ],
        "manglish": [
            "call paattu maattu",
            "ringtone set cheyyan",
            "puthiya tune idu",
            "ring sound change",
        ],
    },
    "sys.dark_mode": {
        "en": [
            "dark theme toggle",
            "black background screen",
            "night display mode",
            "turn on dark appearance",
            "switch theme dark",
        ],
        "ta": ["டார்க் தீம்", "கருப்பு திரை", "இரவு பயன்முறை", "டார்க் மோடு இயக்க"],
        "hi": ["डार्क थीम", "काली स्क्रीन", "नाइट मोड", "अंधेरा मोड"],
        "tanglish": [
            "black screen theme",
            "night mode podu",
            "dark theme on",
            "white light vendam",
        ],
        "hinglish": [
            "kala theme lagao",
            "night mode chalu",
            "dark screen karna",
            "safed light band",
        ],
        "kn": ["ಡಾರ್ಕ್ ಥೀಮ್", "ಕಪ್ಪು ಸ್ಕ್ರೀನ್", "ರಾತ್ರಿ ಮೋಡ್", "ಡಾರ್ಕ್ ಮೋಡ್ ಆನ್ ಮಾಡಲು"],
        "te": ["డార్క్ థీమ్", "నల్ల స్క్రీన్", "రాత్రి మోడ్", "డార్క్ మోడ్ ఆన్ చేయడం"],
        "ml": ["ഡാർക്ക് തീം", "കറുത്ത സ്ക്രീൻ", "രാത്രി മോഡ്", "ഡാർക്ക് മോഡ് ഓണാക്കാൻ"],
        "kanglish": ["kappu screen theme", "night mode haaku", "dark theme on", "bili light beda"],
        "tenglish": [
            "nalla screen theme",
            "night mode pettu",
            "dark theme on",
            "tella light vaddu",
        ],
        "manglish": [
            "karutha screen theme",
            "night mode idu",
            "dark theme on",
            "vella light venda",
        ],
    },
    "sys.screen_timeout": {
        "en": [
            "screen sleep delay",
            "display off timer",
            "prevent quick lock",
            "auto lock timeout",
            "stay awake longer",
        ],
        "ta": ["திரை அணைதல் நேரம்", "ஸ்கிரீன் லாக் நேரம்", "விரைவில் அணைவதை நிறுத்த", "ஸ்லீப் டைம்"],
        "hi": ["स्क्रीन बंद समय", "लॉक टाइम बढ़ाना", "डिस्प्ले टाइमआउट", "जल्दी बंद रोकना"],
        "tanglish": [
            "screen sikiram off aagudhu",
            "lock time kootu",
            "display timeout change",
            "sleep delay",
        ],
        "hinglish": [
            "screen jaldi band",
            "sleep time badhao",
            "lock delay set",
            "display der tak on",
        ],
        "kn": ["ಸ್ಕ್ರೀನ್ ಆಫ್ ಆಗುವ ಸಮಯ", "ಸ್ಕ್ರೀನ್ ಲಾಕ್ ಸಮಯ", "ಬೇಗ ಆಫ್ ಆಗದಂತೆ", "ಸ್ಲೀಪ್ ಟೈಮ್"],
        "te": [
            "స్క్రీన్ ఆఫ్ అయ్యే సమయం",
            "స్క్రీన్ లాక్ సమయం",
            "త్వరగా ఆఫ్ కాకుండా",
            "స్లీప్ టైమ్",
        ],
        "ml": [
            "സ്ക്രീൻ ഓഫ് ആകുന്ന സമയം",
            "സ്ക്രീൻ ലോക്ക് സമയം",
            "പെട്ടെന്ന് ഓഫ് ആകാതിരിക്കാൻ",
            "സ്ലീപ് ടൈം",
        ],
        "kanglish": [
            "screen bega off aagutte",
            "lock time jaasti",
            "display timeout change",
            "sleep delay",
        ],
        "tenglish": [
            "screen twaraga off avutundi",
            "lock time penchu",
            "display timeout change",
            "sleep delay",
        ],
        "manglish": [
            "screen pettennu off aakunnu",
            "lock time koottu",
            "display timeout change",
            "sleep delay",
        ],
    },
    "sys.torch": {
        "en": [
            "flashlight switch",
            "turn light beam on",
            "camera flash torch",
            "back LED light",
            "handy torch",
        ],
        "ta": ["டார்ச் லைட்", "பிளாஷ் விளக்கு", "கைவிளக்கு ஆன்", "பின் லைட் போடு"],
        "hi": ["फ्लैशलाइट जलाना", "मोबाइल टॉर्च", "पीछे की बत्ती", "लाइट ऑन करना"],
        "tanglish": ["flash light on", "torch podu", "kai vilakku", "light eriyanum"],
        "hinglish": ["torch jalao", "batti on karo", "flash light chalu", "andhera hai light"],
        "kn": ["ಟಾರ್ಚ್ ಲೈಟ್", "ಫ್ಲಾಶ್ ದೀಪ", "ಕೈ ದೀಪ ಆನ್", "ಹಿಂದಿನ ಲೈಟ್ ಹಾಕಲು"],
        "te": ["టార్చ్ లైట్", "ఫ్లాష్ దీపం", "చేతి దీపం ఆన్", "వెనుక లైట్ వేయడం"],
        "ml": ["ടോർച്ച് ലൈറ്റ്", "ഫ്ലാഷ് വിളക്ക്", "കൈവിളക്ക് ഓൺ", "പിന്നിലെ ലൈറ്റ് ഇടാൻ"],
        "kanglish": ["flash light on", "torch haaku", "kattalu ide light", "light hakbeku"],
        "tenglish": ["flash light on", "torch veyyi", "cheekatiga undi light", "light veyyali"],
        "manglish": ["flash light on", "torch idu", "irutt aanu light", "light idanam"],
    },
    "sys.flight_mode": {
        "en": [
            "airplane toggle",
            "flight wireless off",
            "travel plane mode",
            "disable cellular radios",
            "aeroplane mode",
        ],
        "ta": ["விமான மோடு", "பிளைட் பயன்முறை", "நெட்வொர்க் நிறுத்த", "ஏரோபிளேன் மோடு"],
        "hi": ["एयरप्लेन मोड", "फ़्लाइट मोड सेटिंग", "जहाज़ मोड", "सिग्नल बंद मोड"],
        "tanglish": [
            "aeroplane mode podu",
            "plane travel mode",
            "flight settings",
            "network off mode",
        ],
        "hinglish": [
            "jahaj mode lagao",
            "aeroplane mode chalu",
            "flight setting",
            "signal band travel",
        ],
        "kn": ["ವಿಮಾನ ಮೋಡ್", "ಫ್ಲೈಟ್ ಮೋಡ್ ಸೆಟ್ಟಿಂಗ್", "ನೆಟ್ ವರ್ಕ್ ನಿಲ್ಲಿಸಲು", "ಏರೋಪ್ಲೇನ್ ಮೋಡ್"],
        "te": ["విమానం మోడ్", "ఫ్లైట్ మోడ్ సెట్టింగ్", "నెట్ వర్క్ ఆపడం", "ఏరోప్లేన్ మోడ్"],
        "ml": [
            "വിമാന മോഡ്",
            "ഫ്ലൈറ്റ് മോഡ് സെറ്റിംഗ്",
            "നെറ്റ്‌വർക്ക് നിർത്താൻ",
            "എയറോപ്ലെയിൻ മോഡ്",
        ],
        "kanglish": [
            "aeroplane mode haaku",
            "plane travel mode",
            "flight settings",
            "network off mode",
        ],
        "tenglish": [
            "aeroplane mode pettu",
            "plane travel mode",
            "flight settings",
            "network off mode",
        ],
        "manglish": [
            "aeroplane mode idu",
            "plane travel mode",
            "flight settings",
            "network off mode",
        ],
    },
    "sys.mobile_data": {
        "en": [
            "cellular internet switch",
            "4g 5g mobile data",
            "turn sim data on",
            "phone internet toggle",
            "mobile net",
        ],
        "ta": ["மொபைல் நெட்", "சிம் டேட்டா ஆன்", "இன்டர்நெட் டேட்டா", "நெட் இயக்க"],
        "hi": ["मोबाइल इंटरनेट", "सिम डेटा चालू", "नेट ऑन करना", "डेटा नेटवर्क"],
        "tanglish": ["sim net on", "data podu", "mobile internet vai", "net work aaganum"],
        "hinglish": ["sim data chalu", "net chalao phone", "mobile internet lagao", "4g data on"],
        "kn": ["ಮೊಬೈಲ್ ನೆಟ್", "ಸಿಮ್ ಡೇಟಾ ಆನ್", "ಇಂಟರ್ನೆಟ್ ಡೇಟಾ", "ನೆಟ್ ಆನ್ ಮಾಡಲು"],
        "te": ["మొబైల్ నెట్", "సిమ్ డేటా ఆన్", "ఇంటర్నెట్ డేటా", "నెట్ ఆన్ చేయడం"],
        "ml": ["മൊബൈൽ നെറ്റ്", "സിം ഡാറ്റ ഓൺ", "ഇന്റർനെറ്റ് ഡാറ്റ", "നെറ്റ് ഓണാക്കാൻ"],
        "kanglish": ["sim net on", "data haaku", "mobile internet beku", "net barbeku"],
        "tenglish": ["sim net on", "data pettu", "mobile internet kavali", "net raavali"],
        "manglish": ["sim net on", "data idu", "mobile internet venam", "net varanam"],
    },
    "sys.language": {
        "en": [
            "phone system language",
            "switch UI language",
            "change menu language",
            "add regional language",
            "display language",
        ],
        "ta": ["போன் மொழி மாற்ற", "தமிழ் மொழி வைக்க", "சிஸ்டம் லாங்குவேஜ்", "மெனு மொழி"],
        "hi": ["फ़ोन की भाषा", "हिंदी भाषा चुनना", "मेनू भाषा बदलना", "सिस्टम लैंग्वेज"],
        "tanglish": [
            "phone language maathu",
            "tamil menu vai",
            "bashai change panna",
            "system lang",
        ],
        "hinglish": [
            "phone bhasha badlo",
            "hindi menu lagao",
            "language set karna",
            "english se hindi",
        ],
        "kn": ["ಫೋನ್ ಭಾಷೆ ಬದಲಿಸಲು", "ಕನ್ನಡ ಭಾಷೆ ಹಾಕಲು", "ಸಿಸ್ಟಮ್ ಲ್ಯಾಂಗ್ವೇಜ್", "ಮೆನು ಭಾಷೆ"],
        "te": ["ఫోన్ భాష మార్చడం", "తెలుగు భాష పెట్టడం", "సిస్టమ్ లాంగ్వేజ్", "మెనూ భాష"],
        "ml": ["ഫോണിന്റെ ഭാഷ മാറ്റാൻ", "മലയാളം ഭാഷ ഇടാൻ", "സിസ്റ്റം ലാംഗ്വേജ്", "മെനു ഭാഷ"],
        "kanglish": [
            "phone bhaashe badlisu",
            "Kannada menu haaku",
            "language change maadodu",
            "system lang",
        ],
        "tenglish": [
            "phone bhasha marchu",
            "Telugu menu pettu",
            "language change cheyyadam",
            "system lang",
        ],
        "manglish": [
            "phone bhasha maattu",
            "Malayalam menu idu",
            "language change cheyyan",
            "system lang",
        ],
    },
    "sys.battery_saver": {
        "en": [
            "save battery life",
            "low power mode",
            "extend battery charge",
            "power saving switch",
            "conserve battery",
        ],
        "ta": ["பேட்டரி சேமிக்க", "பவர் சேவர் மோடு", "சார்ஜ் நிக்க", "குறைந்த சக்தி"],
        "hi": ["बैटरी बचाना", "पावर सेवर मोड", "चार्ज ज्यादा चले", "कम बैटरी मोड"],
        "tanglish": [
            "charge sikiram pogudhu",
            "power saver podu",
            "battery save panna",
            "low power",
        ],
        "hinglish": [
            "battery jaldi khatam",
            "power saver lagao",
            "charge bachana hai",
            "low battery mode",
        ],
        "kn": ["ಬ್ಯಾಟರಿ ಉಳಿಸಲು", "ಪವರ್ ಸೇವರ್ ಮೋಡ್", "ಚಾರ್ಜ್ ಹೆಚ್ಚು ಹೊತ್ತು ಇರಲು", "ಕಡಿಮೆ ಪವರ್ ಮೋಡ್"],
        "te": [
            "బ్యాటరీ ఆదా చేయడం",
            "పవర్ సేవర్ మోడ్",
            "చార్జ్ ఎక్కువసేపు ఉండటం",
            "తక్కువ పవర్ మోడ్",
        ],
        "ml": ["ബാറ്ററി ലാഭിക്കാൻ", "പവർ സേവർ മോഡ്", "ചാർജ് കൂടുതൽ നിൽക്കാൻ", "കുറഞ്ഞ പവർ മോഡ്"],
        "kanglish": ["charge bega hogutte", "power saver haaku", "battery ulisodu", "low power"],
        "tenglish": [
            "charge twaraga potundi",
            "power saver pettu",
            "battery save cheyyadam",
            "low power",
        ],
        "manglish": [
            "charge pettennu theerunnu",
            "power saver idu",
            "battery save cheyyan",
            "low power",
        ],
    },
    "sys.app_notifications_off": {
        "en": [
            "mute app alerts",
            "stop noisy notifications",
            "block alerts from app",
            "disable app bell",
            "quiet one app",
        ],
        "ta": ["ஆப் நோட்டிபிகேஷன் நிறுத்த", "அறிவிப்புகளை முடக்க", "சத்தம் நிறுத்த", "மெசேஜ் அலர்ட் ஆஃப்"],
        "hi": ["ऐप अलर्ट बंद", "बार-बार नोटिफिकेशन रोकना", "सूचना बंद करना", "साइलेंट ऐप"],
        "tanglish": [
            "app alert stop",
            "notification off panna",
            "thollai message vendam",
            "mute alerts",
        ],
        "hinglish": [
            "app ki awaaz band",
            "notification rokna hai",
            "alert mute karna",
            "faltu message band",
        ],
        "kn": [
            "ಆಪ್ ನೋಟಿಫಿಕೇಶನ್ ನಿಲ್ಲಿಸಲು",
            "ಸೂಚನೆಗಳನ್ನು ಬಂದ್ ಮಾಡಲು",
            "ಸದ್ದು ನಿಲ್ಲಿಸಲು",
            "ಮೆಸೇಜ್ ಅಲರ್ಟ್ ಆಫ್",
        ],
        "te": ["యాప్ నోటిఫికేషన్లు ఆపడం", "సూచనలు ఆపేయడం", "శబ్దం ఆపడం", "మెసేజ్ అలర్ట్ ఆఫ్"],
        "ml": [
            "ആപ്പ് നോട്ടിഫിക്കേഷൻ നിർത്താൻ",
            "അറിയിപ്പുകൾ ഓഫാക്കാൻ",
            "ശബ്ദം നിർത്താൻ",
            "മെസേജ് അലേർട്ട് ഓഫ്",
        ],
        "kanglish": [
            "app alert nillisu",
            "notification off maadodu",
            "tondare message beda",
            "mute alerts",
        ],
        "tenglish": [
            "app alert aapu",
            "notification off cheyyadam",
            "visugu messages vaddu",
            "mute alerts",
        ],
        "manglish": [
            "app alert nirthu",
            "notification off aakkan",
            "shalyam messages venda",
            "mute alerts",
        ],
    },
    "wa.font_size": {
        "en": [
            "whatsapp chat letters",
            "bigger whatsapp text",
            "resize whatsapp messages",
            "chat font size",
            "whatsapp reading size",
        ],
        "ta": ["வாட்ஸ்அப் எழுத்து அளவு", "அரட்டை எழுத்து பெரிதாக்க", "வாட்ஸ்அப் மெசேஜ் சைஸ்", "சாட் எழுத்து"],
        "hi": ["व्हाट्सएप चैट अक्षर", "मैसेज का फ़ॉन्ट बड़ा", "व्हाट्सएप लिखावट", "चैट साइज"],
        "tanglish": [
            "wa chat text perusa",
            "whatsapp message letters",
            "chat font kootu",
            "wa letters big",
        ],
        "hinglish": [
            "whatsapp message bade",
            "chat akshar size",
            "wa text zoom",
            "likhavat badi wa",
        ],
        "kn": [
            "WhatsApp ಅಕ್ಷರದ ಸೈಜ್",
            "ಚಾಟ್ ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಲು",
            "WhatsApp ಮೆಸೇಜ್ ಸೈಜ್",
            "ಚಾಟ್ ಅಕ್ಷರ",
        ],
        "te": [
            "WhatsApp అక్షరాల సైజు",
            "చాట్ అక్షరాలు పెద్దవి చేయడం",
            "WhatsApp మెసేజ్ సైజు",
            "చాట్ అక్షరాలు",
        ],
        "ml": [
            "WhatsApp അക്ഷര വലിപ്പം",
            "ചാറ്റ് അക്ഷരം വലുതാക്കാൻ",
            "WhatsApp മെസേജ് സൈസ്",
            "ചാറ്റ് അക്ഷരം",
        ],
        "kanglish": [
            "wa chat akshara dodda",
            "whatsapp message letters",
            "chat font jaasti",
            "wa letters big",
        ],
        "tenglish": [
            "wa chat aksharalu pedda",
            "whatsapp message letters",
            "chat font penchu",
            "wa letters big",
        ],
        "manglish": [
            "wa chat aksharam valuthu",
            "whatsapp message letters",
            "chat font koottu",
            "wa letters big",
        ],
    },
    "wa.send_photo": {
        "en": [
            "send gallery image whatsapp",
            "share picture in chat",
            "attach photo to friend",
            "whatsapp camera photo",
            "send image",
        ],
        "ta": ["வாட்ஸ்அப் போட்டோ அனுப்ப", "படம் ஷேர் பண்ண", "கேலரி படம் அனுப்ப", "நண்பருக்கு போட்டோ"],
        "hi": ["व्हाट्सएप फोटो भेजना", "गैलरी से तस्वीर भेजना", "चैट में फोटो", "पिक्चर शेयर"],
        "tanglish": ["wa photo anuppu", "gallery pic share", "padam anuppanum", "chat photo send"],
        "hinglish": [
            "whatsapp pe photo bhejna",
            "tasveer bhejo chat",
            "gallery se pic",
            "photo send wa",
        ],
        "kn": [
            "WhatsApp ಫೋಟೋ ಕಳಿಸಲು",
            "ಚಿತ್ರ ಶೇರ್ ಮಾಡಲು",
            "ಗ್ಯಾಲರಿ ಫೋಟೋ ಕಳಿಸಲು",
            "ಸ್ನೇಹಿತರಿಗೆ ಫೋಟೋ",
        ],
        "te": [
            "WhatsApp ఫోటో పంపడం",
            "చిత్రం షేర్ చేయడం",
            "గ్యాలరీ ఫోటో పంపడం",
            "స్నేహితులకు ఫోటో",
        ],
        "ml": [
            "WhatsApp ഫോട്ടോ അയയ്ക്കാൻ",
            "ചിത്രം ഷെയർ ചെയ്യാൻ",
            "ഗാലറി ഫോട്ടോ അയയ്ക്കാൻ",
            "കൂട്ടുകാർക്ക് ഫോട്ടോ",
        ],
        "kanglish": ["wa photo kalisu", "gallery pic share", "chitra kalisbeku", "chat photo send"],
        "tenglish": ["wa photo pampu", "gallery pic share", "photo pampali", "chat photo send"],
        "manglish": ["wa photo ayakku", "gallery pic share", "photo ayakkanam", "chat photo send"],
    },
    "wa.video_call": {
        "en": [
            "whatsapp video chat",
            "face to face call",
            "start camera call",
            "video calling friend",
            "see person call",
        ],
        "ta": ["வாட்ஸ்அப் வீடியோ கால்", "முகம் பார்த்து பேச", "வீடியோ அழைப்பு", "கேமரா கால்"],
        "hi": ["व्हाट्सएप वीडियो कॉल", "चेहरा देखकर बात", "वीडियो पर कॉल", "कैमरा कॉल"],
        "tanglish": ["face paathu pesa", "wa video call podu", "video ring panna", "camera call"],
        "hinglish": [
            "shakal dekh ke baat",
            "whatsapp pe video call",
            "video milao",
            "camera call karo",
        ],
        "kn": ["WhatsApp ವಿಡಿಯೋ ಕಾಲ್", "ಮುಖ ನೋಡಿ ಮಾತಾಡಲು", "ವಿಡಿಯೋ ಕರೆ", "ಕ್ಯಾಮೆರಾ ಕಾಲ್"],
        "te": ["WhatsApp వీడియో కాల్", "ముఖం చూసి మాట్లాడటం", "వీడియో కాల్ చేయడం", "కెమెరా కాల్"],
        "ml": ["WhatsApp വീഡിയോ കോൾ", "മുഖം കണ്ട് സംസാരിക്കാൻ", "വീഡിയോ വിളി", "ക്യാമറ കോൾ"],
        "kanglish": [
            "mukha nodi maathadu",
            "wa video call maadu",
            "video ring maadi",
            "camera call",
        ],
        "tenglish": [
            "face chusi maatladu",
            "wa video call cheyyi",
            "video ring cheyyi",
            "camera call",
        ],
        "manglish": [
            "mukham kandu samsarikkan",
            "wa video call cheyyu",
            "video ring cheyyu",
            "camera call",
        ],
    },
    "wa.voice_call": {
        "en": [
            "whatsapp audio call",
            "free internet voice call",
            "ring contact whatsapp",
            "talk over whatsapp",
            "voice calling",
        ],
        "ta": ["வாட்ஸ்அப் வாய்ஸ் கால்", "ஆடியோ அழைப்பு", "பேச கால் பண்ண", "சாதாரண வாட்ஸ்அப் கால்"],
        "hi": ["व्हाट्सएप ऑडियो कॉल", "आवाज़ कॉल करना", "फ़ोन लगाना व्हाट्सएप", "वॉइस कॉलिंग"],
        "tanglish": ["wa audio call", "free call wa", "pesa call podu", "voice ring whatsapp"],
        "hinglish": [
            "wa pe phone milao",
            "audio call whatsapp",
            "baat karni hai wa",
            "voice call lagao",
        ],
        "kn": ["WhatsApp ವಾಯ್ಸ್ ಕಾಲ್", "ಆಡಿಯೋ ಕರೆ", "ಮಾತಾಡಲು ಕಾಲ್ ಮಾಡಲು", "ಸಾಮಾನ್ಯ WhatsApp ಕಾಲ್"],
        "te": [
            "WhatsApp వాయిస్ కాల్",
            "ఆడియో కాల్",
            "మాట్లాడటానికి కాల్ చేయడం",
            "మామూలు WhatsApp కాల్",
        ],
        "ml": ["WhatsApp വോയ്സ് കോൾ", "ഓഡിയോ കോൾ", "സംസാരിക്കാൻ വിളിക്കാൻ", "സാധാരണ WhatsApp കോൾ"],
        "kanglish": [
            "wa audio call",
            "free call wa",
            "maathadakke call maadu",
            "voice ring whatsapp",
        ],
        "tenglish": [
            "wa audio call",
            "free call wa",
            "maatladaniki call cheyyi",
            "voice ring whatsapp",
        ],
        "manglish": [
            "wa audio call",
            "free call wa",
            "samsarikkan call cheyyu",
            "voice ring whatsapp",
        ],
    },
    "wa.voice_message": {
        "en": [
            "record audio note",
            "send voice clip",
            "hold mic whatsapp",
            "speak message instead typing",
            "voice note",
        ],
        "ta": ["வாய்ஸ் மெசேஜ் அனுப்ப", "பேசி அனுப்ப", "ஆடியோ குறிப்பு", "மைக் அழுத்தி பேச"],
        "hi": ["आवाज़ रिकॉर्ड भेजना", "वॉइस नोट", "बोलकर मैसेज", "माइक दबाकर भेजना"],
        "tanglish": ["pesi anuppa wa", "voice clip send", "mic record pannu", "type vendam pesu"],
        "hinglish": ["bol ke bhejna wa", "awaaz record karo", "voice note bhejo", "mic se message"],
        "kn": ["ವಾಯ್ಸ್ ಮೆಸೇಜ್ ಕಳಿಸಲು", "ಮಾತಾಡಿ ಕಳಿಸಲು", "ಆಡಿಯೋ ಸಂದೇಶ", "ಮೈಕ್ ಒತ್ತಿ ಮಾತಾಡಲು"],
        "te": ["వాయిస్ మెసేజ్ పంపడం", "మాట్లాడి పంపడం", "ఆడియో సందేశం", "మైక్ నొక్కి మాట్లాడటం"],
        "ml": [
            "വോയ്സ് മെസേജ് അയയ്ക്കാൻ",
            "സംസാരിച്ച് അയയ്ക്കാൻ",
            "ഓഡിയോ സന്ദേശം",
            "മൈക്ക് അമർത്തി സംസാരിക്കാൻ",
        ],
        "kanglish": [
            "maathadi kalisu wa",
            "voice clip send",
            "mic record maadu",
            "type beda maathadu",
        ],
        "tenglish": [
            "maatladi pampu wa",
            "voice clip send",
            "mic record cheyyi",
            "type vaddu maatladu",
        ],
        "manglish": [
            "samsarichu ayakku wa",
            "voice clip send",
            "mic record cheyyu",
            "type venda samsarikku",
        ],
    },
    "wa.notification_tone": {
        "en": [
            "whatsapp alert tone",
            "change message ding",
            "whatsapp ringtone sound",
            "custom notification melody",
            "message sound",
        ],
        "ta": ["வாட்ஸ்அப் நோட்டிபிகேஷன் சத்தம்", "மெசேஜ் டோன் மாற்ற", "அலர்ட் இசை", "வாட்ஸ்அப் ரிங் சவுண்ட்"],
        "hi": ["व्हाट्सएप मैसेज टोन", "घंटी की ध्वनि बदलना", "अलर्ट आवाज़ व्हाट्सएप", "नोटिफिकेशन साउंड"],
        "tanglish": [
            "wa message sound maathu",
            "alert ring tone",
            "ting sound change",
            "wa notify tune",
        ],
        "hinglish": [
            "wa message ki awaaz",
            "whatsapp tone badlo",
            "alert tune change",
            "message bajta hai",
        ],
        "kn": [
            "WhatsApp ನೋಟಿಫಿಕೇಶನ್ ಸದ್ದು",
            "ಮೆಸೇಜ್ ಟೋನ್ ಬದಲಿಸಲು",
            "ಅಲರ್ಟ್ ಹಾಡು",
            "WhatsApp ರಿಂಗ್ ಸೌಂಡ್",
        ],
        "te": [
            "WhatsApp నోటిఫికేషన్ శబ్దం",
            "మెసేజ్ టోన్ మార్చడం",
            "అలర్ట్ పాట",
            "WhatsApp రింగ్ సౌండ్",
        ],
        "ml": [
            "WhatsApp നോട്ടിഫിക്കേഷൻ ശബ്ദം",
            "മെസേജ് ടോൺ മാറ്റാൻ",
            "അലേർട്ട് പാട്ട്",
            "WhatsApp റിംഗ് സൗണ്ട്",
        ],
        "kanglish": [
            "wa message saddu badlisu",
            "alert ring tone",
            "ting sound change",
            "wa notify tune",
        ],
        "tenglish": [
            "wa message sound marchu",
            "alert ring tone",
            "ting sound change",
            "wa notify tune",
        ],
        "manglish": [
            "wa message sound maattu",
            "alert ring tone",
            "ting sound change",
            "wa notify tune",
        ],
    },
    "wa.chat_wallpaper": {
        "en": [
            "chat background picture",
            "whatsapp wallpaper color",
            "change conversation theme",
            "background design",
            "chat theme",
        ],
        "ta": ["அரட்டை பின்னணி", "வால்பேப்பர் மாற்ற", "வாட்ஸ்அப் பேக்கிரவுண்ட்", "சாட் தீம்"],
        "hi": ["चैट बैकग्राउंड बदलना", "व्हाट्सएप वॉलपेपर", "चैट का रंग", "थीम बैकग्राउंड"],
        "tanglish": [
            "chat background maathu",
            "wa wallpaper vai",
            "screen back photo",
            "chat colour",
        ],
        "hinglish": [
            "chat peeche photo",
            "wa wallpaper badlo",
            "background rang",
            "chat theme lagao",
        ],
        "kn": ["ಚಾಟ್ ಹಿನ್ನೆಲೆ", "ವಾಲ್ ಪೇಪರ್ ಬದಲಿಸಲು", "WhatsApp ಬ್ಯಾಕ್ ಗ್ರೌಂಡ್", "ಚಾಟ್ ಥೀಮ್"],
        "te": ["చాట్ నేపథ్యం", "వాల్ పేపర్ మార్చడం", "WhatsApp బ్యాక్ గ్రౌండ్", "చాట్ థీమ్"],
        "ml": ["ചാറ്റ് പശ്ചാത്തലം", "വാൾപേപ്പർ മാറ്റാൻ", "WhatsApp ബാക്ക്ഗ്രൗണ്ട്", "ചാറ്റ് തീം"],
        "kanglish": [
            "chat background badlisu",
            "wa wallpaper haaku",
            "screen hinde photo",
            "chat colour",
        ],
        "tenglish": [
            "chat background marchu",
            "wa wallpaper pettu",
            "screen venaka photo",
            "chat colour",
        ],
        "manglish": [
            "chat background maattu",
            "wa wallpaper idu",
            "screen purakile photo",
            "chat colour",
        ],
    },
    "wa.block_contact": {
        "en": [
            "block spam number",
            "stop unknown sender",
            "ban contact whatsapp",
            "block unwanted person",
            "silence scammer",
        ],
        "ta": ["நம்பரை பிளாக் செய்ய", "தொல்லை ஆளை தடுக்க", "ஸ்பேம் பிளாக்", "மெசேஜ் வராமல் தடுக்க"],
        "hi": ["अनजान नंबर ब्लॉक", "धोखाधड़ी नंबर रोकना", "व्हाट्सएप में ब्लॉक", "परेशान करने वाला रोकना"],
        "tanglish": [
            "scam number block",
            "thollai nambar thadu",
            "unknown contact block",
            "message vara koodadhu",
        ],
        "hinglish": [
            "faltu number band",
            "spam ko block karo",
            "anjean aadmi roko",
            "wa block karna",
        ],
        "kn": [
            "ನಂಬರ್ ಬ್ಲಾಕ್ ಮಾಡಲು",
            "ತೊಂದರೆ ಕೊಡುವವರನ್ನು ತಡೆಯಲು",
            "ಸ್ಪ್ಯಾಮ್ ಬ್ಲಾಕ್",
            "ಮೆಸೇಜ್ ಬರದಂತೆ ತಡೆಯಲು",
        ],
        "te": [
            "నంబర్ బ్లాక్ చేయడం",
            "విసిగించే వాళ్ళను ఆపడం",
            "స్పామ్ బ్లాక్",
            "మెసేజ్ రాకుండా ఆపడం",
        ],
        "ml": [
            "നമ്പർ ബ്ലോക്ക് ചെയ്യാൻ",
            "ശല്യം ചെയ്യുന്നവരെ തടയാൻ",
            "സ്പാം ബ്ലോക്ക്",
            "മെസേജ് വരാതെ തടയാൻ",
        ],
        "kanglish": [
            "scam number block",
            "tondare number tade",
            "unknown contact block",
            "message barbaardu",
        ],
        "tenglish": [
            "scam number block",
            "visugu number aapu",
            "unknown contact block",
            "message raakudadu",
        ],
        "manglish": [
            "scam number block",
            "shalyam number thadayu",
            "unknown contact block",
            "message varan paadilla",
        ],
    },
    "wa.profile_photo": {
        "en": [
            "change whatsapp DP",
            "update display picture",
            "my profile photo",
            "set new avatar",
            "whatsapp DP",
        ],
        "ta": ["வாட்ஸ்அப் டிபி மாற்ற", "என் புரொபைல் படம்", "முகப்பு போட்டோ", "புதிய டிபி வைக்க"],
        "hi": ["व्हाट्सएप डीपी बदलना", "मेरी प्रोफ़ाइल फोटो", "चेहरा तस्वीर लगाना", "नई डीपी सेट"],
        "tanglish": ["wa dp maathu", "profile pic vai", "ennoda photo maathu", "new dp podu"],
        "hinglish": [
            "meri wa dp badlo",
            "profile tasveer lagao",
            "nayi photo dp",
            "apna photo change",
        ],
        "kn": ["WhatsApp DP ಬದಲಿಸಲು", "ನನ್ನ ಪ್ರೊಫೈಲ್ ಚಿತ್ರ", "ಮುಖಪುಟ ಫೋಟೋ", "ಹೊಸ DP ಹಾಕಲು"],
        "te": ["WhatsApp DP మార్చడం", "నా ప్రొఫైల్ చిత్రం", "ముఖ చిత్రం ఫోటో", "కొత్త DP పెట్టడం"],
        "ml": ["WhatsApp DP മാറ്റാൻ", "എന്റെ പ്രൊഫൈൽ ചിത്രം", "മുഖചിത്രം ഫോട്ടോ", "പുതിയ DP ഇടാൻ"],
        "kanglish": ["wa dp badlisu", "profile pic haaku", "nanna photo badlisu", "new dp haaku"],
        "tenglish": ["wa dp marchu", "profile pic pettu", "naa photo marchu", "new dp pettu"],
        "manglish": ["wa dp maattu", "profile pic idu", "ente photo maattu", "new dp idu"],
    },
    "wa.view_status": {
        "en": [
            "check whatsapp status",
            "view friend updates",
            "status stories tab",
            "watch status clips",
            "family status",
        ],
        "ta": ["வாட்ஸ்அப் ஸ்டேட்டஸ் பார்க்க", "நண்பர்கள் அப்டேட்", "ஸ்டேட்டஸ் வீடியோ", "புதிய நிலை பார்க்க"],
        "hi": ["व्हाट्सएप स्टेटस देखना", "दोस्तों की अपडेट", "स्टोरी देखना", "नया स्टेटस"],
        "tanglish": ["friend status paaka", "wa updates open", "status video paaru", "status tab"],
        "hinglish": ["status dekhna hai wa", "dosto ki story", "naye updates wa", "status kholo"],
        "kn": ["WhatsApp ಸ್ಟೇಟಸ್ ನೋಡಲು", "ಸ್ನೇಹಿತರ ಅಪ್ಡೇಟ್", "ಸ್ಟೇಟಸ್ ವಿಡಿಯೋ", "ಹೊಸ ಸ್ಟೇಟಸ್ ನೋಡಲು"],
        "te": [
            "WhatsApp స్టేటస్ చూడటం",
            "స్నేహితుల అప్డేట్",
            "స్టేటస్ వీడియో",
            "కొత్త స్టేటస్ చూడటం",
        ],
        "ml": [
            "WhatsApp സ്റ്റാറ്റസ് കാണാൻ",
            "കൂട്ടുകാരുടെ അപ്ഡേറ്റ്",
            "സ്റ്റാറ്റസ് വീഡിയോ",
            "പുതിയ സ്റ്റാറ്റസ് കാണാൻ",
        ],
        "kanglish": ["friend status nodu", "wa updates open", "status video nodu", "status tab"],
        "tenglish": ["friend status chudu", "wa updates open", "status video chudu", "status tab"],
        "manglish": ["friend status kaanu", "wa updates open", "status video kaanu", "status tab"],
    },
    "yt.search": {
        "en": [
            "find youtube video",
            "look up song youtube",
            "search youtube clips",
            "play searched video",
            "youtube search bar",
        ],
        "ta": ["யூடியூப் வீடியோ தேட", "பாடல் தேடி பார்க்க", "சமையல் வீடியோ தேட", "யூடியூப் சர்ச்"],
        "hi": ["यूट्यूब पर वीडियो खोजना", "गाना ढूँढना यूट्यूब", "भजन सर्च यूट्यूब", "रेसिपी वीडियो ढूँढना"],
        "tanglish": [
            "yt-la song thedu",
            "youtube video search",
            "bhajan cooking paaka",
            "video find pannu",
        ],
        "hinglish": [
            "youtube pe gana khojo",
            "video dhundo yt",
            "search karna youtube",
            "bhajan lagao yt",
        ],
        "kn": [
            "YouTube ವಿಡಿಯೋ ಹುಡುಕಲು",
            "ಹಾಡು ಹುಡುಕಿ ನೋಡಲು",
            "ಅಡುಗೆ ವಿಡಿಯೋ ಹುಡುಕಲು",
            "YouTube ಸರ್ಚ್",
        ],
        "te": ["YouTube వీడియో వెతకడం", "పాట వెతికి చూడటం", "వంట వీడియో వెతకడం", "YouTube సెర్చ్"],
        "ml": [
            "YouTube വീഡിയോ തിരയാൻ",
            "പാട്ട് തിരഞ്ഞ് കാണാൻ",
            "പാചക വീഡിയോ തിരയാൻ",
            "YouTube സെർച്ച്",
        ],
        "kanglish": [
            "yt-alli haadu hudku",
            "youtube video search",
            "bhajane aduge nodbeku",
            "video find maadu",
        ],
        "tenglish": [
            "yt lo paata vetuku",
            "youtube video search",
            "bhajana vanta chudali",
            "video find cheyyi",
        ],
        "manglish": [
            "yt-il paattu thirayu",
            "youtube video search",
            "bhajan paachakam kaananam",
            "video find cheyyu",
        ],
    },
    "yt.captions": {
        "en": [
            "enable youtube subtitles",
            "show words on video",
            "closed captions toggle",
            "CC button youtube",
            "video subtitles",
        ],
        "ta": ["வீடியோ சப்டைட்டில்", "எழுத்துக்கள் காட்ட", "யூடியூப் கேப்ஷன்", "சிசி ஆன் செய்ய"],
        "hi": ["वीडियो पर उपशीर्षक", "सबटाइटल चालू यूट्यूब", "लिखे शब्द दिखाना", "कैप्शन ऑन"],
        "tanglish": [
            "video subtitle podu",
            "cc on panna yt",
            "words bottom-la kaatu",
            "captions show",
        ],
        "hinglish": [
            "video ke neeche likha",
            "yt subtitle chalu",
            "caption dikhao",
            "cc dabana hai",
        ],
        "kn": ["ವಿಡಿಯೋ ಸಬ್ ಟೈಟಲ್", "ಅಕ್ಷರಗಳು ಕಾಣಲು", "YouTube ಕ್ಯಾಪ್ಶನ್", "CC ಆನ್ ಮಾಡಲು"],
        "te": ["వీడియో సబ్ టైటిల్", "అక్షరాలు కనిపించడం", "YouTube క్యాప్షన్", "CC ఆన్ చేయడం"],
        "ml": ["വീഡിയോ സബ്ടൈറ്റിൽ", "അക്ഷരങ്ങൾ കാണിക്കാൻ", "YouTube ക്യാപ്ഷൻ", "CC ഓണാക്കാൻ"],
        "kanglish": [
            "video subtitle haaku",
            "cc on maadi yt",
            "kelage words torisu",
            "captions show",
        ],
        "tenglish": [
            "video subtitle pettu",
            "cc on cheyyi yt",
            "kinda words chupinchu",
            "captions show",
        ],
        "manglish": [
            "video subtitle idu",
            "cc on aakku yt",
            "thazhe words kaanikku",
            "captions show",
        ],
    },
    "yt.subscribe": {
        "en": [
            "follow youtube channel",
            "subscribe button video",
            "save channel updates",
            "join channel youtube",
            "subscribe creator",
        ],
        "ta": ["சேனல் சப்ஸ்கிரைப்", "புதிய வீடியோ வர", "சேனலில் சேர", "சப்ஸ்கிரைப் அழுத்த"],
        "hi": ["यूट्यूब चैनल फॉलो", "सदस्यता लेना चैनल", "नए वीडियो पाना", "चैनल सब्सक्राइब"],
        "tanglish": [
            "channel join panna",
            "subscribe podu yt",
            "indha channel venum",
            "new video notification",
        ],
        "hinglish": [
            "channel jodna yt",
            "subscribe dabao",
            "roz video chahiye",
            "channel pakka karo",
        ],
        "kn": ["ಚಾನೆಲ್ ಸಬ್ಸ್ಕ್ರೈಬ್", "ಹೊಸ ವಿಡಿಯೋ ಬರಲು", "ಚಾನೆಲ್ ಸೇರಲು", "ಸಬ್ಸ್ಕ್ರೈಬ್ ಒತ್ತಲು"],
        "te": [
            "ఛానల్ సబ్స్క్రైబ్",
            "కొత్త వీడియోలు రావడం",
            "ఛానల్ లో చేరడం",
            "సబ్స్క్రైబ్ నొక్కడం",
        ],
        "ml": ["ചാനൽ സബ്സ്ക്രൈബ്", "പുതിയ വീഡിയോ വരാൻ", "ചാനലിൽ ചേരാൻ", "സബ്സ്ക്രൈബ് അമർത്താൻ"],
        "kanglish": [
            "channel join maadu",
            "subscribe haaku yt",
            "ee channel beku",
            "new video notification",
        ],
        "tenglish": [
            "channel join cheyyi",
            "subscribe pettu yt",
            "ee channel kavali",
            "new video notification",
        ],
        "manglish": [
            "channel join cheyyu",
            "subscribe idu yt",
            "ee channel venam",
            "new video notification",
        ],
    },
    "phone.call_contact": {
        "en": [
            "dial phone contact",
            "ring someone saved",
            "call family member",
            "place telephone call",
            "open dialer contacts",
        ],
        "ta": ["நபருக்கு கால் செய்ய", "தொலைபேசி அழைப்பு", "பெயர் தேடி பேச", "டயலர் கால்"],
        "hi": ["सेव नंबर पर कॉल", "फ़ोन मिलाना", "नाम ढूँढकर कॉल", "बात करने के लिए फ़ोन"],
        "tanglish": ["saved name call", "dial panna phone", "veetuku call podu", "contact ring"],
        "hinglish": ["ghar pe phone lagao", "naam se call", "contact milana", "dialer se baat"],
        "kn": ["ಒಬ್ಬರಿಗೆ ಕಾಲ್ ಮಾಡಲು", "ದೂರವಾಣಿ ಕರೆ", "ಹೆಸರು ಹುಡುಕಿ ಮಾತಾಡಲು", "ಡಯಲರ್ ಕಾಲ್"],
        "te": ["ఒకరికి కాల్ చేయడం", "ఫోన్ కాల్", "పేరు వెతికి మాట్లాడటం", "డయలర్ కాల్"],
        "ml": ["ഒരാളെ വിളിക്കാൻ", "ഫോൺ വിളി", "പേര് തിരഞ്ഞ് സംസാരിക്കാൻ", "ഡയലർ കോൾ"],
        "kanglish": ["saved name call", "dial maadu phone", "manege call maadu", "contact ring"],
        "tenglish": ["saved name call", "dial cheyyi phone", "intiki call cheyyi", "contact ring"],
        "manglish": [
            "saved name call",
            "dial cheyyu phone",
            "veettilekku call cheyyu",
            "contact ring",
        ],
    },
    "contacts.save_number": {
        "en": [
            "add phone contact",
            "store new mobile number",
            "create contact card",
            "save caller name",
            "new contact entry",
        ],
        "ta": ["புதிய நம்பர் சேமிக்க", "பெயருடன் எண் சேர்க்க", "கான்டாக்ட் சேவ்", "நம்பர் பதிவு"],
        "hi": ["नया नंबर सेव करना", "नाम डालकर फ़ोन जोड़ना", "संपर्क बनाना", "नंबर लिखकर रखना"],
        "tanglish": [
            "puthu number save",
            "peru pottu number vai",
            "contact add pannu",
            "phonebook save",
        ],
        "hinglish": [
            "naya number likhna",
            "naam save karna phone",
            "contact banana",
            "diary me dalo",
        ],
        "kn": [
            "ಹೊಸ ನಂಬರ್ ಉಳಿಸಲು",
            "ಹೆಸರಿನೊಂದಿಗೆ ನಂಬರ್ ಸೇರಿಸಲು",
            "ಕಾಂಟ್ಯಾಕ್ಟ್ ಸೇವ್",
            "ನಂಬರ್ ಬರೆದಿಡಲು",
        ],
        "te": ["కొత్త నంబర్ దాచడం", "పేరుతో నంబర్ చేర్చడం", "కాంటాక్ట్ సేవ్", "నంబర్ రాసి పెట్టడం"],
        "ml": [
            "പുതിയ നമ്പർ സൂക്ഷിക്കാൻ",
            "പേരോടെ നമ്പർ ചേർക്കാൻ",
            "കോൺടാക്ട് സേവ്",
            "നമ്പർ എഴുതി വെക്കാൻ",
        ],
        "kanglish": [
            "hosa number save",
            "hesaru haaki number idu",
            "contact add maadu",
            "phonebook save",
        ],
        "tenglish": [
            "kotha number save",
            "peru petti number pettu",
            "contact add cheyyi",
            "phonebook save",
        ],
        "manglish": [
            "puthiya number save",
            "peru ittu number vekku",
            "contact add cheyyu",
            "phonebook save",
        ],
    },
    "camera.selfie": {
        "en": [
            "front camera photo",
            "capture selfie picture",
            "snap face photo",
            "switch camera front",
            "take picture self",
        ],
        "ta": ["செல்பி எடுக்க", "முன் கேமரா படம்", "என்னை போட்டோ எடுக்க", "கேமரா திருப்ப"],
        "hi": ["सेल्फी खींचना", "आगे वाले कैमरे से फोटो", "खुद की तस्वीर", "फ्रंट कैमरा"],
        "tanglish": ["mun camera photo", "selfie edu", "en padam edukanum", "front cam click"],
        "hinglish": ["aage camera se pic", "khud ki photo", "selfie lelo", "front camera kholo"],
        "kn": ["ಸೆಲ್ಫಿ ತೆಗೆಯಲು", "ಮುಂದಿನ ಕ್ಯಾಮೆರಾ ಫೋಟೋ", "ನನ್ನ ಫೋಟೋ ತೆಗೆಯಲು", "ಕ್ಯಾಮೆರಾ ತಿರುಗಿಸಲು"],
        "te": ["సెల్ఫీ తీయడం", "ముందు కెమెరా ఫోటో", "నా ఫోటో తీయడం", "కెమెరా తిప్పడం"],
        "ml": ["സെൽഫി എടുക്കാൻ", "മുൻ ക്യാമറ ഫോട്ടോ", "എന്റെ ഫോട്ടോ എടുക്കാൻ", "ക്യാമറ തിരിക്കാൻ"],
        "kanglish": [
            "munde camera photo",
            "selfie tegi",
            "nanna photo tegibeku",
            "front cam click",
        ],
        "tenglish": ["mundu camera photo", "selfie teeyi", "naa photo teeyali", "front cam click"],
        "manglish": [
            "munnile camera photo",
            "selfie edukku",
            "ente photo edukkanam",
            "front cam click",
        ],
    },
    "photos.share_to_whatsapp": {
        "en": [
            "forward gallery photo whatsapp",
            "export picture to chat",
            "photos app share",
            "send saved photo",
            "share album item",
        ],
        "ta": ["படத்தொகுப்பிலிருந்து அனுப்ப", "கேலரி போட்டோ வாட்ஸ்அப்", "சேமித்த படம் ஷேர்", "ஃபோட்டோஸ் ஆப்"],
        "hi": ["गैलरी से व्हाट्सएप भेजना", "पुरानी तस्वीर शेयर", "फोटो ऐप से भेजना", "एल्बम फोटो"],
        "tanglish": [
            "photos app-la irundhu wa",
            "old pic share wa",
            "gallery photo send",
            "share button wa",
        ],
        "hinglish": [
            "purani photo wa bhejo",
            "gallery wali pic",
            "photos se share",
            "album se bhejna",
        ],
        "kn": ["ಗ್ಯಾಲರಿಯಿಂದ ಕಳಿಸಲು", "ಗ್ಯಾಲರಿ ಫೋಟೋ WhatsApp", "ಉಳಿಸಿದ ಫೋಟೋ ಶೇರ್", "ಫೋಟೋಸ್ ಆಪ್"],
        "te": ["గ్యాలరీ నుండి పంపడం", "గ్యాలరీ ఫోటో WhatsApp", "దాచిన ఫోటో షేర్", "ఫోటోస్ యాప్"],
        "ml": [
            "ഗാലറിയിൽ നിന്ന് അയയ്ക്കാൻ",
            "ഗാലറി ഫോട്ടോ WhatsApp",
            "സൂക്ഷിച്ച ഫോട്ടോ ഷെയർ",
            "ഫോട്ടോസ് ആപ്പ്",
        ],
        "kanglish": [
            "photos app-inda wa",
            "haleya pic share wa",
            "gallery photo send",
            "share button wa",
        ],
        "tenglish": [
            "photos app nundi wa",
            "paata pic share wa",
            "gallery photo send",
            "share button wa",
        ],
        "manglish": [
            "photos app-il ninnu wa",
            "pazhaya pic share wa",
            "gallery photo send",
            "share button wa",
        ],
    },
    "maps.directions": {
        "en": [
            "find route maps",
            "navigation directions place",
            "map path to destination",
            "travel route guide",
            "how to reach",
        ],
        "ta": ["வழி காட்ட மேப்ஸ்", "ரூட் பார்க்க", "இடம் செல்லும் வழி", "கூகுள் மேப் வழி"],
        "hi": ["रास्ता देखना मैप्स", "कैसे पहुँचना है रास्ता", "गूगल मैप दिशा", "सफर का रास्ता"],
        "tanglish": [
            "map-la vazhi paaru",
            "route open panna",
            "destination directions",
            "place eppadi poganum",
        ],
        "hinglish": [
            "rasta dikhao maps",
            "kaise jaye jagah",
            "google map chalu",
            "direction batao",
        ],
        "kn": ["ದಾರಿ ತೋರಿಸುವ ಮ್ಯಾಪ್ಸ್", "ರೂಟ್ ನೋಡಲು", "ಜಾಗಕ್ಕೆ ಹೋಗುವ ದಾರಿ", "Google Map ದಾರಿ"],
        "te": ["దారి చూపే మ్యాప్స్", "రూట్ చూడటం", "చోటుకు వెళ్ళే దారి", "Google Map దారి"],
        "ml": ["വഴി കാണിക്കുന്ന മാപ്സ്", "റൂട്ട് കാണാൻ", "സ്ഥലത്തേക്കുള്ള വഴി", "Google Map വഴി"],
        "kanglish": [
            "map-alli daari nodu",
            "route open maadu",
            "destination directions",
            "jaaga hege hogodu",
        ],
        "tenglish": [
            "map lo daari chudu",
            "route open cheyyi",
            "destination directions",
            "place ela vellali",
        ],
        "manglish": [
            "map-il vazhi nokku",
            "route open aakku",
            "destination directions",
            "sthalathu engane pokum",
        ],
    },
    "play.update_apps": {
        "en": [
            "update outdated apps",
            "play store app updates",
            "upgrade phone applications",
            "install new versions",
            "update all apps",
        ],
        "ta": ["ஆப் அப்டேட் செய்ய", "பிளே ஸ்டோர் புதுப்பிக்க", "எல்லா ஆப்களும் அப்டேட்", "புதிய பதிப்பு"],
        "hi": ["ऐप अपडेट करना", "प्ले स्टोर से नया वर्जन", "सभी ऐप ताजा करना", "अपडेट लगाओ"],
        "tanglish": [
            "apps update podu",
            "playstore-la update",
            "ellam latest aaku",
            "new version install",
        ],
        "hinglish": [
            "sabhi app update karo",
            "play store kholo update",
            "naya version dalo",
            "app purana ho gaya",
        ],
        "kn": ["ಆಪ್ ಅಪ್ಡೇಟ್ ಮಾಡಲು", "ಪ್ಲೇ ಸ್ಟೋರ್ ಅಪ್ಡೇಟ್", "ಎಲ್ಲಾ ಆಪ್ ಅಪ್ಡೇಟ್", "ಹೊಸ ಆವೃತ್ತಿ"],
        "te": [
            "యాప్ అప్డేట్ చేయడం",
            "ప్లే స్టోర్ అప్డేట్",
            "అన్ని యాప్స్ అప్డేట్",
            "కొత్త వెర్షన్",
        ],
        "ml": [
            "ആപ്പ് അപ്ഡേറ്റ് ചെയ്യാൻ",
            "പ്ലേ സ്റ്റോർ അപ്ഡേറ്റ്",
            "എല്ലാ ആപ്പും അപ്ഡേറ്റ്",
            "പുതിയ പതിപ്പ്",
        ],
        "kanglish": [
            "apps update haaku",
            "playstore-alli update",
            "ella latest maadu",
            "new version install",
        ],
        "tenglish": [
            "apps update pettu",
            "playstore lo update",
            "anni latest cheyyi",
            "new version install",
        ],
        "manglish": [
            "apps update idu",
            "playstore-il update",
            "ellam latest aakku",
            "new version install",
        ],
    },
    "sys.captions_size": {
        "en": [
            "larger screen captions",
            "subtitle font size",
            "accessibility caption style",
            "bigger phone subtitles",
            "text under videos",
        ],
        "ta": ["சப்டைட்டில் எழுத்து பெரிதாக்க", "கேப்ஷன் அளவு", "வீடியோ கீழ் எழுத்து", "அணுகல்தன்மை சப்டைட்டில்"],
        "hi": ["कैप्शन अक्षर बड़ा", "सबटाइटल फ़ॉन्ट साइज", "पहुंच कैप्शन सेटिंग", "बड़े अक्षर उपशीर्षक"],
        "tanglish": [
            "caption letters perusa",
            "subtitle text size",
            "accessibility captions",
            "chinna subtitle perusa",
        ],
        "hinglish": [
            "caption size bada karo",
            "subtitle ke akshar",
            "video likhavat badi",
            "accessibility caption",
        ],
        "kn": [
            "ಸಬ್ ಟೈಟಲ್ ಅಕ್ಷರ ದೊಡ್ಡದು",
            "ಕ್ಯಾಪ್ಶನ್ ಗಾತ್ರ",
            "ವಿಡಿಯೋ ಕೆಳಗಿನ ಅಕ್ಷರ",
            "ಆಕ್ಸೆಸಿಬಿಲಿಟಿ ಸಬ್ ಟೈಟಲ್",
        ],
        "te": [
            "సబ్ టైటిల్ అక్షరాలు పెద్దవి",
            "క్యాప్షన్ సైజు",
            "వీడియో కింద అక్షరాలు",
            "యాక్సెసిబిలిటీ సబ్ టైటిల్",
        ],
        "ml": [
            "സബ്ടൈറ്റിൽ അക്ഷരം വലുതാക്കാൻ",
            "ക്യാപ്ഷൻ വലിപ്പം",
            "വീഡിയോയുടെ താഴെയുള്ള അക്ഷരം",
            "ആക്സസിബിലിറ്റി സബ്ടൈറ്റിൽ",
        ],
        "kanglish": [
            "caption akshara dodda",
            "subtitle text size",
            "accessibility captions",
            "chikka subtitle dodda",
        ],
        "tenglish": [
            "caption aksharalu pedda",
            "subtitle text size",
            "accessibility captions",
            "chinna subtitle pedda",
        ],
        "manglish": [
            "caption aksharam valuthu",
            "subtitle text size",
            "accessibility captions",
            "cheriya subtitle valuthu",
        ],
    },
}

_BUCKET_FRAMES: dict[str, list[str]] = {
    "en": [
        "How do I {stem}",
        "Help me {stem}",
        "Show me how to {stem}",
        "Can you guide me to {stem}",
        "Where is the option for {stem}",
        "Please help with {stem}",
        "I want to {stem}",
        "Walk me through {stem}",
        "Steps for {stem}",
        "Guide me on {stem}",
        "Quick way to {stem}",
        "Tell me where to tap for {stem}",
    ],
    "ta": [
        "எப்படி {stem}",
        "தயவுசெய்து {stem} உதவுங்கள்",
        "{stem} வழி காட்டுங்கள்",
        "{stem} எங்கே உள்ளது",
        "நான் {stem} வேண்டும்",
        "{stem} எப்படி செய்வது",
        "படிப்படியாக {stem} சொல்லுங்கள்",
        "{stem} உதவி செய்யுங்கள்",
        "{stem} செட்டிங் காட்டு",
        "{stem} கற்றுக்கொடுங்கள்",
        "இப்போது {stem} உதவு",
        "சரியான இடம் {stem}",
    ],
    "hi": [
        "कैसे {stem}",
        "कृपया {stem} में मदद करें",
        "{stem} का तरीका बताइए",
        "{stem} कहाँ मिलेगा",
        "मुझे {stem} है",
        "{stem} सिखाइए",
        "कदम दर कदम {stem} बताओ",
        "{stem} के लिए कहाँ दबाएँ",
        "अभी {stem} दिखाओ",
        "{stem} सेटिंग खोलो",
        "{stem} समझाइए",
        "आसानी से {stem}",
    ],
    "tanglish": [
        "epdi {stem}",
        "konjam {stem} help pannunga",
        "{stem} vazhi kaatu",
        "{stem} enga irukku",
        "enakku {stem} venum",
        "{stem} step by step sollu",
        "please {stem} pannanum",
        "{stem} setting open pannu",
        "eppadi {stem} seiyuradhu",
        "inga {stem} tap pannanum",
        "seekiram {stem} sollu",
        "simple-a {stem}",
    ],
    "hinglish": [
        "kaise {stem}",
        "thoda {stem} madad karo",
        "{stem} ka rasta dikhao",
        "{stem} kahan milega",
        "mujhe {stem} hai",
        "step by step {stem} batao",
        "please {stem} karna hai",
        "{stem} wala option kholo",
        "abhi {stem} sikhao",
        "kahan dabana hai {stem}",
        "aasaan tarika {stem}",
        "jaldi {stem} bataiye",
    ],
    "kn": [
        "{stem} ಹೇಗೆ",
        "ದಯವಿಟ್ಟು {stem} ಸಹಾಯ ಮಾಡಿ",
        "{stem} ದಾರಿ ತೋರಿಸಿ",
        "{stem} ಎಲ್ಲಿದೆ",
        "ನನಗೆ {stem} ಬೇಕು",
        "{stem} ಹೇಗೆ ಮಾಡುವುದು",
        "ಹಂತ ಹಂತವಾಗಿ {stem} ಹೇಳಿ",
        "{stem} ಸೆಟ್ಟಿಂಗ್ ತೋರಿಸಿ",
        "{stem} ಕಲಿಸಿ",
        "ಈಗ {stem} ಸಹಾಯ ಮಾಡಿ",
        "{stem} ಎಲ್ಲಿ ಒತ್ತಬೇಕು",
        "ಸುಲಭವಾಗಿ {stem}",
    ],
    "te": [
        "{stem} ఎలా",
        "దయచేసి {stem} సహాయం చేయండి",
        "{stem} దారి చూపించండి",
        "{stem} ఎక్కడ ఉంది",
        "నాకు {stem} కావాలి",
        "{stem} ఎలా చేయాలి",
        "ఒక్కో స్టెప్ గా {stem} చెప్పండి",
        "{stem} సెట్టింగ్ చూపించండి",
        "{stem} నేర్పించండి",
        "ఇప్పుడు {stem} సహాయం చేయండి",
        "{stem} కోసం ఎక్కడ నొక్కాలి",
        "సులభంగా {stem}",
    ],
    "ml": [
        "{stem} എങ്ങനെ",
        "ദയവായി {stem} സഹായിക്കൂ",
        "{stem} വഴി കാണിക്കൂ",
        "{stem} എവിടെയാണ്",
        "എനിക്ക് {stem} വേണം",
        "{stem} എങ്ങനെ ചെയ്യാം",
        "ഓരോ സ്റ്റെപ്പായി {stem} പറഞ്ഞുതരൂ",
        "{stem} സെറ്റിംഗ് കാണിക്കൂ",
        "{stem} പഠിപ്പിക്കൂ",
        "ഇപ്പോൾ {stem} സഹായിക്കൂ",
        "{stem} എവിടെ അമർത്തണം",
        "എളുപ്പത്തിൽ {stem}",
    ],
    "kanglish": [
        "hege {stem}",
        "swalpa {stem} help maadi",
        "{stem} daari torisi",
        "{stem} elli ide",
        "nanage {stem} beku",
        "{stem} step by step heli",
        "please {stem} maadbeku",
        "{stem} setting open maadi",
        "hege {stem} maadodu",
        "elli {stem} ottabeku",
        "bega {stem} heli",
        "simple-aagi {stem}",
    ],
    "tenglish": [
        "ela {stem}",
        "konchem {stem} help cheyyandi",
        "{stem} daari chupinchandi",
        "{stem} ekkada undi",
        "naaku {stem} kavali",
        "{stem} step by step cheppandi",
        "please {stem} cheyyali",
        "{stem} setting open cheyyandi",
        "ela {stem} cheyyali",
        "ekkada {stem} nokkali",
        "twaraga {stem} cheppandi",
        "easy ga {stem}",
    ],
    "manglish": [
        "engane {stem}",
        "onnu {stem} help cheyyu",
        "{stem} vazhi kaanikku",
        "{stem} evide aanu",
        "enikku {stem} venam",
        "{stem} step by step parayu",
        "please {stem} cheyyanam",
        "{stem} setting open aakku",
        "engane {stem} cheyyam",
        "evide {stem} amarthanam",
        "pettennu {stem} parayu",
        "eluppathil {stem}",
    ],
}


def _norm_key(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _safe_candidate(s: str) -> bool:
    return bool(s.strip()) and not is_runtime_placeholder(s) and detect_pii_reason(s) is None


def expand_task_utterances(
    task: SeedTask,
    *,
    per_bucket: int = 10,
) -> dict[str, list[str]]:
    """
    Generate >= `per_bucket` synthetic utterances per bucket (see BUCKETS)
    for `task`, strictly excluding every original held-out utterance in `task.utterances`
    so zero eval leakage occurs. Never touches UI menu labels.
    """
    held_out_raw = [u for bucket in BUCKETS for u in getattr(task.utterances, bucket)]
    held_out_norm = {_norm_key(u) for u in held_out_raw if u.strip()}

    topic_map = _TASK_CONCEPTS.get(task.id, {})
    goal_words = re.sub(r"\([^)]*\)", "", task.goal_en).strip().lower()
    app_label = task.app.replace("_", " ")

    out: dict[str, list[str]] = {b: [] for b in BUCKETS}
    for bucket in BUCKETS:
        stems = list(topic_map.get(bucket, []))
        if not stems:
            stems = [goal_words, f"{app_label} {goal_words}"]
        seen: set[str] = set()
        candidates: list[str] = []

        # Combine each stem with frames + standalone stems until we clear per_bucket safely
        for frame in _BUCKET_FRAMES[bucket]:
            for stem in stems:
                phrase = frame.format(stem=stem).strip()
                k = _norm_key(phrase)
                if k in held_out_norm or k in seen or not _safe_candidate(phrase):
                    continue
                seen.add(k)
                candidates.append(phrase)
                if len(candidates) >= per_bucket:
                    break
            if len(candidates) >= per_bucket:
                break

        # Ensure standalone diverse stems / goal fallbacks are also present up to per_bucket
        if len(candidates) < per_bucket:
            for stem in [*stems, goal_words]:
                k = _norm_key(stem)
                if k not in held_out_norm and k not in seen and _safe_candidate(stem):
                    seen.add(k)
                    candidates.append(stem)
                if len(candidates) >= per_bucket:
                    break

        out[bucket] = candidates[:per_bucket]

    return out


async def populate_synthetic_utterances(
    db: AsyncSession,
    *,
    seed_path: Path = DEFAULT_SEED_PATH,
    per_bucket: int = 10,
) -> int:
    """
    Write expanded synthetic_utterances_json onto matching seed/human destinations.
    Strictly preserves NavEdge UI labels & never writes held-out seed utterances as synthetic.
    """
    seed = load_kb_seed(seed_path)
    by_task_id = {t.id: expand_task_utterances(t, per_bucket=per_bucket) for t in seed.tasks}
    res = await db.execute(
        select(NavDestinationRow).where(NavDestinationRow.seed_task_id.is_not(None))
    )
    updated = 0
    for dest in res.scalars().all():
        if dest.seed_task_id and dest.seed_task_id in by_task_id:
            dest.synthetic_utterances_json = json.dumps(
                by_task_id[dest.seed_task_id], ensure_ascii=False
            )
            updated += 1
    await db.flush()
    return updated
