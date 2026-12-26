import 'dart:async';

import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_flower.dart';
import '../../core/saarthi_glass.dart';
import '../../core/saarthi_ui.dart';
import '../../core/settings_store.dart';
import '../../core/conversation_language.dart';
import 'onboarding_consent_step.dart';
import 'welcome/intro_splash.dart';

/// Onboarding sequence — guides the user through language choice, required permissions,
/// and privacy consent in one flow.
/// Displays ONLY ONE active language (English / Tamil / Hindi / Kannada / Telugu / Malayalam) at a time.
class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key, this.speak, this.initialStep = 0});

  /// A40: how each step is read aloud. Defaults to the phone's speech (natural voice when online).
  final Future<void> Function(String text, String languageCode)? speak;
  final int initialStep;

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

/// SharedPreferences key set once the user has finished onboarding.
const String kOnboardingDoneKey = 'onboarding_done_v1';

class _OnboardingScreenState extends State<OnboardingScreen> {
  static const int _consentStepIndex = 6;
  late int _step = widget.initialStep;
  late bool _checking = widget.initialStep == 0;
  bool _consentTrace = false;

  /// A40: the step and language last read aloud, so each is spoken once.
  String? _spokenFor;

  Future<void> _say(String text, String languageCode) async {
    final custom = widget.speak;
    if (custom != null) return custom(text, languageCode);
    // The natural (Sarvam) voice needs the backend token on the phone side. On a fresh install
    // that is not there yet, so the first line would fall back to the robotic system voice.
    try {
      await SaarthiBackendApi.shared
          .prepareVoice(AppLanguage.fromCode(languageCode))
          .timeout(_voicePrepTimeout);
    } catch (_) {
      // Offline or slow backend: speak with the system voice rather than stay silent.
    }
    return SaarthiBridge.speak(text, languageCode);
  }

  static const _voicePrepTimeout = Duration(seconds: 3);

