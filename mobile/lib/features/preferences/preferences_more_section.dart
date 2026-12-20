import 'package:flutter/material.dart';

import '../../companion/scam_shield_settings.dart';
import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/cloud_vision_consent.dart';
import '../../core/design_tokens.dart';
import '../../core/ocr_models_copy.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/settings_store.dart';

/// Expandable "More settings (for family)" section containing guidance preferences,
/// privacy/vision toggles, OCR models, Scam Shield, Simple Home Screen, and server diagnostics.
class PreferencesMoreSection extends StatelessWidget {
  const PreferencesMoreSection({
    super.key,
    required this.lang,
    required this.settings,
    required this.cloudVision,
    required this.familyStatusConsent,
    required this.ocrStatus,
    required this.ocrNotice,
    required this.serverController,
    required this.serverStatus,
    required this.diagnostics,
    required this.testingConnection,
    required this.onUpdateSettings,
    required this.onSetSmartSight,
    required this.onSetCloudVision,
    required this.onToggleFamilyConsent,
    required this.onDownloadOcr,
    required this.onDeleteOcr,
    required this.onSetOcrWifiOnly,
    required this.onSaveServerUrl,
    required this.onRunDiagnostics,
    required this.onResetServerUrl,
  });

  final AppLanguage lang;
  final SaarthiSettings settings;
  final CloudVisionConsentState cloudVision;
  final bool familyStatusConsent;
  final OcrModelStatus ocrStatus;
  final String? ocrNotice;
  final TextEditingController serverController;
  final String? serverStatus;
  final ConnectionDiagnostics? diagnostics;
  final bool testingConnection;

