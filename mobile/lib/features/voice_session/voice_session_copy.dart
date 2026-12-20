import '../../core/app_language.dart';
import 'voice_session_types.dart';

/// Saarthi's fixed lines on the voice screen. kn / te / ml: NEEDS NATIVE REVIEW.
VoiceSessionCopy voiceSessionCopy(AppLanguage lang) => VoiceSessionCopy(
      firstSilence: pickLang(lang,
          en: "I'm listening. What would you like to do?",
          ta: 'கேட்கிறேன். என்ன செய்ய வேண்டும்?',
          hi: 'मैं सुन रही हूँ। आप क्या करना चाहते हैं?',
          kn: 'ಕೇಳುತ್ತಿದ್ದೇನೆ. ಏನು ಮಾಡಬೇಕು?',
          te: 'వింటున్నాను. ఏమి చేయాలి?',
          ml: 'കേൾക്കുന്നുണ്ട്. എന്ത് ചെയ്യണം?'),
      goodbye: pickLang(lang,
          en: 'Okay, call me anytime.',
          ta: 'சரி, எப்போது வேண்டுமானாலும் கூப்பிடுங்கள்.',
          hi: 'ठीक है, जब चाहें मुझे बुलाइए।',
          kn: 'ಸರಿ, ಯಾವಾಗ ಬೇಕಾದರೂ ಕರೆಯಿರಿ.',
          te: 'సరే, ఎప్పుడైనా పిలవండి.',
          ml: 'ശരി, എപ്പോൾ വേണമെങ്കിലും വിളിക്കൂ.'),
      thinking: pickLang(lang,
          en: 'One moment.',
          ta: 'ஒரு நிமிடம்.',
          hi: 'एक पल रुकिए।',
          kn: 'ಒಂದು ಕ್ಷಣ.',
          te: 'ఒక్క క్షణం.',
          ml: 'ഒരു നിമിഷം.'),
      sayAgain: pickLang(lang,
          en: "Sorry, I didn't catch that. Please say it again.",
          ta: 'மன்னிக்கவும், புரியவில்லை. மீண்டும் சொல்லுங்கள்.',
          hi: 'माफ़ कीजिए, समझ नहीं आया। फिर से बोलिए।',
          kn: 'ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.',
          te: 'క్షమించండి, అర్థం కాలేదు. మళ్ళీ చెప్పండి.',
          ml: 'ക്ഷമിക്കണം, മനസ്സിലായില്ല. വീണ്ടും പറയൂ.'),
      pickOne: pickLang(lang,
          en: 'You can tap one of these, or say it again.',
          ta: 'இவற்றில் ஒன்றைத் தட்டலாம், அல்லது மீண்டும் சொல்லலாம்.',
          hi: 'इनमें से एक दबाइए, या फिर से बोलिए।',
          kn: 'ಇವುಗಳಲ್ಲಿ ಒಂದನ್ನು ಒತ್ತಿ, ಅಥವಾ ಮತ್ತೆ ಹೇಳಿ.',
          te: 'వీటిలో ఒకటి నొక్కండి, లేదా మళ్ళీ చెప్పండి.',
          ml: 'ഇവയിൽ ഒന്ന് അമർത്തൂ, അല്ലെങ്കിൽ വീണ്ടും പറയൂ.'),
      suggestions: [
        pickLang(lang,
            en: 'Open WhatsApp',
            ta: 'WhatsApp திற',
            hi: 'WhatsApp खोलो',
            kn: 'WhatsApp ತೆರೆಯಿರಿ',
            te: 'WhatsApp తెరవండి',
            ml: 'WhatsApp തുറക്കൂ'),
        pickLang(lang,
            en: 'Make text bigger',
            ta: 'எழுத்தைப் பெரிதாக்கு',
            hi: 'अक्षर बड़े करो',
            kn: 'ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ',
            te: 'అక్షరాలు పెద్దవి చేయండి',
            ml: 'അക്ഷരം വലുതാക്കൂ'),
        pickLang(lang,
            en: 'Increase volume',
            ta: 'சத்தத்தை அதிகமாக்கு',
            hi: 'आवाज़ बढ़ाओ',
            kn: 'ಶಬ್ದ ಜಾಸ್ತಿ ಮಾಡಿ',
            te: 'శబ్దం పెంచండి',
            ml: 'ശബ്ദം കൂട്ടൂ'),
      ],
    );

String voiceYes(AppLanguage lang) => pickLang(lang, en: 'Yes', ta: 'ஆம்', hi: 'हाँ', kn: 'ಹೌದು', te: 'అవును', ml: 'അതെ');

String voiceNo(AppLanguage lang) => pickLang(lang, en: 'No', ta: 'இல்லை', hi: 'नहीं', kn: 'ಇಲ್ಲ', te: 'కాదు', ml: 'ഇല്ല');