  /// Says the step's short line once when it appears. It is spoken in the conversation language,
  /// which can differ from the language the screen is shown in.
  void _speakStep(_OnboardingStep step) {
    final spoken = conversationLanguage.value;
    final key = '$_step:${spoken.code}';
    if (_spokenFor == key) return;
    _spokenFor = key;
    final line = pickLang(spoken, en: step.sayEn, ta: step.sayTa, hi: step.sayHi, kn: step.sayKn, te: step.sayTe, ml: step.sayMl);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) unawaited(_say(line, spoken.code));
    });
  }

  @override
  void initState() {
    super.initState();
    if (widget.initialStep == 0) {
      _resumeOrSkip();
    }
  }

  /// Onboarding runs once. Later launches go straight home, unless a required
  /// permission was revoked, in which case only that permission step is shown.
  Future<void> _resumeOrSkip() async {
    var done = false;
    try {
      final prefs = await SharedPreferences.getInstance();
      done = prefs.getBool(kOnboardingDoneKey) ?? false;
    } catch (_) {
      done = false;
    }
    if (!done) {
      // First run: show Welcome right away. Installs that finished setup before this flag
      // existed (every permission already granted) are moved home in the background.
      if (mounted) setState(() => _checking = false);
      unawaited(_skipIfAlreadySetUp());
      return;
    }
    await _goHomeOnceReady();
  }

  /// A widget tap can start the app before Android has connected the accessibility service, which
  /// then looks turned off. So the missing step is shown only after [_connectTime], and the check
  /// goes on: once nothing is missing the main screen opens, and takes the tap.
  Future<void> _goHomeOnceReady({Duration waited = Duration.zero, int? shown}) async {
    final missing = await _firstMissingPermissionStep(from: 1);
    if (!mounted || (shown != null && _step != shown)) return; // the user went on by hand
    if (missing == null) {
      Navigator.of(context).pushReplacementNamed('/home');
      return;
    }
    // Only the accessibility service connects late; any other permission is really missing.
    final show = missing != 1 || waited >= _connectTime;
    if (show && (_checking || _step != missing)) {
      setState(() {
        _step = missing;
        _checking = false;
      });
    }
    _recheck = Timer(
      _recheckEvery,
      () => unawaited(_goHomeOnceReady(waited: waited + _recheckEvery, shown: show ? missing : null)),
    );
  }

  static const _connectTime = Duration(seconds: 2);
  static const _recheckEvery = Duration(milliseconds: 500);
  Timer? _recheck;

  @override
  void dispose() {
    _recheck?.cancel();
    super.dispose();
  }

  Future<void> _skipIfAlreadySetUp() async {
    if (await _firstMissingPermissionStep(from: 1) != null) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(kOnboardingDoneKey, true);
    } catch (_) {}
    if (mounted && _step == 0) Navigator.of(context).pushReplacementNamed('/home');
  }

  Future<bool> _isStepGranted(int step) async {
    try {
      switch (step) {
        case 1:
          return (await SaarthiBridge.getPermissionsStatus())['accessibility'] ?? false;
        case 2:
          return (await SaarthiBridge.getPermissionsStatus())['overlay'] ?? false;
        case 3:
          return await Permission.microphone.isGranted;
        case 4:
          return await Permission.notification.isGranted;
      }
    } catch (_) {
      return false;
    }
    return true;
  }

  /// First permission step (1..4) at or after [from] that is not granted yet.
  Future<int?> _firstMissingPermissionStep({required int from}) async {
    for (var s = from; s <= 4; s++) {
      if (!await _isStepGranted(s)) return s;
    }
    return null;
  }

  /// Moves to the next step immediately, then skips any permission steps already granted.
  Future<void> _advance() async {
    if (_step >= _steps.length - 1) {
      setState(() => _step = _consentStepIndex);
      return;
    }
    final from = _step + 1;
    setState(() => _step = from);
    if (from > 4) return;
    if (!await _isStepGranted(from)) return;
    final next = await _firstMissingPermissionStep(from: from + 1);
    if (!mounted || _step != from) return;
    setState(() => _step = next ?? _steps.length - 1);
  }

  static const _steps = [
    _OnboardingStep(
      titleEn: 'Welcome to Saarthi',
      titleTa: 'சாரதிக்கு வரவேற்பு',
      titleHi: 'सारथी में आपका स्वागत है',
      titleKn: 'ಸಾರಥಿಗೆ ಸ್ವಾಗತ',
      titleTe: 'సారథికి స్వాగతం',
      titleMl: 'സാരഥിയിലേക്ക് സ്വാഗതം',
      bodyEn: 'Saarthi helps you use your phone step-by-step with voice and message guidance.\n\n'
          'To help you, Saarthi needs to:\n'
          '• Read what\'s on your screen (only during a session)\n'
          '• Listen to your voice (only when you tap the mic)\n\n'
          'Saarthi never records audio on our servers. '
          'Saarthi stops guiding on payment, banking and password screens it recognises.',
      bodyTa: 'சாரதி உங்கள் மொபைலை படிப்படியாக பயன்படுத்த குரல் மற்றும் செய்தி வழிகாட்டுதல் வழங்குகிறது.\n\n'
          'உதவ, சாரதிக்கு தேவை:\n'
          '• திரையில் உள்ளவற்றை படிக்க (session நேரத்தில் மட்டும்)\n'
          '• உங்கள் குரலை கேட்க (mic-ஐ tap செய்யும்போது மட்டும்)\n\n'
          'சாரதி உங்கள் குரலை சர்வரில் சேமிப்பதில்லை. அது அடையாளம் காணும் வங்கி, பணம் செலுத்தும், கடவுச்சொல் திரைகளில் வழிகாட்டுவதை நிறுத்தும்.',
      bodyHi: 'सारथी आपको आवाज़ और संदेश के ज़रिए फ़ोन इस्तेमाल करने में एक-एक कदम मदद करता है।\n\n'
          'मदद के लिए सारथी को चाहिए:\n'
          '• आपकी स्क्रीन पढ़ना (केवल सत्र के दौरान)\n'
          '• आपकी आवाज़ सुनना (केवल माइक दबाने पर)\n\n'
          'सारथी कभी भी सर्वर पर ऑडियो रिकॉर्ड नहीं करता। पहचानी गई भुगतान, बैंकिंग और पासवर्ड स्क्रीन पर सारथी मार्गदर्शन रोक देता है।',
      bodyKn: 'ಸಾರಥಿ ಧ್ವನಿ ಮತ್ತು ಸಂದೇಶದ ಮೂಲಕ ನಿಮ್ಮ ಫೋನ್ ಬಳಸಲು ಹಂತ ಹಂತವಾಗಿ ಸಹಾಯ ಮಾಡುತ್ತದೆ.\n\n'
          'ಸಹಾಯ ಮಾಡಲು ಸಾರಥಿಗೆ ಇವು ಬೇಕು:\n'
          '• ನಿಮ್ಮ ಸ್ಕ್ರೀನ್ ಓದುವುದು (ಸೆಷನ್ ಸಮಯದಲ್ಲಿ ಮಾತ್ರ)\n'
          '• ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳುವುದು (ನೀವು ಮೈಕ್ ಒತ್ತಿದಾಗ ಮಾತ್ರ)\n\n'
          'ಸಾರಥಿ ಎಂದಿಗೂ ನಮ್ಮ ಸರ್ವರ್‌ನಲ್ಲಿ ಧ್ವನಿ ರೆಕಾರ್ಡ್ ಮಾಡುವುದಿಲ್ಲ. ಗುರುತಿಸಿದ ಪಾವತಿ, ಬ್ಯಾಂಕಿಂಗ್ ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್ ಸ್ಕ್ರೀನ್‌ಗಳಲ್ಲಿ ಸಾರಥಿ ದಾರಿ ತೋರಿಸುವುದನ್ನು ನಿಲ್ಲಿಸುತ್ತದೆ.',
      bodyTe: 'సారథి స్వరం మరియు సందేశాల ద్వారా మీ ఫోన్‌ను అడుగు అడుగుగా వాడటంలో సహాయం చేస్తుంది.\n\n'
          'సహాయం చేయడానికి సారథికి ఇవి కావాలి:\n'
          '• మీ స్క్రీన్ చదవడం (సెషన్ సమయంలో మాత్రమే)\n'
          '• మీ స్వరం వినడం (మీరు మైక్ నొక్కినప్పుడు మాత్రమే)\n\n'
          'సారథి మా సర్వర్‌లో ఎప్పుడూ ఆడియో రికార్డ్ చేయదు. గుర్తించిన చెల్లింపు, బ్యాంకింగ్, పాస్‌వర్డ్ స్క్రీన్‌లలో సారథి దారి చూపడం ఆపుతుంది.',
      bodyMl: 'ശബ്ദത്തിലൂടെയും സന്ദേശത്തിലൂടെയും ഫോൺ പടിപടിയായി ഉപയോഗിക്കാൻ സാരഥി സഹായിക്കുന്നു.\n\n'
          'സഹായിക്കാൻ സാരഥിക്ക് ഇവ വേണം:\n'
          '• നിങ്ങളുടെ സ്ക്രീൻ വായിക്കാൻ (സെഷൻ സമയത്ത് മാത്രം)\n'
          '• നിങ്ങളുടെ ശബ്ദം കേൾക്കാൻ (മൈക്ക് ടാപ്പ് ചെയ്യുമ്പോൾ മാത്രം)\n\n'
          'സാരഥി ഒരിക്കലും ഞങ്ങളുടെ സെർവറിൽ ശബ്ദം റെക്കോർഡ് ചെയ്യില്ല. തിരിച്ചറിയുന്ന പേയ്മെന്റ്, ബാങ്കിംഗ്, പാസ്‌വേഡ് സ്ക്രീനുകളിൽ സാരഥി വഴികാട്ടൽ നിർത്തും.',
      sayEn: 'Hi, I\'m Saarthi. I\'ll help you use your phone, one step at a time.',
      sayTa: 'வணக்கம், நான் சாரதி. உங்கள் ஃபோனை ஒவ்வொரு படியாகப் பயன்படுத்த உதவுவேன்.',
      sayHi: 'नमस्ते, मैं सारथी हूँ। फ़ोन चलाने में हर कदम पर आपके साथ हूँ।',
      sayKn: 'ನಮಸ್ಕಾರ, ನಾನು ಸಾರಥಿ. ನಿಮ್ಮ ಫೋನ್ ಬಳಸಲು ಒಂದೊಂದೇ ಹಂತದಲ್ಲಿ ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.',
      sayTe: 'నమస్కారం, నేను సారథి. మీ ఫోన్ వాడటంలో ఒక్కో అడుగులో సహాయం చేస్తాను.',
      sayMl: 'നമസ്കാരം, ഞാൻ സാരഥി. ഫോൺ ഉപയോഗിക്കാൻ ഓരോ ഘട്ടത്തിലും ഞാൻ സഹായിക്കാം.',
      actionEn: 'I agree, continue',
      actionTa: 'சரி, தொடரவும்',
      actionHi: 'मैं सहमत हूँ, आगे बढ़ें',
      actionKn: 'ನಾನು ಒಪ್ಪುತ್ತೇನೆ, ಮುಂದುವರಿಸಿ',
      actionTe: 'నేను అంగీకరిస్తున్నాను, కొనసాగించండి',
      actionMl: 'ഞാൻ സമ്മതിക്കുന്നു, തുടരുക',
      cancelEn: 'Not now',
      cancelTa: 'இப்போது வேண்டாம்',
      cancelHi: 'अभी नहीं',
      cancelKn: 'ಈಗ ಬೇಡ',
      cancelTe: 'ఇప్పుడు వద్దు',
      cancelMl: 'ഇപ്പോൾ വേണ്ട',
    ),
    _OnboardingStep(
      titleEn: 'Enable Accessibility',
      titleTa: 'Accessibility இயக்கவும்',
      titleHi: 'Accessibility चालू करें',
      titleKn: 'Accessibility ಆನ್ ಮಾಡಿ',
      titleTe: 'Accessibility ఆన్ చేయండి',
      titleMl: 'Accessibility ഓൺ ചെയ്യുക',
      bodyEn: 'Saarthi needs Accessibility permission to highlight controls and float over other apps.\n\n'
          'Tap the button below, find "Saarthi" in the list, and turn it on.',
      bodyTa: 'மற்ற செயலிகளின் மேல் வழிகாட்ட Saarthi-க்கு Accessibility அனுமதி தேவை.\n\n'
          'கீழே உள்ள பொத்தானை tap செய்து, பட்டியலில் "Saarthi" என்பதைத் தேர்ந்தெடுத்து இயக்கவும்.',
      bodyHi: 'अन्य ऐप्स के ऊपर फ़्लोटिंग गाइड दिखाने के लिए सारथी को Accessibility अनुमति चाहिए।\n\n'
          'नीचे बटन दबाएँ, सूची में "Saarthi" चुनें और इसे चालू करें।',
      bodyKn: 'ಇತರ ಆಪ್‌ಗಳ ಮೇಲೆ ತೇಲುವ ಗೈಡ್ ತೋರಿಸಲು ಸಾರಥಿಗೆ Accessibility ಅನುಮತಿ ಬೇಕು.\n\n'
          'ಕೆಳಗಿನ ಬಟನ್ ಒತ್ತಿ, ಪಟ್ಟಿಯಲ್ಲಿ "Saarthi" ಆರಿಸಿ, ಅದನ್ನು ಆನ್ ಮಾಡಿ.',
      bodyTe: 'ఇతర యాప్‌లపై తేలియాడే గైడ్ చూపించడానికి సారథికి Accessibility అనుమతి కావాలి.\n\n'
          'కింది బటన్ నొక్కి, జాబితాలో "Saarthi" ఎంచుకుని, దాన్ని ఆన్ చేయండి.',
      bodyMl: 'മറ്റ് ആപ്പുകൾക്ക് മുകളിൽ ഫ്ലോട്ടിംഗ് ഗൈഡ് കാണിക്കാൻ സാരഥിക്ക് Accessibility അനുമതി വേണം.\n\n'
          'താഴെയുള്ള ബട്ടൺ ടാപ്പ് ചെയ്ത്, പട്ടികയിൽ "Saarthi" തിരഞ്ഞെടുത്ത് ഓൺ ചെയ്യൂ.',
      sayEn: 'Please turn on Saarthi in Accessibility, so I can show you where to tap.',
      sayTa: 'எங்கே தட்ட வேண்டும் என்று காட்ட, Accessibility-ல் சாரதியை இயக்குங்கள்.',
      sayHi: 'कहाँ दबाना है यह दिखाने के लिए, Accessibility में सारथी चालू करें।',
      sayKn: 'ಎಲ್ಲಿ ಒತ್ತಬೇಕು ಎಂದು ತೋರಿಸಲು, Accessibility ನಲ್ಲಿ ಸಾರಥಿಯನ್ನು ಆನ್ ಮಾಡಿ.',
      sayTe: 'ఎక్కడ నొక్కాలో చూపించడానికి, Accessibility లో సారథిని ఆన్ చేయండి.',
      sayMl: 'എവിടെ ടാപ്പ് ചെയ്യണമെന്ന് കാണിക്കാൻ, Accessibility-ൽ സാരഥി ഓൺ ചെയ്യൂ.',
      actionEn: 'Open Accessibility Settings',
      actionTa: 'Accessibility Settings திற',
      actionHi: 'Accessibility सेटिंग्स खोलें',
      actionKn: 'Accessibility ಸೆಟ್ಟಿಂಗ್ಸ್ ತೆರೆಯಿರಿ',
      actionTe: 'Accessibility సెట్టింగ్స్ తెరవండి',
      actionMl: 'Accessibility സെറ്റിംഗ്സ് തുറക്കുക',
    ),
    _OnboardingStep(
      titleEn: 'Floating Bubble Permission',
      titleTa: 'மிதக்கும் குமிழி அனுமதி',
      titleHi: 'फ़्लोटिंग बबल अनुमति',
      titleKn: 'ತೇಲುವ ಬಬಲ್ ಅನುಮತಿ',
      titleTe: 'తేలియాడే బబుల్ అనుమతి',
      titleMl: 'ഫ്ലോട്ടിംഗ് ബബിൾ അനുമതി',
      bodyEn: 'Allow Saarthi to display a floating guide bubble when you switch to WhatsApp or other apps.',
      bodyTa: 'நீங்கள் WhatsApp அல்லது பிற செயலிகளுக்கு செல்லும்போது மிதக்கும் வழிகாட்டி தெரிய அனுமதி அளிக்கவும்.',
      bodyHi: 'जब आप WhatsApp या अन्य ऐप्स पर जाएँ, तब फ़्लोटिंग गाइड दिखाने की अनुमति दें।',
      bodyKn: 'ನೀವು WhatsApp ಅಥವಾ ಇತರ ಆಪ್‌ಗಳಿಗೆ ಹೋದಾಗ ತೇಲುವ ಗೈಡ್ ತೋರಿಸಲು ಅನುಮತಿ ನೀಡಿ.',
      bodyTe: 'మీరు WhatsApp లేదా ఇతర యాప్‌లకు వెళ్ళినప్పుడు తేలియాడే గైడ్ చూపించడానికి అనుమతి ఇవ్వండి.',
      bodyMl: 'നിങ്ങൾ WhatsApp-ലേക്കോ മറ്റ് ആപ്പുകളിലേക്കോ പോകുമ്പോൾ ഫ്ലോട്ടിംഗ് ഗൈഡ് കാണിക്കാൻ അനുമതി നൽകൂ.',
      sayEn: 'Now let me show up over other apps.',
      sayTa: 'இப்போது மற்ற செயலிகளின் மேல் தோன்ற அனுமதி கொடுங்கள்.',
      sayHi: 'अब दूसरे ऐप्स के ऊपर दिखने की अनुमति दें।',
      sayKn: 'ಈಗ ಇತರ ಆಪ್‌ಗಳ ಮೇಲೆ ಕಾಣಿಸಲು ಅನುಮತಿ ನೀಡಿ.',
      sayTe: 'ఇప్పుడు ఇతర యాప్‌లపై కనిపించడానికి అనుమతి ఇవ్వండి.',
      sayMl: 'ഇനി മറ്റ് ആപ്പുകൾക്ക് മുകളിൽ കാണിക്കാൻ അനുമതി നൽകൂ.',
      actionEn: 'Allow Display Over Apps',
      actionTa: 'Display Over Apps அனுமதிக்க',
      actionHi: 'ओवरले अनुमति दें',
      actionKn: 'ಓವರ್‌ಲೇ ಅನುಮತಿ ನೀಡಿ',
      actionTe: 'ఓవర్‌లే అనుమతి ఇవ్వండి',
      actionMl: 'ഓവർലേ അനുമതി നൽകുക',
    ),
    _OnboardingStep(
      titleEn: 'Microphone Permission',
      titleTa: 'Microphone அனுமதி',
      titleHi: 'माइक्रोफ़ोन अनुमति',
      titleKn: 'ಮೈಕ್ರೋಫೋನ್ ಅನುಮತಿ',
      titleTe: 'మైక్రోఫోన్ అనుమతి',
      titleMl: 'മൈക്രോഫോൺ അനുമതി',
      bodyEn: 'Saarthi needs your microphone to hear your voice commands.\n\n'
          'Your voice is processed securely and never stored on our servers.',
      bodyTa: 'உங்கள் குரல் கட்டளைகளை கேட்க Saarthi-க்கு microphone தேவை.',
      bodyHi: 'आपकी आवाज़ सुनने के लिए सारथी को माइक्रोफ़ोन चाहिए।',
      bodyKn: 'ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಲು ಸಾರಥಿಗೆ ಮೈಕ್ರೋಫೋನ್ ಬೇಕು.',
      bodyTe: 'మీ స్వరం వినడానికి సారథికి మైక్రోఫోన్ కావాలి.',
      bodyMl: 'നിങ്ങളുടെ ശബ്ദം കേൾക്കാൻ സാരഥിക്ക് മൈക്രോഫോൺ വേണം.',
      sayEn: 'Let me hear you. Please allow the microphone.',
      sayTa: 'உங்கள் குரலைக் கேட்க, மைக்கை அனுமதியுங்கள்.',
      sayHi: 'आपकी आवाज़ सुनने के लिए माइक की अनुमति दें।',
      sayKn: 'ನಿಮ್ಮ ಧ್ವನಿ ಕೇಳಲು ಮೈಕ್ ಅನುಮತಿ ನೀಡಿ.',
      sayTe: 'మీ స్వరం వినడానికి మైక్ అనుమతి ఇవ్వండి.',
      sayMl: 'നിങ്ങളുടെ ശബ്ദം കേൾക്കാൻ മൈക്ക് അനുവദിക്കൂ.',
      actionEn: 'Allow Microphone',
      actionTa: 'Microphone அனுமதிக்க',
      actionHi: 'माइक्रोफ़ोन की अनुमति दें',
      actionKn: 'ಮೈಕ್ರೋಫೋನ್ ಅನುಮತಿ ನೀಡಿ',
      actionTe: 'మైక్రోఫోన్ అనుమతి ఇవ్వండి',
      actionMl: 'മൈക്രോഫോൺ അനുവദിക്കുക',
    ),
    _OnboardingStep(
      titleEn: 'Notifications',
      titleTa: 'அறிவிப்புகள்',
      titleHi: 'सूचनाएँ (Notifications)',
      titleKn: 'ಸೂಚನೆಗಳು (Notifications)',
      titleTe: 'నోటిఫికేషన్లు (Notifications)',
      titleMl: 'അറിയിപ്പുകൾ (Notifications)',
      bodyEn: 'Saarthi shows a notification while floating outside the app so Android keeps it active.',
      bodyTa: 'வெளியில் இயங்கும்போது Saarthi தொடர்ந்து செயல்பட notifications தேவை.',
      bodyHi: 'बाहर फ़्लोट करते समय सारथी को चालू रखने के लिए नोटिफिकेशन अनुमति ज़रूरी है।',
      bodyKn: 'ಹೊರಗೆ ತೇಲುವಾಗ ಸಾರಥಿ ಚಾಲೂ ಇರಲು ನೋಟಿಫಿಕೇಶನ್ ಅನುಮತಿ ಬೇಕು.',
      bodyTe: 'బయట తేలియాడుతున్నప్పుడు సారథి పనిచేస్తూ ఉండటానికి నోటిఫికేషన్ అనుమతి కావాలి.',
      bodyMl: 'പുറത്ത് ഫ്ലോട്ട് ചെയ്യുമ്പോൾ സാരഥി പ്രവർത്തിക്കാൻ നോട്ടിഫിക്കേഷൻ അനുമതി വേണം.',
      sayEn: 'One last thing: please allow notifications.',
      sayTa: 'கடைசியாக, அறிவிப்புகளை அனுமதியுங்கள்.',
      sayHi: 'आख़िरी बात, सूचनाओं की अनुमति दें।',
      sayKn: 'ಕೊನೆಯದಾಗಿ, ಸೂಚನೆಗಳಿಗೆ ಅನುಮತಿ ನೀಡಿ.',
      sayTe: 'చివరగా, నోటిఫికేషన్లకు అనుమతి ఇవ్వండి.',
      sayMl: 'അവസാനമായി, അറിയിപ്പുകൾ അനുവദിക്കൂ.',
      actionEn: 'Allow Notifications',
      actionTa: 'Notifications அனுமதிக்க',
      actionHi: 'सूचनाओं की अनुमति दें',
      actionKn: 'ಸೂಚನೆಗಳಿಗೆ ಅನುಮತಿ ನೀಡಿ',
      actionTe: 'నోటిఫికేషన్లకు అనుమతి ఇవ్వండి',
      actionMl: 'അറിയിപ്പുകൾ അനുവദിക്കുക',
    ),
    _OnboardingStep(
      titleEn: 'Ready to Guide',
      titleTa: 'வழிகாட்ட தயார்',
      titleHi: 'गाइड करने के लिए तैयार',
      titleKn: 'ದಾರಿ ತೋರಿಸಲು ಸಿದ್ಧ',
      titleTe: 'దారి చూపడానికి సిద్ధం',
      titleMl: 'വഴികാട്ടാൻ തയ്യാർ',
      bodyEn: 'All set! Ask Saarthi by voice or message chat. While guiding, Saarthi works in many apps.',
      bodyTa: 'எல்லாம் தயார்! குரல் அல்லது செய்தி மூலம் கேளுங்கள். வழிகாட்டும்போது சாரதி பல செயலிகளில் வேலை செய்யும்.',
      bodyHi: 'सब तैयार है! आवाज़ या चैट से पूछें। मार्गदर्शन के दौरान सारथी कई ऐप में काम करता है।',
      bodyKn: 'ಎಲ್ಲಾ ಸಿದ್ಧ! ಧ್ವನಿ ಅಥವಾ ಚಾಟ್ ಮೂಲಕ ಕೇಳಿ. ದಾರಿ ತೋರಿಸುವಾಗ ಸಾರಥಿ ಅನೇಕ ಆಪ್‌ಗಳಲ್ಲಿ ಕೆಲಸ ಮಾಡುತ್ತದೆ.',
      bodyTe: 'అంతా సిద్ధం! స్వరం లేదా చాట్ ద్వారా అడగండి. దారి చూపేటప్పుడు సారథి చాలా యాప్‌లలో పనిచేస్తుంది.',
      bodyMl: 'എല്ലാം തയ്യാർ! ശബ്ദത്തിലൂടെയോ ചാറ്റിലൂടെയോ ചോദിക്കൂ. വഴികാട്ടുമ്പോൾ സാരഥി പല ആപ്പുകളിലും പ്രവർത്തിക്കും.',
      sayEn: 'All set! Just tap the mic and ask me anything.',
      sayTa: 'எல்லாம் தயார்! மைக்கைத் தட்டி என்னிடம் கேளுங்கள்.',
      sayHi: 'सब तैयार है! माइक दबाइए और मुझसे कुछ भी पूछिए।',
      sayKn: 'ಎಲ್ಲಾ ಸಿದ್ಧ! ಮೈಕ್ ಒತ್ತಿ ನನ್ನನ್ನು ಏನು ಬೇಕಾದರೂ ಕೇಳಿ.',
      sayTe: 'అంతా సిద్ధం! మైక్ నొక్కి నన్ను ఏదైనా అడగండి.',
      sayMl: 'എല്ലാം തയ്യാർ! മൈക്ക് ടാപ്പ് ചെയ്ത് എന്നോട് എന്തും ചോദിക്കൂ.',
      actionEn: 'Continue',
      actionTa: 'தொடரவும்',
      actionHi: 'आगे बढ़ें',
      actionKn: 'ಮುಂದುವರಿಸಿ',
      actionTe: 'కొనసాగించండి',
      actionMl: 'തുടരുക',
    ),
  ];

  Future<void> _onAction() async {
    if (_step == _consentStepIndex) {
      _acceptConsentAndFinish();
      return;
    }
    switch (_step) {
      case 0:
        break;
      case 1:
        await SaarthiBridge.openAccessibilitySettings();
      case 2:
        await SaarthiBridge.openOverlaySettings();
      case 3:
        try {
          await Permission.microphone.request();
        } catch (_) {}
      case 4:
        try {
          await Permission.notification.request();
        } catch (_) {}
    }

    if (!mounted) return;
    await _advance();
  }

  void _skipStep() {
    _advance();
  }

  /// B-09: "Not now" on Welcome opens Home in limited mode. Onboarding is not marked done, so it
  /// returns next launch; Home's "Setup needed" card explains what is missing meanwhile.
  void _notNow() {
    Navigator.of(context).pushReplacementNamed('/home');
  }

  void _acceptConsentAndFinish() {
    // The home screen turns vision on next (VisionAlwaysOn): the text agreed to here covers it.
    SaarthiBackendApi().updateConsentPreferences(
      lang: appLanguage.value,
      consentTrace: _consentTrace,
      visualFallback: SettingsStore.current.value.smartSight,
    );
    SharedPreferences.getInstance().then((p) => p.setBool(kOnboardingDoneKey, true)).catchError((_) => false);
    // First completion only: the flower introduces Saarthi, then Main opens by itself.
    Navigator.of(context).pushReplacement(
      PageRouteBuilder<void>(
        pageBuilder: (splashCtx, _, __) => IntroSplash(
          onDone: () {
            // A widget tapped during the setup must not open the microphone afterwards.
            unawaited(SaarthiBridge.takeWidgetTap());
            Navigator.of(splashCtx).pushReplacementNamed('/home');
          },
        ),
        transitionsBuilder: (_, a, __, child) => FadeTransition(opacity: a, child: child),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_checking) {
      return const SaarthiScaffold(body: SizedBox.shrink());
    }
    final isConsent = _step >= _consentStepIndex;
    final step = isConsent ? null : _steps[_step];
    return ValueListenableBuilder<AppLanguage>(
      valueListenable: appLanguage,
      builder: (context, lang, _) {
        final actionLabel = isConsent
            ? OnboardingConsentStep.agreeLabel(lang)
            : pickLang(lang,
                en: step!.actionEn, ta: step.actionTa, hi: step.actionHi, kn: step.actionKn, te: step.actionTe, ml: step.actionMl);
        if (step != null) _speakStep(step);
        final cancelLabel = (step == null || step.cancelEn == null)
            ? null
            : pickLang(lang,
                en: step.cancelEn!, ta: step.cancelTa!, hi: step.cancelHi!, kn: step.cancelKn!, te: step.cancelTe!, ml: step.cancelMl!);

        final p = SaarthiPalette.of(context);
        // Short screens keep the language rows and buttons in view: smaller hero.
        final compact = MediaQuery.sizeOf(context).height < 760;
        return SaarthiScaffold(
          body: SafeArea(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.md, SaarthiSpace.xl, 0),
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(SaarthiRadius.chip),
                    child: LinearProgressIndicator(
                      value: (_step + 1) / (_steps.length + 1),
                      minHeight: 6,
                      backgroundColor: p.card,
                    ),
                  ),
                ),
                Expanded(
                  child: SingleChildScrollView(
                        padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.lg, SaarthiSpace.xl, 0),
                        child: isConsent
                            ? Column(
                                crossAxisAlignment: CrossAxisAlignment.stretch,
                                children: [
                                  const SizedBox(height: SaarthiSpace.sm),
                                  const Align(alignment: Alignment.centerLeft, child: SaarthiWordmark(size: 26)),
                                  const SizedBox(height: SaarthiSpace.lg),
                                  OnboardingConsentStep(
                                    lang: lang,
                                    consentTrace: _consentTrace,
                                    onTraceChanged: (v) => setState(() => _consentTrace = v),
                                  ),
                                  const SizedBox(height: SaarthiSpace.lg),
                                ],
                              )
                            : _buildStandardStep(context, lang, step!, p, compact),
                      ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.md, SaarthiSpace.xl, 0),
                  child: FilledButton(
                    key: isConsent ? const Key('consent_agree_btn') : null,
                    onPressed: _onAction,
                    style: FilledButton.styleFrom(
                      minimumSize: const Size.fromHeight(64),
                      textStyle: kBigButtonText,
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Flexible(child: Text(actionLabel, textAlign: TextAlign.center)),
                        const SizedBox(width: SaarthiSpace.md),
                        const Icon(Icons.arrow_forward_rounded, size: 28),
                      ],
                    ),
                  ),
                ),
                if (cancelLabel != null)
                  TextButton(
                    onPressed: _notNow,
                    child: Text(cancelLabel, style: const TextStyle(fontSize: 18)),
                  )
                else if (!isConsent && _step > 0 && _step < _steps.length - 1)
                  TextButton(
                    onPressed: _skipStep,
                    child: Text(
                      pickLang(lang, en: 'Skip for now', ta: 'இப்போதைக்கு தவிர்', hi: 'अभी छोड़ें', kn: 'ಈಗ ಬಿಟ್ಟುಬಿಡಿ', te: 'ఇప్పటికి దాటవేయండి', ml: 'ഇപ്പോൾ ഒഴിവാക്കുക'),
                      style: const TextStyle(fontSize: 18),
                    ),
                  )
                else
                  const SizedBox(height: SaarthiSpace.md),
                if (!compact) const SizedBox(height: SaarthiSpace.lg),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildStandardStep(
    BuildContext context,
    AppLanguage lang,
    _OnboardingStep step,
    SaarthiPalette p,
    bool compact,
  ) {
    final title = pickLang(lang, en: step.titleEn, ta: step.titleTa, hi: step.titleHi, kn: step.titleKn, te: step.titleTe, ml: step.titleMl);
    final body = pickLang(lang, en: step.bodyEn, ta: step.bodyTa, hi: step.bodyHi, kn: step.bodyKn, te: step.bodyTe, ml: step.bodyMl);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_step == 0) ...[
          if (compact)
            const Center(child: SaarthiWordmark(size: 34))
          else ...[
            const SizedBox(height: SaarthiSpace.lg),
            const Center(child: SaarthiBloom(size: 132, assemble: false)),
            const SizedBox(height: SaarthiSpace.md),
            Text(
              'Saarthi',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 44,
                fontWeight: FontWeight.w700,
                color: p.ink,
              ),
            ),
            const SizedBox(height: SaarthiSpace.sm),
            Text(
              pickLang(lang,
                  en: 'Your everyday companion on the smartphone',
                  ta: 'ஸ்மார்ட்போனில் உங்கள் அன்றாடத் துணை',
                  hi: 'स्मार्टफ़ोन पर आपका रोज़ का साथी',
                  kn: 'ಸ್ಮಾರ್ಟ್‌ಫೋನ್‌ನಲ್ಲಿ ನಿಮ್ಮ ದಿನನಿತ್ಯದ ಸಂಗಾತಿ',
                  te: 'స్మార్ట్‌ఫోన్‌లో మీ రోజువారీ తోడు',
                  ml: 'സ്മാർട്ട്ഫോണിൽ നിങ്ങളുടെ ദിവസേനയുള്ള കൂട്ടുകാരൻ'),
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 24, color: p.ink, height: 1.3),
            ),
          ],
          SizedBox(height: compact ? SaarthiSpace.md : SaarthiSpace.xl),
        ] else ...[
          const SizedBox(height: SaarthiSpace.sm),
          const Align(alignment: Alignment.centerLeft, child: SaarthiWordmark(size: 26)),
          const SizedBox(height: SaarthiSpace.xl),
          Align(alignment: Alignment.centerLeft, child: IconBadge(icon: _stepIcons[_step], size: 76)),
          const SizedBox(height: SaarthiSpace.lg),
        ],
        Container(
          padding: _step == 0 ? const EdgeInsets.all(SaarthiSpace.lg) : EdgeInsets.zero,
          decoration: _step == 0 ? softCard(p) : null,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                title,
                style: _step == 0
                    ? Theme.of(context).textTheme.titleLarge
                    : const TextStyle(fontSize: 32, fontWeight: FontWeight.w700, height: 1.2),
              ),
              const SizedBox(height: SaarthiSpace.md),
              Text(body, style: TextStyle(fontSize: 18, height: 1.45, color: p.ink)),
            ],
          ),
        ),
        const SizedBox(height: SaarthiSpace.lg),
      ],
    );
  }

  static const _stepIcons = <IconData>[
    Icons.favorite_rounded,
    Icons.accessibility_new_rounded,
    Icons.bubble_chart_rounded,
    Icons.mic_rounded,
    Icons.notifications_active_rounded,
    Icons.check_circle_rounded,
  ];
}