  final ValueChanged<SaarthiSettings> onUpdateSettings;
  final ValueChanged<bool> onSetSmartSight;
  final ValueChanged<bool> onSetCloudVision;
  final ValueChanged<bool> onToggleFamilyConsent;
  final VoidCallback onDownloadOcr;
  final VoidCallback onDeleteOcr;
  final ValueChanged<bool> onSetOcrWifiOnly;
  final VoidCallback onSaveServerUrl;
  final VoidCallback onRunDiagnostics;
  final VoidCallback onResetServerUrl;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return ExpansionTile(
      key: const Key('settings_more_for_family'),
      leading: Icon(Icons.tune_rounded, color: p.primary),
      title: Text(
        pickLang(
          lang,
          en: 'More settings (for family)',
          ta: 'மேலும் அமைப்புகள் (குடும்பத்திற்கு)',
          hi: 'और सेटिंग्स (परिवार के लिए)',
          kn: 'ಇನ್ನಷ್ಟು ಸೆಟ್ಟಿಂಗ್ಸ್ (ಕುಟುಂಬಕ್ಕಾಗಿ)',
          te: 'మరిన్ని సెట్టింగ్స్ (కుటుంబం కోసం)',
          ml: 'കൂടുതൽ ക്രമീകരണങ്ങൾ (കുടുംബത്തിന്)',
        ),
        style: const TextStyle(fontWeight: SaarthiType.bold),
      ),
      subtitle: Text(
        pickLang(
          lang,
          en: 'Guidance, privacy, Scam Shield and server tools.',
          ta: 'வழிகாட்டுதல், தனியுரிமை, மோசடி தடுப்பு மற்றும் சர்வர் கருவிகள்.',
          hi: 'मार्गदर्शन, गोपनीयता, स्कैम शील्ड और सर्वर टूल्स।',
          kn: 'ದಾರಿ ತೋರಿಸುವಿಕೆ, ಗೌಪ್ಯತೆ, ಸ್ಕ್ಯಾಮ್ ಶೀಲ್ಡ್ ಮತ್ತು ಸರ್ವರ್ ಟೂಲ್ಸ್.',
          te: 'గైడ్, గోప్యత, స్కామ్ షీల్డ్ మరియు సర్వర్ టూల్స్.',
          ml: 'വഴികാട്ടൽ, സ്വകാര്യത, സ്കാം ഷീൽഡ്, സെർവർ ടൂളുകൾ.',
        ),
      ),
      childrenPadding: const EdgeInsets.only(bottom: SaarthiSpace.lg),
      children: [
        ListTile(
          title: Text(
            pickLang(lang, en: 'Caption script', ta: 'எழுத்து முறை', hi: 'कैप्शन लिपि', kn: 'ಕ್ಯಾಪ್ಶನ್ ಲಿಪಿ', te: 'క్యాప్షన్ లిపి', ml: 'ക്യാപ്ഷൻ ലിപി'),
          ),
          trailing: DropdownButton<String>(
            value: settings.captionScript,
            items: [
              DropdownMenuItem(value: 'native', child: Text(lang.nativeName)),
              const DropdownMenuItem(value: 'latin', child: Text('Romanized')),
              const DropdownMenuItem(value: 'english', child: Text('English')),
            ],
            onChanged: (v) => onUpdateSettings(settings.copyWith(captionScript: v ?? 'native')),
          ),
        ),
        SwitchListTile(
          key: const Key('settings_always_confirm'),
          title: Text(
            pickLang(
              lang,
              en: 'Always check with me before guiding',
              ta: 'வழிகாட்டும் முன் எப்போதும் என்னிடம் கேள்',
              hi: 'मार्गदर्शन से पहले हमेशा मुझसे पूछें',
              kn: 'ದಾರಿ ತೋರಿಸುವ ಮೊದಲು ಯಾವಾಗಲೂ ನನ್ನನ್ನು ಕೇಳಿ',
              te: 'దారి చూపే ముందు ఎప్పుడూ నన్ను అడగండి',
              ml: 'വഴികാട്ടും മുമ്പ് എപ്പോഴും എന്നോട് ചോദിക്കൂ',
            ),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Off: Saarthi asks only when it is not sure.',
              ta: 'அணைத்தால்: உறுதியில்லாத போது மட்டும் கேட்கும்.',
              hi: 'बंद: सारथी तभी पूछेगा जब उसे पक्का न हो।',
              kn: 'ಆಫ್: ಖಚಿತವಿಲ್ಲದಾಗ ಮಾತ್ರ ಸಾರಥಿ ಕೇಳುತ್ತದೆ.',
              te: 'ఆఫ్: సారథికి ఖచ్చితంగా తెలియనప్పుడు మాత్రమే అడుగుతుంది.',
              ml: 'ഓഫ്: ഉറപ്പില്ലാത്തപ്പോൾ മാത്രം സാരഥി ചോദിക്കും.',
            ),
          ),
          value: settings.alwaysConfirm,
          onChanged: (v) => onUpdateSettings(settings.copyWith(alwaysConfirm: v)),
        ),
        SwitchListTile(
          key: const Key('settings_stop_when_i_speak'),
          secondary: Icon(Icons.front_hand_outlined, color: p.inkMuted),
          title: Text(
            pickLang(lang, en: 'Stop when I speak', ta: 'நான் பேசும்போது நிறுத்து', hi: 'मेरे बोलने पर रुकें', kn: 'ನಾನು ಮಾತನಾಡಿದಾಗ ನಿಲ್ಲಿಸಿ', te: 'నేను మాట్లాడితే ఆగండి', ml: 'ഞാൻ സംസാരിക്കുമ്പോൾ നിർത്തുക'),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'While Saarthi talks, the microphone listens only to notice your voice, then Saarthi stops. Nothing is recorded or sent.',
              ta: 'சாரதி பேசும்போது, உங்கள் குரலைக் கவனிக்க மட்டுமே மைக் கேட்கும்; பிறகு சாரதி நிறுத்தும். எதுவும் பதிவு செய்யப்படவோ அனுப்பப்படவோ இல்லை.',
              hi: 'सारथी के बोलते समय माइक सिर्फ़ आपकी आवाज़ पहचानने के लिए सुनता है, फिर सारथी रुक जाता है। कुछ भी रिकॉर्ड या भेजा नहीं जाता।',
              kn: 'ಸಾರಥಿ ಮಾತನಾಡುವಾಗ, ಮೈಕ್ ನಿಮ್ಮ ಧ್ವನಿಯನ್ನು ಗುರುತಿಸಲು ಮಾತ್ರ ಕೇಳುತ್ತದೆ, ಆಗ ಸಾರಥಿ ನಿಲ್ಲುತ್ತದೆ. ಏನನ್ನೂ ರೆಕಾರ್ಡ್ ಮಾಡುವುದಿಲ್ಲ ಅಥವಾ ಕಳುಹಿಸುವುದಿಲ್ಲ.',
              te: 'సారథి మాట్లాడుతున్నప్పుడు, మైక్ మీ స్వరాన్ని గుర్తించడానికి మాత్రమే వింటుంది, అప్పుడు సారథి ఆగుతుంది. ఏదీ రికార్డ్ చేయబడదు, పంపబడదు.',
              ml: 'സാരഥി സംസാരിക്കുമ്പോൾ, നിങ്ങളുടെ ശബ്ദം തിരിച്ചറിയാൻ മാത്രം മൈക്ക് കേൾക്കും, അപ്പോൾ സാരഥി നിർത്തും. ഒന്നും റെക്കോർഡ് ചെയ്യുകയോ അയക്കുകയോ ഇല്ല.',
            ),
          ),
          value: settings.stopWhenISpeak,
          onChanged: (v) => onUpdateSettings(settings.copyWith(stopWhenISpeak: v)),
        ),
        SwitchListTile(
          key: const Key('settings_keep_listening'),
          secondary: Icon(Icons.hearing_outlined, color: p.inkMuted),
          title: Text(
            pickLang(lang, en: 'Keep the conversation going', ta: 'தொடர்ந்து பேசலாம்', hi: 'बातचीत जारी रखें', kn: 'ಮಾತುಕತೆ ಮುಂದುವರಿಸಿ', te: 'సంభాషణ కొనసాగించండి', ml: 'സംഭാഷണം തുടരുക'),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'After Saarthi speaks, the microphone opens again so you can just keep talking. Off: one request at a time. Not while music or video plays.',
              ta: 'சாரதி பேசிய பிறகு, நீங்கள் தொடர்ந்து பேச மைக் மீண்டும் இயங்கும். அணைத்தால்: ஒரு நேரத்தில் ஒரு கோரிக்கை. பாட்டு அல்லது வீடியோ ஓடும்போது இல்லை.',
              hi: 'सारथी के बोलने के बाद माइक फिर चालू होता है, ताकि आप बात जारी रख सकें। बंद करने पर: एक बार में एक बात। गाना या वीडियो चलते समय नहीं।',
              kn: 'ಸಾರಥಿ ಮಾತನಾಡಿದ ನಂತರ, ನೀವು ಮಾತು ಮುಂದುವರಿಸಲು ಮೈಕ್ ಮತ್ತೆ ಆನ್ ಆಗುತ್ತದೆ. ಆಫ್ ಮಾಡಿದರೆ: ಒಮ್ಮೆಗೆ ಒಂದು ವಿನಂತಿ. ಹಾಡು ಅಥವಾ ವೀಡಿಯೊ ನಡೆಯುವಾಗ ಅಲ್ಲ.',
              te: 'సారథి మాట్లాడిన తర్వాత, మీరు మాట్లాడటం కొనసాగించడానికి మైక్ మళ్ళీ ఆన్ అవుతుంది. ఆఫ్ చేస్తే: ఒకసారికి ఒక అభ్యర్థన. పాట లేదా వీడియో నడుస్తున్నప్పుడు కాదు.',
              ml: 'സാരഥി സംസാരിച്ച ശേഷം, നിങ്ങൾക്ക് സംസാരം തുടരാൻ മൈക്ക് വീണ്ടും ഓണാകും. ഓഫാക്കിയാൽ: ഒരു സമയം ഒരു കാര്യം. പാട്ടോ വീഡിയോയോ പ്ലേ ചെയ്യുമ്പോൾ ഇല്ല.',
            ),
          ),
          value: settings.keepListening,
          onChanged: (v) => onUpdateSettings(settings.copyWith(keepListening: v)),
        ),
        SwitchListTile(
          key: const Key('settings_orb_always'),
          secondary: Icon(Icons.bubble_chart_outlined, color: p.inkMuted),
          title: Text(
            pickLang(
              lang,
              en: 'Saarthi bubble in other apps',
              ta: 'மற்ற செயலிகளில் சாரதி குமிழ்',
              hi: 'दूसरे ऐप में सारथी बबल',
              kn: 'ಇತರ ಆಪ್‌ಗಳಲ್ಲಿ ಸಾರಥಿ ಬಬಲ್',
              te: 'ఇతర యాప్‌లలో సారథి బబుల్',
              ml: 'മറ്റ് ആപ്പുകളിൽ സാരഥി ബബിൾ',
            ),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Off: the bubble shows only when a guide is paused. On: it waits at the edge of other apps; tap it to open Saarthi.',
              ta: 'அணைத்தால்: வழிகாட்டல் இடைநிறுத்தப்படும்போது மட்டும் தெரியும். இயக்கினால்: மற்ற செயலிகளின் ஓரத்தில் இருக்கும்; தட்டினால் சாரதி திறக்கும்.',
              hi: 'बंद: बबल केवल तब दिखेगा जब मार्गदर्शन रुका हो। चालू: यह दूसरे ऐप के किनारे रहेगा; टैप करने पर सारथी खुलेगा।',
              kn: 'ಆಫ್: ಗೈಡ್ ನಿಂತಾಗ ಮಾತ್ರ ಬಬಲ್ ಕಾಣಿಸುತ್ತದೆ. ಆನ್: ಇದು ಇತರ ಆಪ್‌ಗಳ ಅಂಚಿನಲ್ಲಿ ಕಾಯುತ್ತದೆ; ಸಾರಥಿ ತೆರೆಯಲು ಅದನ್ನು ಒತ್ತಿ.',
              te: 'ఆఫ్: గైడ్ ఆగినప్పుడు మాత్రమే బబుల్ కనిపిస్తుంది. ఆన్: ఇది ఇతర యాప్‌ల అంచున ఉంటుంది; సారథిని తెరవడానికి దాన్ని నొక్కండి.',
              ml: 'ഓഫ്: ഗൈഡ് നിർത്തിവെച്ചാൽ മാത്രം ബബിൾ കാണും. ഓൺ: ഇത് മറ്റ് ആപ്പുകളുടെ അരികിൽ കാത്തിരിക്കും; സാരഥി തുറക്കാൻ അതിൽ ടാപ്പ് ചെയ്യൂ.',
            ),
          ),
          value: settings.orbAlwaysAvailable,
          onChanged: (v) => onUpdateSettings(settings.copyWith(orbAlwaysAvailable: v)),
        ),
        _MoreSectionTitle(pickLang(lang, en: 'Privacy', ta: 'தனியுரிமை', hi: 'गोपनीयता', kn: 'ಗೌಪ್ಯತೆ', te: 'గోప్యత', ml: 'സ്വകാര്യത')),
        SwitchListTile(
          key: const Key('settings_smart_sight'),
          secondary: Icon(Icons.visibility_outlined, color: p.inkMuted),
          title: Text(pickLang(lang, en: 'Smart sight', ta: 'ஸ்மார்ட் பார்வை', hi: 'स्मार्ट दृष्टि', kn: 'ಸ್ಮಾರ್ಟ್ ದೃಷ್ಟಿ', te: 'స్మార్ట్ దృష్టి', ml: 'സ്മാർട്ട് കാഴ്ച')),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Off by default. When on, Saarthi may look at a picture of your screen on this phone if an app is hard to read. The picture stays on your phone.',
              ta: 'இயல்பாக அணைக்கப்பட்டது. இயக்கினால், ஒரு செயலியைப் படிக்க கடினமாக இருக்கும்போது சாரதி இந்த ஃபோனிலேயே உங்கள் திரையின் படத்தைப் பார்க்கலாம். படம் உங்கள் ஃபோனிலேயே இருக்கும்.',
              hi: 'डिफ़ॉल्ट बंद। चालू होने पर, कोई ऐप पढ़ना मुश्किल हो तो सारथी इसी फ़ोन पर आपकी स्क्रीन की तस्वीर देख सकता है। तस्वीर आपके फ़ोन पर ही रहती है।',
              kn: 'ಸಾಮಾನ್ಯವಾಗಿ ಆಫ್. ಆನ್ ಆಗಿದ್ದರೆ, ಯಾವುದಾದರೂ ಆಪ್ ಓದಲು ಕಷ್ಟವಾದರೆ ಸಾರಥಿ ಇದೇ ಫೋನ್‌ನಲ್ಲಿ ನಿಮ್ಮ ಸ್ಕ್ರೀನ್‌ನ ಚಿತ್ರ ನೋಡಬಹುದು. ಚಿತ್ರ ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲೇ ಇರುತ್ತದೆ.',
              te: 'సాధారణంగా ఆఫ్. ఆన్ చేస్తే, ఏదైనా యాప్ చదవడం కష్టమైతే సారథి ఈ ఫోన్‌లోనే మీ స్క్రీన్ చిత్రాన్ని చూడవచ్చు. చిత్రం మీ ఫోన్‌లోనే ఉంటుంది.',
              ml: 'സാധാരണ ഓഫ്. ഓൺ ആണെങ്കിൽ, ഏതെങ്കിലും ആപ്പ് വായിക്കാൻ പ്രയാസമായാൽ സാരഥി ഈ ഫോണിൽ തന്നെ സ്ക്രീനിന്റെ ചിത്രം നോക്കിയേക്കാം. ചിത്രം നിങ്ങളുടെ ഫോണിൽ തന്നെ നിൽക്കും.',
            ),
          ),
          value: settings.smartSight,
          onChanged: onSetSmartSight,
        ),
        _OcrModelsCard(
          lang: lang,
          smartSightOn: settings.smartSight,
          ocrStatus: ocrStatus,
          ocrNotice: ocrNotice,
          onWifiOnlyChanged: onSetOcrWifiOnly,
          onDownload: onDownloadOcr,
          onDelete: onDeleteOcr,
        ),
        SwitchListTile(
          key: const Key('settings_cloud_vision'),
          secondary: Icon(Icons.cloud_outlined, color: p.inkMuted),
          title: Text(pickLang(lang, en: 'Cloud Vision', ta: 'கிளவுட் பார்வை', hi: 'क्लाउड विज़न', kn: 'ಕ್ಲೌಡ್ ವಿಷನ್', te: 'క్లౌడ్ విజన్', ml: 'ക്ലൗഡ് വിഷൻ')),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Off by default. Separate from Smart sight. When on, a blurred part of your screen may be sent online if Saarthi cannot find a button by itself.',
              ta: 'இயல்பாக அணைக்கப்பட்டது. ஸ்மார்ட் பார்வையிலிருந்து தனி. இயக்கினால், சாரதியால் தானே பொத்தானைக் கண்டுபிடிக்க முடியாதபோது உங்கள் திரையின் மங்கலான பகுதி ஆன்லைனில் அனுப்பப்படலாம்.',
              hi: 'डिफ़ॉल्ट बंद। स्मार्ट दृष्टि से अलग। चालू होने पर, अगर सारथी खुद बटन नहीं ढूँढ पाता तो आपकी स्क्रीन का धुंधला हिस्सा ऑनलाइन भेजा जा सकता है।',
              kn: 'ಸಾಮಾನ್ಯವಾಗಿ ಆಫ್. ಸ್ಮಾರ್ಟ್ ದೃಷ್ಟಿಯಿಂದ ಬೇರೆ. ಆನ್ ಆಗಿದ್ದರೆ, ಸಾರಥಿ ತಾನೇ ಬಟನ್ ಹುಡುಕಲಾಗದಿದ್ದಾಗ ನಿಮ್ಮ ಸ್ಕ್ರೀನ್‌ನ ಮಸುಕಾದ ಭಾಗವನ್ನು ಆನ್‌ಲೈನ್‌ಗೆ ಕಳುಹಿಸಬಹುದು.',
              te: 'సాధారణంగా ఆఫ్. స్మార్ట్ దృష్టి కంటే వేరు. ఆన్ చేస్తే, సారథి స్వయంగా బటన్ కనుగొనలేనప్పుడు మీ స్క్రీన్‌లో మసకబారిన భాగం ఆన్‌లైన్‌కు పంపబడవచ్చు.',
              ml: 'സാധാരണ ഓഫ്. സ്മാർട്ട് കാഴ്ചയിൽ നിന്ന് വ്യത്യസ്തം. ഓൺ ആണെങ്കിൽ, സാരഥിക്ക് സ്വയം ബട്ടൺ കണ്ടെത്താനായില്ലെങ്കിൽ സ്ക്രീനിന്റെ മങ്ങിയ ഭാഗം ഓൺലൈനിൽ അയച്ചേക്കാം.',
            ),
          ),
          value: cloudVision.granted,
          onChanged: onSetCloudVision,
        ),
        SwitchListTile(
          key: const Key('settings_share_contacts'),
          title: Text(
            pickLang(
              lang,
              en: 'Share contact names',
              ta: 'தொடர்பு பெயர்களை பகிர்',
              hi: 'संपर्क नाम साझा करें',
              kn: 'ಸಂಪರ್ಕ ಹೆಸರುಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಿ',
              te: 'కాంటాక్ట్ పేర్లు పంచుకోండి',
              ml: 'കോൺടാക്റ്റ് പേരുകൾ പങ്കിടുക',
            ),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Off by default (privacy protection).',
              ta: 'இயல்பாக அணைக்கப்பட்டது (தனியுரிமை பாதுகாப்பு).',
              hi: 'डिफ़ॉल्ट रूप से बंद (गोपनीयता सुरक्षा)।',
              kn: 'ಸಾಮಾನ್ಯವಾಗಿ ಆಫ್ (ಗೌಪ್ಯತೆ ರಕ್ಷಣೆ).',
              te: 'సాధారణంగా ఆఫ్ (గోప్యత రక్షణ).',
              ml: 'സാധാരണ ഓഫ് (സ്വകാര്യത സംരക്ഷണം).',
            ),
          ),
          value: settings.shareContactNames,
          onChanged: (v) => onUpdateSettings(settings.copyWith(shareContactNames: v)),
        ),
        SwitchListTile(
          key: const Key('family_consent_switch'),
          title: Text(
            pickLang(
              lang,
              en: 'Share medicine & task status with family (opt-in)',
              ta: 'மருந்து மற்றும் பணி நிலையை குடும்பத்துடன் பகிர்',
              hi: 'दवा व कार्य स्थिति परिवार के साथ साझा करें',
              kn: 'ಔಷಧಿ ಮತ್ತು ಕೆಲಸದ ಸ್ಥಿತಿಯನ್ನು ಕುಟುಂಬದೊಂದಿಗೆ ಹಂಚಿಕೊಳ್ಳಿ',
              te: 'మందులు & పనుల స్థితిని కుటుంబంతో పంచుకోండి',
              ml: 'മരുന്നും ജോലി നിലയും കുടുംബവുമായി പങ്കിടുക',
            ),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Off by default. Transcripts and screen text are never shared.',
              ta: 'இயல்பாக அணைக்கப்பட்டது. உரையாடல்கள் பகிரப்படாது.',
              hi: 'डिफ़ॉल्ट बंद। बातचीत या स्क्रीन कभी साझा नहीं होती।',
              kn: 'ಸಾಮಾನ್ಯವಾಗಿ ಆಫ್. ಮಾತುಕತೆ ಅಥವಾ ಸ್ಕ್ರೀನ್ ಎಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳುವುದಿಲ್ಲ.',
              te: 'సాధారణంగా ఆఫ్. సంభాషణలు, స్క్రీన్ ఎప్పుడూ పంచుకోబడవు.',
              ml: 'സാധാരണ ഓഫ്. സംഭാഷണമോ സ്ക്രീനോ ഒരിക്കലും പങ്കിടില്ല.',
            ),
          ),
          value: familyStatusConsent,
          onChanged: onToggleFamilyConsent,
        ),
        ScamShieldSettingsTiles(lang: lang),
        const Divider(height: SaarthiSpace.xl),
        ListTile(
          leading: const Icon(Icons.home_outlined),
          title: Text(
            pickLang(
              lang,
              en: 'Simple Home Screen',
              ta: 'எளிய முகப்புத் திரை',
              hi: 'सरल होम स्क्रीन',
              kn: 'ಸರಳ ಹೋಮ್ ಸ್ಕ್ರೀನ್',
              te: 'సులభమైన హోమ్ స్క్రీన్',
              ml: 'ലളിതമായ ഹോം സ്ക്രീൻ',
            ),
          ),
          subtitle: Text(
            pickLang(
              lang,
              en: 'Optional large-icon launcher with Ask Saarthi at the top.',
              ta: 'மேலே சாரதியுடன் கூடிய பெரிய ஐகான் முகப்புத் திரை.',
              hi: 'ऊपर सारथी बटन के साथ बड़े आइकन वाली होम स्क्रीन।',
              kn: 'ಮೇಲೆ ಸಾರಥಿ ಬಟನ್ ಇರುವ ದೊಡ್ಡ ಐಕಾನ್‌ಗಳ ಹೋಮ್ ಸ್ಕ್ರೀನ್.',
              te: 'పైన సారథి బటన్‌తో పెద్ద ఐకాన్‌ల హోమ్ స్క్రీన్.',
              ml: 'മുകളിൽ സാരഥി ബട്ടണുള്ള വലിയ ഐക്കൺ ഹോം സ്ക്രീൻ.',
            ),
          ),
          trailing: TextButton(
            onPressed: () => SaarthiBridge.openSimpleLauncher(),
            child: Text(pickLang(lang, en: 'Open', ta: 'திற', hi: 'खोलें', kn: 'ತೆರೆಯಿರಿ', te: 'తెరవండి', ml: 'തുറക്കുക')),
          ),
          onTap: () => SaarthiBridge.openDefaultHomeSettings(),
        ),
        const Divider(height: SaarthiSpace.xl),
        ExpansionTile(
          key: const Key('settings_advanced'),
          leading: Icon(Icons.build_outlined, color: p.inkMuted),
          title: Text(pickLang(lang, en: 'Advanced', ta: 'மேம்பட்டவை', hi: 'उन्नत', kn: 'ಸುಧಾರಿತ', te: 'అధునాతన', ml: 'വിപുലമായത്')),
          subtitle: Text(
            pickLang(
              lang,
              en: 'For family or helpers setting up the server.',
              ta: 'சர்வரை அமைக்கும் குடும்பத்தினர் அல்லது உதவியாளர்களுக்கு.',
              hi: 'सर्वर सेट करने वाले परिवार या सहायकों के लिए।',
              kn: 'ಸರ್ವರ್ ಹೊಂದಿಸುವ ಕುಟುಂಬ ಅಥವಾ ಸಹಾಯಕರಿಗಾಗಿ.',
              te: 'సర్వర్ సెట్ చేసే కుటుంబ సభ్యులు లేదా సహాయకుల కోసం.',
              ml: 'സെർവർ സജ്ജമാക്കുന്ന കുടുംബത്തിനോ സഹായികൾക്കോ വേണ്ടി.',
            ),
          ),
          childrenPadding: const EdgeInsets.only(bottom: SaarthiSpace.lg),
          children: [
            _ServerDiagnosticsCard(
              lang: lang,
              serverController: serverController,
              serverStatus: serverStatus,
              diagnostics: diagnostics,
              testingConnection: testingConnection,
              onSaveServerUrl: onSaveServerUrl,
              onRunDiagnostics: onRunDiagnostics,
              onResetServerUrl: onResetServerUrl,
            ),
          ],
        ),
      ],
    );
  }
}

