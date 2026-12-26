"""What Saarthi says when an action run ends, in every language."""
from __future__ import annotations

# Localized messages. ta_mixed is romanized Tamil.
_MSG: dict[str, dict[str, str]] = {
    "done": {
        "en": "Done.",
        "ta": "முடிந்தது.",
        "ta_mixed": "Mudinjidhu.",
        "hi": "हो गया।",
        "kn": "ಆಯಿತು.",
        "te": "అయిపోయింది.",
        "ml": "കഴിഞ്ഞു.",
    },
    "stopped": {
        "en": "Stopped.",
        "ta": "நிறுத்திவிட்டேன்.",
        "ta_mixed": "Niruthitten.",
        "hi": "रोक दिया।",
        "kn": "ನಿಲ್ಲಿಸಿದೆ.",
        "te": "ఆపేశాను.",
        "ml": "നിർത്തി.",
    },
    "budget": {
        "en": "This is taking too many steps. I stopped so you can check.",
        "ta": "இதற்கு அதிக படிகள் ஆகிறது. நீங்கள் பார்க்க நிறுத்தினேன்.",
        "ta_mixed": "Romba steps aagudhu. Neenga paarkka niruthinen.",
        "hi": "इसमें बहुत कदम लग रहे हैं। आप देख सकें, इसलिए रुक गया।",
        "kn": "ಇದಕ್ಕೆ ತುಂಬಾ ಹಂತಗಳು ಆಗುತ್ತಿವೆ. ನೀವು ನೋಡಲು ನಿಲ್ಲಿಸಿದೆ.",
        "te": "దీనికి చాలా అడుగులు పడుతున్నాయి. మీరు చూడటానికి ఆపాను.",
        "ml": "ഇതിന് ഒരുപാട് ഘട്ടങ്ങൾ വേണ്ടിവരുന്നു. നിങ്ങൾ നോക്കാൻ നിർത്തി.",
    },
    "loop": {
        "en": "The screen is not changing. I stopped so you can check.",
        "ta": "திரை மாறவில்லை. நீங்கள் பார்க்க நிறுத்தினேன்.",
        "ta_mixed": "Screen maaralai. Neenga paarkka niruthinen.",
        "hi": "स्क्रीन नहीं बदल रही। आप देख सकें, इसलिए रुक गया।",
        "kn": "ಪರದೆ ಬದಲಾಗುತ್ತಿಲ್ಲ. ನೀವು ನೋಡಲು ನಿಲ್ಲಿಸಿದೆ.",
        "te": "స్క్రీన్ మారడం లేదు. మీరు చూడటానికి ఆపాను.",
        "ml": "സ്ക്രീൻ മാറുന്നില്ല. നിങ്ങൾ നോക്കാൻ നിർത്തി.",
    },
    "unknown": {
        "en": "I am not sure the last step happened. Please look at the screen.",
        "ta": "கடைசி படி நடந்ததா என்று தெரியவில்லை. திரையைப் பாருங்கள்.",
        "ta_mixed": "Kadaisi step nadandhudha-nu theriyala. Screen-a paarunga.",
        "hi": "पता नहीं आख़िरी कदम हुआ या नहीं। कृपया स्क्रीन देखें।",
        "kn": "ಕೊನೆಯ ಹಂತ ಆಯಿತೇ ಗೊತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಪರದೆ ನೋಡಿ.",
        "te": "చివరి అడుగు జరిగిందో లేదో తెలియదు. దయచేసి స్క్రీన్ చూడండి.",
        "ml": "അവസാന ഘട്ടം നടന്നോ എന്ന് ഉറപ്പില്ല. ദയവായി സ്ക്രീൻ നോക്കൂ.",
    },
    # NEEDS NATIVE REVIEW: every line except English. {x} is the name of a setting or an app.
    "setting_locked": {
        "en": "The phone does not let {x} be changed now. Power saving may be on. "
              "Please check that first.",
        "ta": "{x} இப்போது மாற்ற முடியாதபடி உள்ளது. பவர் சேவிங் ஆன் ஆக இருக்கலாம். முதலில் அதைப் பாருங்கள்.",
        "ta_mixed": "{x} ippo maatha mudiyala. Power saving on-la irukkalaam. Mudhalla adha paarunga.",
        "hi": "फ़ोन अभी {x} बदलने नहीं दे रहा। शायद पावर सेविंग चालू है। पहले उसे देखिए।",
        "kn": "ಫೋನ್ ಈಗ {x} ಬದಲಿಸಲು ಬಿಡುತ್ತಿಲ್ಲ. ಪವರ್ ಸೇವಿಂಗ್ ಆನ್ ಇರಬಹುದು. ಮೊದಲು ಅದನ್ನು ನೋಡಿ.",
        "te": "ఫోన్ ఇప్పుడు {x} మార్చనివ్వడం లేదు. పవర్ సేవింగ్ ఆన్‌లో ఉండవచ్చు. ముందు అది చూడండి.",
        "ml": "ഫോൺ ഇപ്പോൾ {x} മാറ്റാൻ അനുവദിക്കുന്നില്ല. പവർ സേവിംഗ് ഓണായിരിക്കാം. ആദ്യം അത് നോക്കൂ.",
    },
    "screen_hidden": {
        "en": "I cannot read most of this page, so I stopped here. Please go on yourself.",
        "ta": "இந்தப் பக்கத்தின் பெரும்பகுதியை என்னால் படிக்க முடியவில்லை, அதனால் நிறுத்தினேன். நீங்களே தொடருங்கள்.",
        "ta_mixed": "Indha page-la niraiya enakku padikka mudiyala, adhanaala niruthinen. "
                    "Neengale thodarunga.",
        "hi": "इस पेज का ज़्यादातर हिस्सा मैं पढ़ नहीं पा रहा, इसलिए रुक गया। आगे आप ख़ुद कीजिए।",
        "kn": "ಈ ಪುಟದ ಹೆಚ್ಚಿನ ಭಾಗ ನನಗೆ ಓದಲಾಗುತ್ತಿಲ್ಲ, ಆದ್ದರಿಂದ ನಿಲ್ಲಿಸಿದೆ. ನೀವೇ ಮುಂದುವರಿಸಿ.",
        "te": "ఈ పేజీలో చాలా భాగం నేను చదవలేకపోతున్నాను, అందుకే ఆపాను. మీరే కొనసాగించండి.",
        "ml": "ഈ പേജിന്റെ കൂടുതൽ ഭാഗവും എനിക്ക് വായിക്കാനാവുന്നില്ല, അതിനാൽ നിർത്തി. നിങ്ങൾ തന്നെ തുടരൂ.",
    },
    # NEEDS NATIVE REVIEW: every line except English.
    "no_helper": {
        "en": "I cannot think right now, because my online helper does not answer. Please try again later.",
        "ta": "என் இணைய உதவி இப்போது பதில் தரவில்லை. பிறகு மீண்டும் முயற்சி செய்யுங்கள்.",
        "ta_mixed": "En online help ippo badhil tharala. Appuram marupadi try pannunga.",
        "hi": "मेरी ऑनलाइन मदद अभी जवाब नहीं दे रही। थोड़ी देर बाद फिर कोशिश कीजिए।",
        "kn": "ನನ್ನ ಆನ್‌ಲೈನ್ ಸಹಾಯ ಈಗ ಉತ್ತರಿಸುತ್ತಿಲ್ಲ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
        "te": "నా ఆన్‌లైన్ సహాయం ఇప్పుడు స్పందించడం లేదు. కాసేపటి తర్వాత మళ్ళీ ప్రయత్నించండి.",
        "ml": "എന്റെ ഓൺലൈൻ സഹായം ഇപ്പോൾ മറുപടി തരുന്നില്ല. പിന്നീട് വീണ്ടും ശ്രമിക്കൂ.",
    },
    "app_did_not_open": {
        "en": "{x} did not open, so I stopped here.",
        "ta": "{x} திறக்கவில்லை, அதனால் இங்கே நிறுத்தினேன்.",
        "ta_mixed": "{x} open aagala, adhanaala inga niruthinen.",
        "hi": "{x} नहीं खुला, इसलिए मैं यहीं रुक गया।",
        "kn": "{x} ತೆರೆಯಲಿಲ್ಲ, ಆದ್ದರಿಂದ ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿದೆ.",
        "te": "{x} తెరుచుకోలేదు, అందుకే ఇక్కడ ఆపాను.",
        "ml": "{x} തുറന്നില്ല, അതിനാൽ ഇവിടെ നിർത്തി.",
    },
    # NEEDS NATIVE REVIEW: every line except English.
    "no_fares": {
        "en": "The prices have not come up yet, so I stopped here. Please wait a little and look.",
        "ta": "விலைகள் இன்னும் வரவில்லை, அதனால் இங்கே நிறுத்தினேன். சிறிது காத்திருந்து பாருங்கள்.",
        "ta_mixed": "Vilai innum varala, adhanaala inga niruthinen. Konjam wait panni paarunga.",
        "hi": "दाम अभी नहीं आए हैं, इसलिए मैं यहीं रुक गया। थोड़ा रुककर देखिए।",
        "kn": "ಬೆಲೆಗಳು ಇನ್ನೂ ಬಂದಿಲ್ಲ, ಆದ್ದರಿಂದ ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿದೆ. ಸ್ವಲ್ಪ ಕಾದು ನೋಡಿ.",
        "te": "ధరలు ఇంకా రాలేదు, అందుకే ఇక్కడ ఆపాను. కాసేపు ఆగి చూడండి.",
        "ml": "നിരക്കുകൾ ഇതുവരെ വന്നിട്ടില്ല, അതിനാൽ ഇവിടെ നിർത്തി. അൽപം കാത്തിരുന്ന് നോക്കൂ.",
    },
    "refused": {
        "en": "I will not do this step. Please do it yourself if you want to.",
        "ta": "இந்த படியை நான் செய்ய மாட்டேன். வேண்டுமானால் நீங்களே செய்யுங்கள்.",
        "ta_mixed": "Indha step naan seiya maatten. Venumna neengale seiyunga.",
        "hi": "यह कदम मैं नहीं करूँगा। चाहें तो आप ख़ुद करें।",
        "kn": "ಈ ಹಂತವನ್ನು ನಾನು ಮಾಡುವುದಿಲ್ಲ. ಬೇಕಿದ್ದರೆ ನೀವೇ ಮಾಡಿ.",
        "te": "ఈ అడుగు నేను చేయను. కావాలంటే మీరే చేయండి.",
        "ml": "ഈ ഘട്ടം ഞാൻ ചെയ്യില്ല. വേണമെങ്കിൽ നിങ്ങൾ തന്നെ ചെയ്യൂ.",
    },
    # NEEDS NATIVE REVIEW: every line except English.
    "final_button": {
        "en": "I stopped here. Please check everything, then press the last button yourself.",
        "ta": "இங்கே நிறுத்திவிட்டேன். எல்லாவற்றையும் சரிபார்த்து, கடைசி பட்டனை நீங்களே அழுத்துங்கள்.",
        "ta_mixed": "Inga niruthitten. Ellaam check pannitu, kadaisi button-a neengale "
                    "press pannunga.",
        "hi": "मैं यहीं रुक गया। सब कुछ जाँचकर आख़िरी बटन आप ख़ुद दबाएँ।",
        "kn": "ಇಲ್ಲಿಗೆ ನಿಲ್ಲಿಸಿದೆ. ಎಲ್ಲವನ್ನೂ ಪರಿಶೀಲಿಸಿ, ಕೊನೆಯ ಬಟನ್ ನೀವೇ ಒತ್ತಿ.",
        "te": "ఇక్కడ ఆపాను. అన్నీ సరిచూసుకుని, చివరి బటన్ మీరే నొక్కండి.",
        "ml": "ഇവിടെ നിർത്തി. എല്ലാം പരിശോധിച്ച് അവസാന ബട്ടൺ നിങ്ങൾ തന്നെ അമർത്തൂ.",
    },
    # NEEDS NATIVE REVIEW: every line except English.
    "ride_options": {
        "en": "Here are the rides and their prices. Please choose one and book it yourself.",
        "ta": "பயணங்களும் விலைகளும் இங்கே உள்ளன. ஒன்றைத் தேர்ந்தெடுத்து நீங்களே பதிவு செய்யுங்கள்.",
        "ta_mixed": "Ride-um vilaiyum inga irukku. Onna select panni neengale book pannunga.",
        "hi": "यहाँ सवारियाँ और उनके दाम हैं। एक चुनकर आप ख़ुद बुक कीजिए।",
        "kn": "ಸವಾರಿಗಳು ಮತ್ತು ಅವುಗಳ ಬೆಲೆ ಇಲ್ಲಿವೆ. ಒಂದನ್ನು ಆರಿಸಿ ನೀವೇ ಬುಕ್ ಮಾಡಿ.",
        "te": "రైడ్‌లు, వాటి ధరలు ఇక్కడ ఉన్నాయి. ఒకటి ఎంచుకుని మీరే బుక్ చేయండి.",
        "ml": "യാത്രകളും അവയുടെ നിരക്കും ഇവിടെയുണ്ട്. ഒന്ന് തിരഞ്ഞെടുത്ത് നിങ്ങൾ തന്നെ ബുക്ക് ചെയ്യൂ.",
    },
    # NEEDS NATIVE REVIEW: every line except English.
    "check_place": {
        "en": "I do not see {place} on this page, so please check where the ride goes first.",
        "ta": "இந்தப் பக்கத்தில் {place} தெரியவில்லை. பயணம் எங்கே போகிறது என்று முதலில் பாருங்கள்.",
        "ta_mixed": "Indha page-la {place} theriyala. Ride enga pogudhunu mudhalla paarunga.",
        "hi": "इस पेज पर {place} नहीं दिख रहा। पहले देख लीजिए कि सवारी कहाँ जाएगी।",
        "kn": "ಈ ಪುಟದಲ್ಲಿ {place} ಕಾಣುತ್ತಿಲ್ಲ. ಸವಾರಿ ಎಲ್ಲಿಗೆ ಹೋಗುತ್ತದೆ ಎಂದು ಮೊದಲು ನೋಡಿ.",
        "te": "ఈ పేజీలో {place} కనిపించడం లేదు. రైడ్ ఎక్కడికి వెళ్తుందో ముందు చూడండి.",
        "ml": "ഈ പേജിൽ {place} കാണുന്നില്ല. യാത്ര എങ്ങോട്ടാണെന്ന് ആദ്യം നോക്കൂ.",
    },
    "call_button": {
        "en": "The number is ready. Press the green call button yourself.",
        "ta": "எண் தயார். பச்சை அழைப்பு பொத்தானை நீங்களே அழுத்துங்கள்.",
        "ta_mixed": "Number ready. Pachai call button-a neengale amukkunga.",
        "hi": "नंबर तैयार है। हरा कॉल बटन आप ख़ुद दबाएँ।",
        "kn": "ನಂಬರ್ ಸಿದ್ಧ. ಹಸಿರು ಕರೆ ಬಟನ್ ನೀವೇ ಒತ್ತಿ.",
        "te": "నంబర్ సిద్ధంగా ఉంది. ఆకుపచ్చ కాల్ బటన్ మీరే నొక్కండి.",
        "ml": "നമ്പർ തയ്യാർ. പച്ച കോൾ ബട്ടൺ നിങ്ങൾ തന്നെ അമർത്തൂ.",
    },
    # NEEDS NATIVE REVIEW: both email lines, except English.
    "email_ready": {
        "en": "Your email is ready. Please check the address, then tap Send.",
        "ta": "உங்கள் மின்னஞ்சல் தயார். முகவரியைச் சரிபார்த்து, பிறகு Send தொடுங்கள்.",
        "ta_mixed": "Unga email ready. Address-a check pannittu, Send thodunga.",
        "hi": "आपका ईमेल तैयार है। पता जाँच लें, फिर Send दबाएँ।",
        "kn": "ನಿಮ್ಮ ಇಮೇಲ್ ಸಿದ್ಧ. ವಿಳಾಸ ಪರಿಶೀಲಿಸಿ, ನಂತರ Send ಒತ್ತಿ.",
        "te": "మీ ఈమెయిల్ సిద్ధంగా ఉంది. చిరునామా చూసుకుని, తర్వాత Send నొక్కండి.",
        "ml": "നിങ്ങളുടെ ഇമെയിൽ തയ്യാർ. വിലാസം പരിശോധിച്ച് Send അമർത്തൂ.",
    },
    "email_no_address": {
        "en": "Your email is ready, but it has no address yet. Please type the address, then tap Send.",
        "ta": "உங்கள் மின்னஞ்சல் தயார், ஆனால் முகவரி இல்லை. முகவரியை எழுதி, பிறகு Send தொடுங்கள்.",
        "ta_mixed": "Unga email ready, aana address illa. Address type pannittu, Send thodunga.",
        "hi": "आपका ईमेल तैयार है, पर पता नहीं लिखा है। पता लिखें, फिर Send दबाएँ।",
        "kn": "ನಿಮ್ಮ ಇಮೇಲ್ ಸಿದ್ಧ, ಆದರೆ ವಿಳಾಸ ಇಲ್ಲ. ವಿಳಾಸ ಬರೆದು, ನಂತರ Send ಒತ್ತಿ.",
        "te": "మీ ఈమెయిల్ సిద్ధంగా ఉంది, కానీ చిరునామా లేదు. చిరునామా రాసి, తర్వాత Send నొక్కండి.",
        "ml": "നിങ്ങളുടെ ഇമെയിൽ തയ്യാർ, പക്ഷേ വിലാസമില്ല. വിലാസം എഴുതി Send അമർത്തൂ.",
    },
    "denied": {
        "en": "Okay, I did not do it.",
        "ta": "சரி, நான் அதைச் செய்யவில்லை.",
        "ta_mixed": "Sari, naan adha seiyala.",
        "hi": "ठीक है, मैंने यह नहीं किया।",
        "kn": "ಸರಿ, ನಾನು ಅದನ್ನು ಮಾಡಲಿಲ್ಲ.",
        "te": "సరే, నేను అది చేయలేదు.",
        "ml": "ശരി, ഞാൻ അത് ചെയ്തില്ല.",
    },
    "failed": {
        "en": "I could not finish this. Shall I guide you instead?",
        "ta": "இதை என்னால் முடிக்க முடியவில்லை. உங்களுக்கு வழிகாட்டட்டுமா?",
        "ta_mixed": "Idha mudikka mudiyala. Ungalukku vazhi kaattattuma?",
        "hi": "मैं इसे पूरा नहीं कर पाया। क्या मैं आपको रास्ता दिखाऊँ?",
        "kn": "ಇದನ್ನು ಮುಗಿಸಲು ಆಗಲಿಲ್ಲ. ನಿಮಗೆ ದಾರಿ ತೋರಿಸಲೇ?",
        "te": "ఇది పూర్తి చేయలేకపోయాను. మీకు దారి చూపించనా?",
        "ml": "ഇത് പൂർത്തിയാക്കാൻ കഴിഞ്ഞില്ല. പകരം വഴി കാണിക്കട്ടെ?",
    },
    "acting": {
        "en": "Doing it now.",
        "ta": "இப்போது செய்கிறேன்.",
        "ta_mixed": "Ippo seiren.",
        "hi": "अभी करता हूँ।",
        "kn": "ಈಗ ಮಾಡುತ್ತೇನೆ.",
        "te": "ఇప్పుడే చేస్తున్నాను.",
        "ml": "ഇപ്പോൾ ചെയ്യുന്നു.",
    },
    "emergency": {
        "en": "For an emergency, please call 112 yourself now.",
        "ta": "அவசரத்திற்கு, இப்போதே நீங்களே 112-ஐ அழையுங்கள்.",
        "ta_mixed": "Avasaram-na, ippove neengale 112-ai call pannunga.",
        "hi": "आपातकाल में, अभी ख़ुद 112 पर कॉल करें।",
        "kn": "ತುರ್ತು ಸ್ಥಿತಿಯಲ್ಲಿ, ಈಗಲೇ ನೀವೇ 112 ಗೆ ಕರೆ ಮಾಡಿ.",
        "te": "అత్యవసరమైతే, ఇప్పుడే మీరే 112 కి కాల్ చేయండి.",
        "ml": "അടിയന്തരമാണെങ്കിൽ, ഇപ്പോൾ തന്നെ നിങ്ങൾ 112 വിളിക്കൂ.",
    },
    "confirm": {
        "en": "Shall I do this?",
        "ta": "இதைச் செய்யட்டுமா?",
        "ta_mixed": "Idha seiyattuma?",
        "hi": "क्या मैं यह करूँ?",
        "kn": "ಇದನ್ನು ಮಾಡಲೇ?",
        "te": "ఇది చేయనా?",
        "ml": "ഇത് ചെയ്യട്ടെ?",
    },
}


def msg(code: str, language: str) -> str:
    table = _MSG.get(code, _MSG["failed"])
    return table.get(language) or table["en"]