class _OnboardingStep {
  const _OnboardingStep({
    required this.titleEn,
    required this.titleTa,
    required this.titleHi,
    required this.titleKn,
    required this.titleTe,
    required this.titleMl,
    required this.bodyEn,
    required this.bodyTa,
    required this.bodyHi,
    required this.bodyKn,
    required this.bodyTe,
    required this.bodyMl,
    required this.sayEn,
    required this.sayTa,
    required this.sayHi,
    required this.sayKn,
    required this.sayTe,
    required this.sayMl,
    required this.actionEn,
    required this.actionTa,
    required this.actionHi,
    required this.actionKn,
    required this.actionTe,
    required this.actionMl,
    this.cancelEn,
    this.cancelTa,
    this.cancelHi,
    this.cancelKn,
    this.cancelTe,
    this.cancelMl,
  });

  final String titleEn;
  final String titleTa;
  final String titleHi;
  final String titleKn;
  final String titleTe;
  final String titleMl;
  final String bodyEn;
  final String bodyTa;
  final String bodyHi;
  final String bodyKn;
  final String bodyTe;
  final String bodyMl;
  /// One short, warm line spoken aloud for this step (the screen keeps the full text).
  final String sayEn;
  final String sayTa;
  final String sayHi;
  final String sayKn;
  final String sayTe;
  final String sayMl;
  final String actionEn;
  final String actionTa;
  final String actionHi;
  final String actionKn;
  final String actionTe;
  final String actionMl;
  final String? cancelEn;
  final String? cancelTa;
  final String? cancelHi;
  final String? cancelKn;
  final String? cancelTe;
  final String? cancelMl;
}