class _OcrModelsCard extends StatelessWidget {
  const _OcrModelsCard({
    required this.lang,
    required this.smartSightOn,
    required this.ocrStatus,
    required this.ocrNotice,
    required this.onWifiOnlyChanged,
    required this.onDownload,
    required this.onDelete,
  });

  final AppLanguage lang;
  final bool smartSightOn;
  final OcrModelStatus ocrStatus;
  final String? ocrNotice;
  final ValueChanged<bool> onWifiOnlyChanged;
  final VoidCallback onDownload;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: Card(
        key: const Key('settings_ocr_models_card'),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(OcrModelsCopy.title(lang), style: Theme.of(context).textTheme.titleSmall),
              const SizedBox(height: 4),
              Text(OcrModelsCopy.prompt(lang)),
              const SizedBox(height: 6),
              Text(
                ocrNotice ??
                    switch (ocrStatus.state) {
                      OcrModelState.unconfigured => OcrModelsCopy.unconfigured(lang),
                      OcrModelState.notDownloaded => OcrModelsCopy.notDownloaded(lang),
                      OcrModelState.downloading => OcrModelsCopy.progress(lang),
                      OcrModelState.ready => OcrModelsCopy.ready(lang, ocrStatus.downloadedBytes / (1024 * 1024)),
                      OcrModelState.failed => OcrModelsCopy.failed(lang),
                    },
                key: const Key('settings_ocr_status'),
              ),
              SwitchListTile(
                key: const Key('settings_ocr_wifi_only'),
                contentPadding: EdgeInsets.zero,
                title: Text(OcrModelsCopy.wifiOnlyLabel(lang)),
                value: ocrStatus.wifiOnly,
                onChanged: onWifiOnlyChanged,
              ),
              Wrap(
                spacing: 8,
                children: [
                  ElevatedButton(
                    key: const Key('settings_ocr_download'),
                    onPressed: smartSightOn ? onDownload : null,
                    child: Text(OcrModelsCopy.downloadButton(lang)),
                  ),
                  TextButton(
                    key: const Key('settings_ocr_delete'),
                    onPressed: onDelete,
                    child: Text(OcrModelsCopy.deleteButton(lang)),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ServerDiagnosticsCard extends StatelessWidget {
  const _ServerDiagnosticsCard({
    required this.lang,
    required this.serverController,
    required this.serverStatus,
    required this.diagnostics,
    required this.testingConnection,
    required this.onSaveServerUrl,
    required this.onRunDiagnostics,
    required this.onResetServerUrl,
  });

  final AppLanguage lang;
  final TextEditingController serverController;
  final String? serverStatus;
  final ConnectionDiagnostics? diagnostics;
  final bool testingConnection;
  final VoidCallback onSaveServerUrl;
  final VoidCallback onRunDiagnostics;
  final VoidCallback onResetServerUrl;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(SaarthiSpace.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              pickLang(
                lang,
                en: 'Live AI Server URL',
                ta: 'நேரடி AI சர்வர் URL',
                hi: 'लाइव AI सर्वर URL',
                kn: 'ಲೈವ್ AI ಸರ್ವರ್ URL',
                te: 'లైవ్ AI సర్వర్ URL',
                ml: 'ലൈവ് AI സെർവർ URL',
              ),
              style: const TextStyle(fontWeight: SaarthiType.bold),
            ),
            const SizedBox(height: SaarthiSpace.sm),
            TextField(
              key: const Key('server_url_field'),
              controller: serverController,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(
                hintText: 'http://192.168.1.10:8000',
                border: OutlineInputBorder(),
                isDense: true,
              ),
            ),
            const SizedBox(height: SaarthiSpace.sm),
            Wrap(
              spacing: SaarthiSpace.sm,
              runSpacing: SaarthiSpace.sm,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                FilledButton(
                  onPressed: onSaveServerUrl,
                  child: Text(pickLang(lang, en: 'Save & Test', ta: 'சேமித்து சோதி', hi: 'सहेजें और जाँचें', kn: 'ಉಳಿಸಿ ಮತ್ತು ಪರೀಕ್ಷಿಸಿ', te: 'సేవ్ చేసి పరీక్షించండి', ml: 'സേവ് ചെയ്ത് പരിശോധിക്കുക')),
                ),
                OutlinedButton(
                  key: const Key('test_connection_button'),
                  onPressed: testingConnection ? null : onRunDiagnostics,
                  child: Text(pickLang(lang, en: 'Test connection', ta: 'இணைப்பைச் சோதி', hi: 'कनेक्शन जाँचें', kn: 'ಸಂಪರ್ಕ ಪರೀಕ್ಷಿಸಿ', te: 'కనెక్షన్ పరీక్షించండి', ml: 'കണക്ഷൻ പരിശോധിക്കുക')),
                ),
                TextButton(
                  onPressed: onResetServerUrl,
                  child: Text(pickLang(lang, en: 'Reset', ta: 'மீட்டமை', hi: 'रीसेट', kn: 'ರೀಸೆಟ್', te: 'రీసెట్', ml: 'റീസെറ്റ്')),
                ),
              ],
            ),
            if (serverStatus != null) ...[
              const SizedBox(height: SaarthiSpace.sm),
              Text(serverStatus!, style: const TextStyle(fontWeight: SaarthiType.bold)),
            ],
            if (diagnostics != null) ...[
              const SizedBox(height: SaarthiSpace.sm),
              ...diagnostics!.candidates.map(
                (c) => Text(
                  '${c.ok ? "OK" : "FAIL"} ${c.url} (${c.latencyMs}ms${c.statusCode != null ? ", HTTP ${c.statusCode}" : ""}${c.error != null ? ", ${c.error}" : ""})',
                ),
              ),
              if (diagnostics!.readyPayload?['checks'] is Map) ...[
                const SizedBox(height: SaarthiSpace.xs),
                Text(
                  '/ready: ${(diagnostics!.readyPayload!['checks'] as Map).entries.map((e) => '${e.key}=${e.value}').join(', ')}',
                ),
              ],
            ],
          ],
        ),
      ),
    );
  }
}