/// After "no" to "shall I guide you?".
String voiceWhatInstead(AppLanguage lang) => pickLang(lang,
    en: 'Okay. What would you like instead?',
    ta: 'சரி. வேறு என்ன செய்ய வேண்டும்?',
    hi: 'ठीक है। फिर आप क्या करना चाहेंगे?',
    kn: 'ಸರಿ. ಬದಲಿಗೆ ಏನು ಮಾಡಬೇಕು?',
    te: 'సరే. బదులుగా ఏమి చేయాలి?',
    ml: 'ശരി. പകരം എന്ത് ചെയ്യണം?');

String voiceShallIGuide(AppLanguage lang) => pickLang(lang,
    en: 'Shall I guide you?',
    ta: 'நான் வழிகாட்டவா?',
    hi: 'क्या मैं आपको राह दिखाऊँ?',
    kn: 'ನಾನು ನಿಮಗೆ ದಾರಿ ತೋರಿಸಲೇ?',
    te: 'నేను మీకు దారి చూపించనా?',
    ml: 'ഞാൻ വഴി കാണിക്കട്ടെ?');

String voiceGuideNeedsPermission(AppLanguage lang) => pickLang(lang,
    en: 'I need a permission to guide you. Please tap the button below.',
    ta: 'வழிகாட்ட ஒரு அனுமதி வேண்டும். கீழே உள்ள பொத்தானைத் தட்டுங்கள்.',
    hi: 'राह दिखाने के लिए एक अनुमति चाहिए। नीचे का बटन दबाइए।',
    kn: 'ದಾರಿ ತೋರಿಸಲು ಒಂದು ಅನುಮತಿ ಬೇಕು. ಕೆಳಗಿನ ಬಟನ್ ಒತ್ತಿ.',
    te: 'దారి చూపడానికి ఒక అనుమతి కావాలి. కింది బటన్ నొక్కండి.',
    ml: 'വഴി കാണിക്കാൻ ഒരു അനുമതി വേണം. താഴെയുള്ള ബട്ടൺ അമർത്തൂ.');

String voiceCouldNotOpen(AppLanguage lang) => pickLang(lang,
    en: "Sorry, I couldn't open that.",
    ta: 'மன்னிக்கவும், அதைத் திறக்க முடியவில்லை.',
    hi: 'माफ़ कीजिए, वह नहीं खुला।',
    kn: 'ಕ್ಷಮಿಸಿ, ಅದನ್ನು ತೆರೆಯಲು ಆಗಲಿಲ್ಲ.',
    te: 'క్షమించండి, అది తెరవలేకపోయాను.',
    ml: 'ക്ഷമിക്കണം, അത് തുറക്കാനായില്ല.');

/// "Do it for me" had no connection, so no step was run.
String voiceNothingDoneOffline(AppLanguage lang) => pickLang(lang,
    en: "I can't connect right now, so I have not done anything. Please try again in a little while.",
    ta: 'இப்போது இணைக்க முடியவில்லை. நான் எதுவும் செய்யவில்லை. சிறிது நேரம் கழித்து முயற்சிக்கவும்.',
    hi: 'अभी कनेक्ट नहीं हो पा रहा, इसलिए मैंने कुछ नहीं किया। थोड़ी देर बाद फिर कोशिश कीजिए।',
    kn: 'ಈಗ ಸಂಪರ್ಕ ಆಗುತ್ತಿಲ್ಲ. ನಾನು ಏನೂ ಮಾಡಿಲ್ಲ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಪ್ರಯತ್ನಿಸಿ.',
    te: 'ఇప్పుడు కనెక్ట్ కాలేకపోతున్నాను. నేను ఏమీ చేయలేదు. కాసేపటి తర్వాత ప్రయత్నించండి.',
    ml: 'ഇപ്പോൾ കണക്റ്റ് ചെയ്യാനാകുന്നില്ല. ഞാൻ ഒന്നും ചെയ്തിട്ടില്ല. അല്പം കഴിഞ്ഞ് ശ്രമിക്കൂ.');

String voiceOffline(AppLanguage lang) => pickLang(lang,
    en: 'I need internet for this. Please check your connection.',
    ta: 'இதற்கு இணையம் தேவை. இணைப்பைச் சரிபார்க்கவும்.',
    hi: 'इसके लिए इंटरनेट चाहिए। कृपया अपना कनेक्शन जाँचें।',
    kn: 'ಇದಕ್ಕೆ ಇಂಟರ್ನೆಟ್ ಬೇಕು. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಂಪರ್ಕ ಪರಿಶೀಲಿಸಿ.',
    te: 'దీనికి ఇంటర్నెట్ కావాలి. దయచేసి మీ కనెక్షన్ చూడండి.',
    ml: 'ഇതിന് ഇന്റർനെറ്റ് വേണം. ദയവായി കണക്ഷൻ നോക്കൂ.');
