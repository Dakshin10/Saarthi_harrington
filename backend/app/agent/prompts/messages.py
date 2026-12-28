"""Filler, error, and Guided Mode message catalogue (<= 15 words).

English, Tamil (+ Tanglish), Hindi, Kannada, Telugu, Malayalam.
"""
from __future__ import annotations

MESSAGE_CATALOGUE: dict[str, dict[str, dict[str, str]]] = {
    "filler_slow_path": {
        "ta_mixed": {
            "speech": "Oru nimisham, paakuren…",
            "caption": "One moment, checking…",
        },
        "ta": {
            "speech": "ஒரு நிமிடம், பார்க்கிறேன்…",
            "caption": "ஒரு நிமிடம், பார்க்கிறேன்…",
        },
        "en": {
            "speech": "One moment, let me check…",
            "caption": "One moment, checking…",
        },
        "hi": {
            "speech": "एक मिनट, देख रहा हूँ…",
            "caption": "एक मिनट, जाँच रहा हूँ…",
        },
        "kn": {
            "speech": "ಒಂದು ನಿಮಿಷ, ನೋಡುತ್ತೇನೆ…",
            "caption": "ಒಂದು ನಿಮಿಷ, ನೋಡುತ್ತೇನೆ…",
        },
        "te": {
            "speech": "ఒక్క నిమిషం, చూస్తున్నాను…",
            "caption": "ఒక్క నిమిషం, చూస్తున్నాను…",
        },
        "ml": {
            "speech": "ഒരു നിമിഷം, നോക്കുന്നു…",
            "caption": "ഒരു നിമിഷം, നോക്കുന്നു…",
        },
    },
    "network_error": {
        "ta_mixed": {
            "speech": "Internet konjam slow-a irukku. Thirumba muyarchi pannunga.",
            "caption": "Network is slow. Please try again.",
        },
        "ta": {
            "speech": "இணையம் மெதுவாக உள்ளது. மீண்டும் முயற்சிக்கவும்.",
            "caption": "இணையம் மெதுவாக உள்ளது. மீண்டும் முயற்சிக்கவும்.",
        },
        "en": {
            "speech": "The network is slow. Please try again.",
            "caption": "Network is slow. Please try again.",
        },
        "hi": {
            "speech": "इंटरनेट थोड़ा धीमा है। कृपया फिर से कोशिश करें।",
            "caption": "इंटरनेट धीमा है। फिर से कोशिश करें।",
        },
        "kn": {
            "speech": "ಇಂಟರ್ನೆಟ್ ನಿಧಾನವಾಗಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
            "caption": "ಇಂಟರ್ನೆಟ್ ನಿಧಾನವಾಗಿದೆ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
        },
        "te": {
            "speech": "ఇంటర్నెట్ నెమ్మదిగా ఉంది. దయచేసి మళ్ళీ ప్రయత్నించండి.",
            "caption": "ఇంటర్నెట్ నెమ్మదిగా ఉంది. మళ్ళీ ప్రయత్నించండి.",
        },
        "ml": {
            "speech": "ഇന്റർനെറ്റ് പതുക്കെയാണ്. ദയവായി വീണ്ടും ശ്രമിക്കൂ.",
            "caption": "ഇന്റർനെറ്റ് പതുക്കെയാണ്. വീണ്ടും ശ്രമിക്കൂ.",
        },
    },
    "quota_exceeded": {
        "ta_mixed": {
            "speech": "Innaikku voice limit mudinjiduchu. Type panni kelunga.",
            "caption": "Daily voice limit reached. You can type instead.",
        },
        "ta": {
            "speech": "இன்றைய குரல் வரம்பு முடிந்தது. தட்டச்சு செய்யவும்.",
            "caption": "இன்றைய குரல் வரம்பு முடிந்தது. தட்டச்சு செய்யவும்.",
        },
        "en": {
            "speech": "Daily voice limit reached. Please type your request.",
            "caption": "Daily voice limit reached. You can type instead.",
        },
        "hi": {
            "speech": "आज की वॉइस सीमा पूरी हो गई है। टाइप करें।",
            "caption": "दैनिक सीमा पूरी हुई। टाइप करें।",
        },
        "kn": {
            "speech": "ಇಂದಿನ ಧ್ವನಿ ಮಿತಿ ಮುಗಿದಿದೆ. ದಯವಿಟ್ಟು ಟೈಪ್ ಮಾಡಿ.",
            "caption": "ಇಂದಿನ ಮಿತಿ ಮುಗಿದಿದೆ. ಟೈಪ್ ಮಾಡಿ.",
        },
        "te": {
            "speech": "ఈ రోజు వాయిస్ పరిమితి అయిపోయింది. దయచేసి టైప్ చేయండి.",
            "caption": "ఈ రోజు పరిమితి అయిపోయింది. టైప్ చేయండి.",
        },
        "ml": {
            "speech": "ഇന്നത്തെ വോയ്സ് പരിധി കഴിഞ്ഞു. ദയവായി ടൈപ്പ് ചെയ്യൂ.",
            "caption": "ഇന്നത്തെ പരിധി കഴിഞ്ഞു. ടൈപ്പ് ചെയ്യൂ.",
        },
    },
    "cant_find": {
        "ta_mixed": {
            "speech": "Indha screen-la adha kaanala. Konjam scroll pannunga.",
            "caption": "Could not find that here. Please scroll.",
        },
        "ta": {
            "speech": "இந்த திரையில் அதை காணவில்லை. கீழே நகர்த்தவும்.",
            "caption": "இந்த திரையில் அதை காணவில்லை. கீழே நகர்த்தவும்.",
        },
        "en": {
            "speech": "I could not find that on this screen. Please scroll.",
            "caption": "Could not find that here. Please scroll.",
        },
        "hi": {
            "speech": "यह इस स्क्रीन पर नहीं दिखा। थोड़ा स्क्रॉल करें।",
            "caption": "यहाँ नहीं मिला। थोड़ा स्क्रॉल करें।",
        },
        "kn": {
            "speech": "ಈ ಪರದೆಯಲ್ಲಿ ಅದು ಕಾಣಿಸಲಿಲ್ಲ. ಸ್ವಲ್ಪ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ.",
            "caption": "ಇಲ್ಲಿ ಸಿಗಲಿಲ್ಲ. ಸ್ವಲ್ಪ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ.",
        },
        "te": {
            "speech": "ఈ స్క్రీన్ మీద అది కనిపించలేదు. కొంచెం స్క్రోల్ చేయండి.",
            "caption": "ఇక్కడ దొరకలేదు. కొంచెం స్క్రోల్ చేయండి.",
        },
        "ml": {
            "speech": "ഈ സ്ക്രീനിൽ അത് കണ്ടില്ല. കുറച്ച് സ്ക്രോൾ ചെയ്യൂ.",
            "caption": "ഇവിടെ കണ്ടില്ല. കുറച്ച് സ്ക്രോൾ ചെയ്യൂ.",
        },
    },
    "scroll_down": {
        "ta_mixed": {
            "speech": "Konjam keezha scroll pannunga.",
            "caption": "Scroll down a little",
        },
        "ta": {
            "speech": "திரையை கொஞ்சம் கீழே நகர்த்தவும்.",
            "caption": "கொஞ்சம் கீழே நகர்த்தவும்",
        },
        "en": {
            "speech": "Scroll down a little.",
            "caption": "Scroll down a little",
        },
        "hi": {
            "speech": "थोड़ा नीचे स्क्रॉल करें।",
            "caption": "थोड़ा नीचे स्क्रॉल करें",
        },
        "kn": {
            "speech": "ಸ್ವಲ್ಪ ಕೆಳಗೆ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ.",
            "caption": "ಸ್ವಲ್ಪ ಕೆಳಗೆ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ",
        },
        "te": {
            "speech": "కొంచెం కిందకు స్క్రోల్ చేయండి.",
            "caption": "కొంచెం కిందకు స్క్రోల్ చేయండి",
        },
        "ml": {
            "speech": "കുറച്ച് താഴേക്ക് സ്ക്രോൾ ചെയ്യൂ.",
            "caption": "കുറച്ച് താഴേക്ക് സ്ക്രോൾ ചെയ്യൂ",
        },
    },
    "scroll_up": {
        "ta_mixed": {
            "speech": "Konjam mela scroll pannunga.",
            "caption": "Scroll up a little",
        },
        "ta": {
            "speech": "திரையை கொஞ்சம் மேலே நகர்த்தவும்.",
            "caption": "கொஞ்சம் மேலே நகர்த்தவும்",
        },
        "en": {
            "speech": "Scroll up a little.",
            "caption": "Scroll up a little",
        },
        "hi": {
            "speech": "थोड़ा ऊपर स्क्रॉल करें।",
            "caption": "थोड़ा ऊपर स्क्रॉल करें",
        },
        "kn": {
            "speech": "ಸ್ವಲ್ಪ ಮೇಲೆ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ.",
            "caption": "ಸ್ವಲ್ಪ ಮೇಲೆ ಸ್ಕ್ರಾಲ್ ಮಾಡಿ",
        },
        "te": {
            "speech": "కొంచెం పైకి స్క్రోల్ చేయండి.",
            "caption": "కొంచెం పైకి స్క్రోల్ చేయండి",
        },
        "ml": {
            "speech": "കുറച്ച് മുകളിലേക്ക് സ്ക്രോൾ ചെയ്യൂ.",
            "caption": "കുറച്ച് മുകളിലേക്ക് സ്ക്രോൾ ചെയ്യൂ",
        },
    },
    "wrong_tap": {
        "ta_mixed": {
            "speech": "Parava illai, thirumba pogaalam.",
            "caption": "That's okay — let's go back",
        },
        "ta": {
            "speech": "பரவாயில்லை — பின்னால் செல்லலாம்.",
            "caption": "பரவாயில்லை — பின்னால் செல்லலாம்",
        },
        "en": {
            "speech": "That's okay — let's go back.",
            "caption": "That's okay — let's go back",
        },
        "hi": {
            "speech": "कोई बात नहीं — वापस चलते हैं।",
            "caption": "कोई बात नहीं — वापस चलते हैं",
        },
        "kn": {
            "speech": "ಪರವಾಗಿಲ್ಲ — ಹಿಂದಕ್ಕೆ ಹೋಗೋಣ.",
            "caption": "ಪರವಾಗಿಲ್ಲ — ಹಿಂದಕ್ಕೆ ಹೋಗೋಣ",
        },
        "te": {
            "speech": "పర్వాలేదు — వెనక్కి వెళ్దాం.",
            "caption": "పర్వాలేదు — వెనక్కి వెళ్దాం",
        },
        "ml": {
            "speech": "സാരമില്ല — നമുക്ക് തിരികെ പോകാം.",
            "caption": "സാരമില്ല — നമുക്ക് തിരികെ പോകാം",
        },
    },
    "target_missing": {
        "ta_mixed": {
            "speech": "Button kaanala, naan udhavi panren.",
            "caption": "I can't see the button — let me help",
        },
        "ta": {
            "speech": "பொத்தான் தெரியவில்லை — நான் உதவுகிறேன்.",
            "caption": "பொத்தான் தெரியவில்லை — நான் உதவுகிறேன்",
        },
        "en": {
            "speech": "I can't see the button — let me help.",
            "caption": "I can't see the button — let me help",
        },
        "hi": {
            "speech": "बटन नहीं दिख रहा — मैं मदद करता हूँ।",
            "caption": "बटन नहीं दिख रहा — मैं मदद करता हूँ",
        },
        "kn": {
            "speech": "ಬಟನ್ ಕಾಣಿಸುತ್ತಿಲ್ಲ — ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
            "caption": "ಬಟನ್ ಕಾಣಿಸುತ್ತಿಲ್ಲ — ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ",
        },
        "te": {
            "speech": "బటన్ కనిపించడం లేదు — నేను సహాయం చేస్తాను.",
            "caption": "బటన్ కనిపించడం లేదు — నేను సహాయం చేస్తాను",
        },
        "ml": {
            "speech": "ബട്ടൺ കാണുന്നില്ല — ഞാൻ സഹായിക്കാം.",
            "caption": "ബട്ടൺ കാണുന്നില്ല — ഞാൻ സഹായിക്കാം",
        },
    },
    "graceful_exit": {
        "ta_mixed": {
            "speech": "Sari, ippo niruthuren. Need help? Mic-ai thodunga.",
            "caption": "Stopped for now. Tap the mic anytime.",
        },
        "ta": {
            "speech": "சரி, இப்போது நிறுத்துகிறேன். உதவிக்கு மைக்கை தொடவும்.",
            "caption": "நிறுத்தப்பட்டது. மைக்கை தொடவும்.",
        },
        "en": {
            "speech": "Okay, stopping for now. Tap the mic anytime.",
            "caption": "Stopped for now. Tap the mic anytime.",
        },
        "hi": {
            "speech": "ठीक है, अभी रुकते हैं। मदद के लिए माइक दबाएँ।",
            "caption": "अभी रुका हुआ है। माइक दबाएँ।",
        },
        "kn": {
            "speech": "ಸರಿ, ಈಗ ನಿಲ್ಲಿಸುತ್ತೇನೆ. ಸಹಾಯಕ್ಕೆ ಮೈಕ್ ಒತ್ತಿ.",
            "caption": "ಈಗ ನಿಲ್ಲಿಸಲಾಗಿದೆ. ಮೈಕ್ ಒತ್ತಿ.",
        },
        "te": {
            "speech": "సరే, ఇప్పుడు ఆపుతున్నాను. సహాయానికి మైక్ నొక్కండి.",
            "caption": "ఇప్పటికి ఆపాను. మైక్ నొక్కండి.",
        },
        "ml": {
            "speech": "ശരി, ഇപ്പോൾ നിർത്തുന്നു. സഹായത്തിന് മൈക്ക് അമർത്തൂ.",
            "caption": "ഇപ്പോൾ നിർത്തി. മൈക്ക് അമർത്തൂ.",
        },
    },
    "fast_path_only": {
        "ta_mixed": {
            "speech": "Server busy-a irukku, aana vazhi kaata mudiyum.",
            "caption": "High demand — using quick guide mode.",
        },
        "ta": {
            "speech": "சர்வர் பரபரப்பாக உள்ளது, விரைவு வழிகாட்டி தொடர்கிறது.",
            "caption": "விரைவு வழிகாட்டி முறை.",
        },
        "en": {
            "speech": "Server is busy, continuing in quick guide mode.",
            "caption": "High demand — using quick guide mode.",
        },
        "hi": {
            "speech": "सर्वर व्यस्त है, त्वरित गाइड मोड में जारी है।",
            "caption": "त्वरित गाइड मोड चालू है।",
        },
        "kn": {
            "speech": "ಸರ್ವರ್ ಬ್ಯುಸಿ ಇದೆ, ತ್ವರಿತ ಮಾರ್ಗದರ್ಶಿಯಲ್ಲಿ ಮುಂದುವರಿಯುತ್ತೇನೆ.",
            "caption": "ತ್ವರಿತ ಮಾರ್ಗದರ್ಶಿ ವಿಧಾನ.",
        },
        "te": {
            "speech": "సర్వర్ బిజీగా ఉంది, త్వరిత గైడ్ విధానంలో కొనసాగుతున్నాను.",
            "caption": "త్వరిత గైడ్ విధానం.",
        },
        "ml": {
            "speech": "സെർവർ തിരക്കിലാണ്, ക്വിക്ക് ഗൈഡ് രീതിയിൽ തുടരുന്നു.",
            "caption": "ക്വിക്ക് ഗൈഡ് രീതി.",
        },
    },
    "too_slow_honest": {  # NEEDS NATIVE REVIEW: ta, ta_mixed, hi, kn, te, ml
        "ta_mixed": {
            "speech": "Idhukku romba neram aagudhu. Konjam kalichu thirumba kelunga.",
            "caption": "This is taking too long. Please ask me again.",
        },
        "ta": {
            "speech": "இதற்கு அதிக நேரம் ஆகிறது. சற்று நேரத்தில் மீண்டும் கேளுங்கள்.",
            "caption": "அதிக நேரம் ஆகிறது. மீண்டும் கேளுங்கள்.",
        },
        "en": {
            "speech": "This is taking too long right now. Please ask me again.",
            "caption": "This is taking too long. Please ask me again.",
        },
        "hi": {
            "speech": "इसमें बहुत समय लग रहा है। कृपया थोड़ी देर में फिर पूछें।",
            "caption": "बहुत समय लग रहा है। कृपया फिर पूछें।",
        },
        "kn": {
            "speech": "ಇದಕ್ಕೆ ತುಂಬಾ ಸಮಯ ಆಗುತ್ತಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಕೇಳಿ.",
            "caption": "ತುಂಬಾ ಸಮಯ ಆಗುತ್ತಿದೆ. ಮತ್ತೆ ಕೇಳಿ.",
        },
        "te": {
            "speech": "దీనికి చాలా సమయం పడుతోంది. దయచేసి మళ్ళీ అడగండి.",
            "caption": "చాలా సమయం పడుతోంది. మళ్ళీ అడగండి.",
        },
        "ml": {
            "speech": "ഇതിന് ഒരുപാട് സമയം എടുക്കുന്നു. ദയവായി വീണ്ടും ചോദിക്കൂ.",
            "caption": "ഒരുപാട് സമയം എടുക്കുന്നു. വീണ്ടും ചോദിക്കൂ.",
        },
    },
    "rate_limited_honest": {
        "ta_mixed": {
            "speech": "Helper ippo busy-a irukku. Konjam neram kalichu thirumba kelunga.",
            "caption": "Helper is busy right now. Try again shortly.",
        },
        "ta": {
            "speech": "உதவியாளர் இப்போது பிஸியாக உள்ளார். சற்று நேரத்தில் மீண்டும் கேளுங்கள்.",
            "caption": "உதவியாளர் இப்போது பிஸியாக உள்ளார். சற்று காத்திருக்கவும்.",
        },
        "en": {
            "speech": "Saarthi is busy right now. Please wait a few seconds and try again.",
            "caption": "Helper is busy right now. Try again in a few seconds.",
        },
        "hi": {
            "speech": "सहायक अभी व्यस्त है। कुछ सेकंड बाद फिर से कोशिश करें।",
            "caption": "सहायक अभी व्यस्त है। कृपया थोड़ी देर में पूछें।",
        },
        "kn": {
            "speech": "ಸಾರಥಿ ಈಗ ಬ್ಯುಸಿ ಇದೆ. ಸ್ವಲ್ಪ ಹೊತ್ತಿನ ನಂತರ ಮತ್ತೆ ಕೇಳಿ.",
            "caption": "ಸಾರಥಿ ಈಗ ಬ್ಯುಸಿ ಇದೆ. ಸ್ವಲ್ಪ ಕಾಯಿರಿ.",
        },
        "te": {
            "speech": "సారథి ఇప్పుడు బిజీగా ఉంది. కొన్ని క్షణాల తర్వాత మళ్ళీ అడగండి.",
            "caption": "సారథి ఇప్పుడు బిజీగా ఉంది. కొంచెం ఆగండి.",
        },
        "ml": {
            "speech": "സാരഥി ഇപ്പോൾ തിരക്കിലാണ്. കുറച്ച് കഴിഞ്ഞ് വീണ്ടും ചോദിക്കൂ.",
            "caption": "സാരഥി ഇപ്പോൾ തിരക്കിലാണ്. അൽപ്പം കാത്തിരിക്കൂ.",
        },
    },
    "stop": {
        "ta_mixed": {
            "speech": "Sari, nirutharen. Udhavi venumna mic-a thodunga.",
            "caption": "Stopped. Tap mic when you need help.",
        },
        "ta": {
            "speech": "சரி, நிறுத்துகிறேன். உதவிக்கு மைக்கை தொடவும்.",
            "caption": "நிறுத்தப்பட்டது. மைக்கை தொடவும்.",
        },
        "en": {
            "speech": "Okay, stopping now. Tap the mic anytime.",
            "caption": "Stopped. Tap the mic anytime.",
        },
        "hi": {
            "speech": "ठीक है, रुकते हैं। मदद के लिए माइक दबाएँ।",
            "caption": "रुक गया। माइक दबाएँ।",
        },
        "kn": {
            "speech": "ಸರಿ, ನಿಲ್ಲಿಸುತ್ತೇನೆ. ಸಹಾಯಕ್ಕೆ ಮೈಕ್ ಒತ್ತಿ.",
            "caption": "ನಿಲ್ಲಿಸಲಾಗಿದೆ. ಮೈಕ್ ಒತ್ತಿ.",
        },
        "te": {
            "speech": "సరే, ఆపుతున్నాను. సహాయానికి మైక్ నొక్కండి.",
            "caption": "ఆపాను. మైక్ నొక్కండి.",
        },
        "ml": {
            "speech": "ശരി, നിർത്തുന്നു. സഹായത്തിന് മൈക്ക് അമർത്തൂ.",
            "caption": "നിർത്തി. മൈക്ക് അമർത്തൂ.",
        },
    },
    "repeat_fallback": {
        "ta_mixed": {
            "speech": "Enna udhavi venum? Thirumba sollunga.",
            "caption": "Please say that again.",
        },
        "ta": {
            "speech": "என்ன உதவி வேண்டும்? மீண்டும் சொல்லவும்.",
            "caption": "மீண்டும் சொல்லவும்.",
        },
        "en": {
            "speech": "What would you like help with? Please say again.",
            "caption": "Please say that again.",
        },
        "hi": {
            "speech": "आपको क्या मदद चाहिए? कृपया फिर से बोलें।",
            "caption": "कृपया फिर से बोलें।",
        },
        "kn": {
            "speech": "ಏನು ಸಹಾಯ ಬೇಕು? ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
            "caption": "ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
        },
        "te": {
            "speech": "మీకు ఏ సహాయం కావాలి? దయచేసి మళ్ళీ చెప్పండి.",
            "caption": "దయచేసి మళ్ళీ చెప్పండి.",
        },
        "ml": {
            "speech": "എന്ത് സഹായമാണ് വേണ്ടത്? ദയവായി വീണ്ടും പറയൂ.",
            "caption": "ദയവായി വീണ്ടും പറയൂ.",
        },
    },
    "yes_ack": {
        "ta_mixed": {
            "speech": "Sari! Aduthu enna seiyanum sollunga.",
            "caption": "Okay! Tell me what you want to do.",
        },
        "ta": {
            "speech": "சரி! அடுத்து என்ன செய்ய வேண்டும்?",
            "caption": "சரி! அடுத்து என்ன செய்ய வேண்டும்?",
        },
        "en": {
            "speech": "Okay! Tell me what you would like to do.",
            "caption": "Okay! How can I help?",
        },
        "hi": {
            "speech": "ठीक है! बताइए आपको क्या करना है।",
            "caption": "ठीक है! क्या मदद चाहिए?",
        },
        "kn": {
            "speech": "ಸರಿ! ಮುಂದೆ ಏನು ಮಾಡಬೇಕು, ಹೇಳಿ.",
            "caption": "ಸರಿ! ಏನು ಸಹಾಯ ಬೇಕು?",
        },
        "te": {
            "speech": "సరే! తర్వాత ఏం చేయాలో చెప్పండి.",
            "caption": "సరే! ఏ సహాయం కావాలి?",
        },
        "ml": {
            "speech": "ശരി! അടുത്തതായി എന്ത് ചെയ്യണമെന്ന് പറയൂ.",
            "caption": "ശരി! എന്ത് സഹായം വേണം?",
        },
    },
    "no_ack": {
        "ta_mixed": {
            "speech": "Sari, vera enna udhavi venum?",
            "caption": "Okay, what else can I help with?",
        },
        "ta": {
            "speech": "சரி, வேறு என்ன உதவி வேண்டும்?",
            "caption": "வேறு என்ன உதவி வேண்டும்?",
        },
        "en": {
            "speech": "Okay, what else can I help you with?",
            "caption": "Okay, what else can I help with?",
        },
        "hi": {
            "speech": "ठीक है, आपको और क्या मदद चाहिए?",
            "caption": "और क्या मदद चाहिए?",
        },
        "kn": {
            "speech": "ಸರಿ, ಬೇರೆ ಏನು ಸಹಾಯ ಬೇಕು?",
            "caption": "ಬೇರೆ ಏನು ಸಹಾಯ ಬೇಕು?",
        },
        "te": {
            "speech": "సరే, ఇంకా ఏ సహాయం కావాలి?",
            "caption": "ఇంకా ఏ సహాయం కావాలి?",
        },
        "ml": {
            "speech": "ശരി, വേറെ എന്ത് സഹായം വേണം?",
            "caption": "വേറെ എന്ത് സഹായം വേണം?",
        },
    },
    "ask_what_to_do": {
        "ta_mixed": {
            "speech": "Enna udhavi venum? Sollunga.",
            "caption": "Enna udhavi venum? Sollunga.",
        },
        "ta": {
            "speech": "என்ன உதவி வேண்டும்? சொல்லுங்கள்.",
            "caption": "என்ன உதவி வேண்டும்? சொல்லுங்கள்.",
        },
        "en": {
            "speech": "What would you like to do?",
            "caption": "What would you like to do?",
        },
        "hi": {
            "speech": "आपको क्या करना है? बताइए।",
            "caption": "आपको क्या करना है? बताइए।",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "ನೀವು ಏನು ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?",
            "caption": "ನೀವು ಏನು ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "మీరు ఏం చేయాలనుకుంటున్నారు?",
            "caption": "మీరు ఏం చేయాలనుకుంటున్నారు?",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "നിങ്ങൾക്ക് എന്താണ് ചെയ്യേണ്ടത്?",
            "caption": "നിങ്ങൾക്ക് എന്താണ് ചെയ്യേണ്ടത്?",
        },
    },
    "ask_which_app": {
        "ta_mixed": {
            "speech": "Endha app-la udhavi venum?",
            "caption": "Endha app-la udhavi venum?",
        },
        "ta": {
            "speech": "எந்த செயலியில் உதவி வேண்டும்?",
            "caption": "எந்த செயலியில் உதவி வேண்டும்?",
        },
        "en": {
            "speech": "Which app would you like to use?",
            "caption": "Which app would you like to use?",
        },
        "hi": {
            "speech": "आपको किस ऐप में मदद चाहिए?",
            "caption": "आपको किस ऐप में मदद चाहिए?",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "ಯಾವ ಆಪ್‌ನಲ್ಲಿ ಸಹಾಯ ಬೇಕು?",
            "caption": "ಯಾವ ಆಪ್‌ನಲ್ಲಿ ಸಹಾಯ ಬೇಕು?",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "ఏ యాప్‌లో సహాయం కావాలి?",
            "caption": "ఏ యాప్‌లో సహాయం కావాలి?",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "ഏത് ആപ്പിലാണ് സഹായം വേണ്ടത്?",
            "caption": "ഏത് ആപ്പിലാണ് സഹായം വേണ്ടത്?",
        },
    },
    "ask_clarify_task": {
        "ta_mixed": {
            "speech": "Konjam theliva sollunga, enna pannanum?",
            "caption": "Konjam theliva sollunga, enna pannanum?",
        },
        "ta": {
            "speech": "சற்று தெளிவாகச் சொல்லுங்கள், என்ன செய்ய வேண்டும்?",
            "caption": "சற்று தெளிவாகச் சொல்லுங்கள், என்ன செய்ய வேண்டும்?",
        },
        "en": {
            "speech": "Please tell me again what you would like to do.",
            "caption": "Please tell me again what you would like to do.",
        },
        "hi": {
            "speech": "कृपया फिर से बताइए, आपको क्या करना है?",
            "caption": "कृपया फिर से बताइए, आपको क्या करना है?",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ, ಏನು ಮಾಡಬೇಕು?",
            "caption": "ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ, ಏನು ಮಾಡಬೇಕು?",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "దయచేసి మళ్ళీ చెప్పండి, ఏం చేయాలి?",
            "caption": "దయచేసి మళ్ళీ చెప్పండి, ఏం చేయాలి?",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "ദയവായി വീണ്ടും പറയൂ, എന്താണ് ചെയ്യേണ്ടത്?",
            "caption": "ദയവായി വീണ്ടും പറയൂ, എന്താണ് ചെയ്യേണ്ടത്?",
        },
    },
    "ask_instead": {
        "ta_mixed": {
            "speech": "Sari, badhilaaga enna pannanum?",
            "caption": "Sari, badhilaaga enna pannanum?",
        },
        "ta": {
            "speech": "சரி, அதற்கு பதிலாக என்ன செய்ய வேண்டும்?",
            "caption": "சரி, அதற்கு பதிலாக என்ன செய்ய வேண்டும்?",
        },
        "en": {
            "speech": "What would you like instead?",
            "caption": "What would you like instead?",
        },
        "hi": {
            "speech": "इसकी जगह आप क्या करना चाहेंगे?",
            "caption": "इसकी जगह आप क्या करना चाहेंगे?",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "ಇದರ ಬದಲು ಏನು ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?",
            "caption": "ಇದರ ಬದಲು ಏನು ಮಾಡಲು ಬಯಸುತ್ತೀರಿ?",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "దీనికి బదులుగా మీరు ఏం చేయాలనుకుంటున్నారు?",
            "caption": "దీనికి బదులుగా మీరు ఏం చేయాలనుకుంటున్నారు?",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "ഇതിന് പകരം നിങ്ങൾക്ക് എന്താണ് ചെയ്യേണ്ടത്?",
            "caption": "ഇതിന് പകരം നിങ്ങൾക്ക് എന്താണ് ചെയ്യേണ്ടത്?",
        },
    },
    "ask_font_where": {
        "ta_mixed": {
            "speech": "WhatsApp-la ezhuthu perusa pannanuma, illa phone muzhuvadhumaa?",
            "caption": "WhatsApp-la ezhuthu perusa pannanuma, illa phone muzhuvadhumaa?",
        },
        "ta": {
            "speech": "வாட்ஸ்அப்பில் எழுத்தைப் பெரிதாக்கவா, அல்லது போன் முழுவதுமா?",
            "caption": "வாட்ஸ்அப்பில் எழுத்தைப் பெரிதாக்கவா, அல்லது போன் முழுவதுமா?",
        },
        "en": {
            "speech": "In WhatsApp, or on the whole phone?",
            "caption": "In WhatsApp, or on the whole phone?",
        },
        "hi": {
            "speech": "व्हाट्सऐप में, या पूरे फ़ोन में?",
            "caption": "व्हाट्सऐप में, या पूरे फ़ोन में?",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "WhatsApp ನಲ್ಲಿಯೇ, ಅಥವಾ ಇಡೀ ಫೋನ್‌ನಲ್ಲಿಯೇ?",
            "caption": "WhatsApp ನಲ್ಲಿಯೇ, ಅಥವಾ ಇಡೀ ಫೋನ್‌ನಲ್ಲಿಯೇ?",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "WhatsApp లోనా, లేదా ఫోన్ మొత్తంలోనా?",
            "caption": "WhatsApp లోనా, లేదా ఫోన్ మొత్తంలోనా?",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "WhatsApp-ലോ, അതോ ഫോൺ മുഴുവനുമാണോ?",
            "caption": "WhatsApp-ലോ, അതോ ഫോൺ മുഴുവനുമാണോ?",
        },
    },
    "private_page": {
        "ta_mixed": {
            "speech": "Idhu private page. Naan idha padikka maatten.",
            "caption": "Idhu private page. Naan idha padikka maatten.",
        },
        "ta": {
            "speech": "இது தனிப்பட்ட பக்கம். நான் இதைப் படிக்க மாட்டேன்.",
            "caption": "இது தனிப்பட்ட பக்கம். நான் இதைப் படிக்க மாட்டேன்.",
        },
        "en": {
            "speech": "This page is private, so I do not read it.",
            "caption": "This page is private, so I do not read it.",
        },
        "hi": {
            "speech": "यह निजी पेज है, इसलिए मैं इसे नहीं पढ़ती।",
            "caption": "यह निजी पेज है, इसलिए मैं इसे नहीं पढ़ती।",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "ಇದು ಖಾಸಗಿ ಪುಟ. ನಾನು ಇದನ್ನು ಓದುವುದಿಲ್ಲ.",
            "caption": "ಇದು ಖಾಸಗಿ ಪುಟ. ನಾನು ಇದನ್ನು ಓದುವುದಿಲ್ಲ.",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "ఇది ప్రైవేట్ పేజీ. నేను దీన్ని చదవను.",
            "caption": "ఇది ప్రైవేట్ పేజీ. నేను దీన్ని చదవను.",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "ഇത് സ്വകാര്യ പേജാണ്. ഞാൻ ഇത് വായിക്കില്ല.",
            "caption": "ഇത് സ്വകാര്യ പേജാണ്. ഞാൻ ഇത് വായിക്കില്ല.",
        },
    },
    "refuse_sensitive": {
        "ta_mixed": {
            "speech": "Mannikkavum, panam alladhu OTP udhavi naan seiya maatten.",
            "caption": "Mannikkavum, panam alladhu OTP udhavi naan seiya maatten.",
        },
        "ta": {
            "speech": "மன்னிக்கவும், பணம், OTP அல்லது கணக்கு மாற்றங்களுக்கு உதவ முடியாது.",
            "caption": "மன்னிக்கவும், பணம், OTP அல்லது கணக்கு மாற்றங்களுக்கு உதவ முடியாது.",
        },
        "en": {
            "speech": "Sorry, I cannot help with payments, OTPs, or deleting accounts.",
            "caption": "Sorry, I cannot help with payments, OTPs, or deleting accounts.",
        },
        "hi": {
            "speech": "माफ़ कीजिए, मैं पैसे, OTP या खाता हटाने में मदद नहीं कर सकती।",
            "caption": "माफ़ कीजिए, मैं पैसे, OTP या खाता हटाने में मदद नहीं कर सकती।",
        },
        "kn": {  # NEEDS NATIVE REVIEW
            "speech": "ಕ್ಷಮಿಸಿ, ಹಣ, OTP ಅಥವಾ ಖಾತೆ ಬದಲಾವಣೆಗೆ ಸಹಾಯ ಮಾಡಲು ಆಗುವುದಿಲ್ಲ.",
            "caption": "ಕ್ಷಮಿಸಿ, ಹಣ, OTP ಅಥವಾ ಖಾತೆ ಬದಲಾವಣೆಗೆ ಸಹಾಯ ಮಾಡಲು ಆಗುವುದಿಲ್ಲ.",
        },
        "te": {  # NEEDS NATIVE REVIEW
            "speech": "క్షమించండి, డబ్బు, OTP లేదా ఖాతా మార్పులలో నేను సహాయం చేయలేను.",
            "caption": "క్షమించండి, డబ్బు, OTP లేదా ఖాతా మార్పులలో నేను సహాయం చేయలేను.",
        },
        "ml": {  # NEEDS NATIVE REVIEW
            "speech": "ക്ഷമിക്കണം, പണം, OTP അല്ലെങ്കിൽ അക്കൗണ്ട് മാറ്റങ്ങളിൽ സഹായിക്കാനാകില്ല.",
            "caption": "ക്ഷമിക്കണം, പണം, OTP അല്ലെങ്കിൽ അക്കൗണ്ട് മാറ്റങ്ങളിൽ സഹായിക്കാനാകില്ല.",
        },
    },
}


def get_message(key: str, language: str = "ta_mixed") -> dict[str, str]:
    entry = MESSAGE_CATALOGUE.get(key, MESSAGE_CATALOGUE["cant_find"])
    if language in entry:
        return entry[language]
    if language == "en":
        return entry["en"]
    if language in ("hi", "kn", "te", "ml"):
        return entry[language]
    return entry["ta_mixed"]