class _MoreSectionTitle extends StatelessWidget {
  const _MoreSectionTitle(this.text);
  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.lg, SaarthiSpace.xl, SaarthiSpace.lg, SaarthiSpace.sm),
      child: Semantics(
        header: true,
        child: Text(
          text,
          style: TextStyle(fontWeight: SaarthiType.bold, color: SaarthiPalette.of(context).primary),
        ),
      ),
    );
  }
}

/// Separate consent for Smart sight. Says plainly what is sent and what never is.
class SmartSightConsentDialog extends StatelessWidget {
  const SmartSightConsentDialog({super.key, required this.lang});
  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      key: const Key('smart_sight_consent_dialog'),
      title: Text(pickLang(lang, en: 'Turn on Smart sight?', ta: 'ஸ்மார்ட் பார்வையை இயக்கவா?', hi: 'स्मार्ट दृष्टि चालू करें?', kn: 'ಸ್ಮಾರ್ಟ್ ದೃಷ್ಟಿ ಆನ್ ಮಾಡಬೇಕೇ?', te: 'స్మార్ట్ దృష్టి ఆన్ చేయాలా?', ml: 'സ്മാർട്ട് കാഴ്ച ഓൺ ചെയ്യണോ?')),
      content: SingleChildScrollView(
        child: Text(
          pickLang(
            lang,
            en: 'Some apps are hard for Saarthi to read. With Smart sight, Saarthi can look at a picture of your screen on this phone to find the right button.\n\n'
                'The picture stays on your phone. Sending anything online needs Cloud Vision, which is a separate choice. Protected screens, like many bank and payment screens, are not captured.\n\n'
                'You can turn it off here at any time.',
            ta: 'சில செயலிகளை சாரதியால் படிக்க கடினம். ஸ்மார்ட் பார்வை இயக்கினால், சரியான பொத்தானைக் கண்டுபிடிக்க சாரதி இந்த ஃபோனிலேயே உங்கள் திரையின் படத்தைப் பார்க்கலாம்.\n\n'
                'படம் உங்கள் ஃபோனிலேயே இருக்கும். ஆன்லைனில் எதையும் அனுப்ப கிளவுட் பார்வை தேவை; அது தனித் தேர்வு. பல வங்கி மற்றும் பணம் செலுத்தும் திரைகள் போன்ற பாதுகாக்கப்பட்ட திரைகள் படம் எடுக்கப்படாது.\n\n'
                'எப்போது வேண்டுமானாலும் இங்கே அணைக்கலாம்.',
            hi: 'कुछ ऐप सारथी के लिए पढ़ना मुश्किल होते हैं। स्मार्ट दृष्टि से सारथी सही बटन ढूँढने के लिए इसी फ़ोन पर आपकी स्क्रीन की तस्वीर देख सकता है।\n\n'
                'तस्वीर आपके फ़ोन पर ही रहती है। ऑनलाइन कुछ भी भेजने के लिए क्लाउड विज़न चाहिए, जो एक अलग विकल्प है। सुरक्षित स्क्रीन, जैसे कई बैंक और भुगतान स्क्रीन, कैप्चर नहीं होतीं।\n\n'
                'आप इसे यहाँ कभी भी बंद कर सकते हैं।',
            kn: 'ಕೆಲವು ಆಪ್‌ಗಳನ್ನು ಓದುವುದು ಸಾರಥಿಗೆ ಕಷ್ಟ. ಸ್ಮಾರ್ಟ್ ದೃಷ್ಟಿಯಿಂದ, ಸರಿಯಾದ ಬಟನ್ ಹುಡುಕಲು ಸಾರಥಿ ಇದೇ ಫೋನ್‌ನಲ್ಲಿ ನಿಮ್ಮ ಸ್ಕ್ರೀನ್‌ನ ಚಿತ್ರ ನೋಡಬಹುದು.\n\n'
                'ಚಿತ್ರ ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲೇ ಇರುತ್ತದೆ. ಆನ್‌ಲೈನ್‌ಗೆ ಏನಾದರೂ ಕಳುಹಿಸಲು ಕ್ಲೌಡ್ ವಿಷನ್ ಬೇಕು, ಅದು ಬೇರೆ ಆಯ್ಕೆ. ಸುರಕ್ಷಿತ ಸ್ಕ್ರೀನ್‌ಗಳನ್ನು, ಉದಾಹರಣೆಗೆ ಅನೇಕ ಬ್ಯಾಂಕ್ ಮತ್ತು ಪಾವತಿ ಸ್ಕ್ರೀನ್‌ಗಳನ್ನು, ಸೆರೆಹಿಡಿಯುವುದಿಲ್ಲ.\n\n'
                'ನೀವು ಇದನ್ನು ಇಲ್ಲಿ ಯಾವಾಗ ಬೇಕಾದರೂ ಆಫ್ ಮಾಡಬಹುದು.',
            te: 'కొన్ని యాప్‌లు చదవడం సారథికి కష్టం. స్మార్ట్ దృష్టితో, సరైన బటన్ కనుగొనడానికి సారథి ఈ ఫోన్‌లోనే మీ స్క్రీన్ చిత్రాన్ని చూడగలదు.\n\n'
                'చిత్రం మీ ఫోన్‌లోనే ఉంటుంది. ఆన్‌లైన్‌కు ఏదైనా పంపాలంటే క్లౌడ్ విజన్ కావాలి, అది వేరే ఎంపిక. రక్షిత స్క್ರೀన్‌లు, ఉదాహరణకు చాలా బ్యాంక్, చెల్లింపు స్క್ರೀన్‌లు, క్యాప్చర్ కావు.\n\n'
                'మీరు దీన్ని ఇక్కడ ఎప్పుడైనా ఆఫ్ చేయవచ్చు.',
            ml: 'ചില ആപ്പുകൾ വായിക്കാൻ സാരഥിക്ക് പ്രയാസമാണ്. സ്മാർട്ട് കാഴ്ച ഉപയോഗിച്ച്, ശരിയായ ബട്ടൺ കണ്ടെത്താൻ സാരഥിക്ക് ഈ ഫോണിൽ തന്നെ സ്ക്രീനിന്റെ ചിത്രം നോക്കാം.\n\n'
                'ചിത്രം നിങ്ങളുടെ ഫോണിൽ തന്നെ നിൽക്കും. ഓൺലൈനിൽ എന്തെങ്കിലും അയക്കാൻ ക്ലൗഡ് വിഷൻ വേണം, അത് വേറൊരു തിരഞ്ഞെടുപ്പാണ്. സംരക്ഷിത സ്ക്രീനുകൾ, ഉദാഹരണത്തിന് പല ബാങ്ക്, പേയ്മെന്റ് സ്ക്രീനുകൾ, പകർത്തില്ല.\n\n'
                'ഇത് ഇവിടെ എപ്പോൾ വേണമെങ്കിലും ഓഫ് ചെയ്യാം.',
          ),
        ),
      ),
      actions: [
        TextButton(
          key: const Key('smart_sight_not_now'),
          onPressed: () => Navigator.of(context).pop(false),
          child: Text(pickLang(lang, en: 'Not now', ta: 'இப்போது வேண்டாம்', hi: 'अभी नहीं', kn: 'ಈಗ ಬೇಡ', te: 'ఇప్పుడు వద్దు', ml: 'ഇപ്പോൾ വേണ്ട')),
        ),
        FilledButton(
          key: const Key('smart_sight_allow'),
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(pickLang(lang, en: 'Turn on', ta: 'இயக்கு', hi: 'चालू करें', kn: 'ಆನ್ ಮಾಡಿ', te: 'ఆన్ చేయండి', ml: 'ഓൺ ചെയ്യുക')),
        ),
      ],
    );
  }
}

/// Phase 3: explicit, separate consent for Cloud Vision. Says what leaves the phone, who processes it,
/// and that redaction can miss things. Default answer is "Not now".
class CloudVisionConsentDialog extends StatelessWidget {
  const CloudVisionConsentDialog({super.key, required this.lang});
  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      key: const Key('cloud_vision_consent_dialog'),
      title: Text(CloudVisionDisclosure.title(lang)),
      content: SingleChildScrollView(child: Text(CloudVisionDisclosure.body(lang))),
      actions: [
        TextButton(
          key: const Key('cloud_vision_not_now'),
          onPressed: () => Navigator.of(context).pop(false),
          child: Text(CloudVisionDisclosure.notNow(lang)),
        ),
        FilledButton(
          key: const Key('cloud_vision_agree'),
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(CloudVisionDisclosure.agree(lang)),
        ),
      ],
    );
  }
}
