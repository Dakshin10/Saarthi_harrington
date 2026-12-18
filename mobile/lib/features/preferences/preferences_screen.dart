import 'package:flutter/material.dart';

import '../../companion/companion_bridge.dart';
import '../../companion/family/sharing_control.dart';
import '../../companion/scam_shield_settings.dart';
import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/cloud_vision_consent.dart';
import '../../core/conversation_language.dart';
import '../../core/design_tokens.dart';
import '../../core/ocr_models_copy.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/saarthi_ui.dart';
import '../../core/settings_store.dart';
import '../main/action_mode_widgets.dart';
import 'preferences_more_section.dart';

/// Tells the server about the Smart sight consent (defaults to the live backend).
typedef SmartSightConsentSender = Future<void> Function(bool on);

/// Settings (U16). Everything is saved on the phone (B-06). Every consent starts OFF.
/// Top "Simple" section covers language and voice; everything else sits under
/// "More settings (for family)". Medicines and Family pairing are opened from the Main screen only.
class PreferencesScreen extends StatefulWidget {
  const PreferencesScreen({super.key, this.onSmartSightConsent, this.onCloudVisionConsent});

  final SmartSightConsentSender? onSmartSightConsent;
  final CloudVisionConsentSender? onCloudVisionConsent;

  @override
  State<PreferencesScreen> createState() => _PreferencesScreenState();
}

class _PreferencesScreenState extends State<PreferencesScreen> {
  final TextEditingController _serverController = TextEditingController();
  SaarthiSettings _settings = SettingsStore.current.value;
  CloudVisionConsentState _cloudVision = CloudVisionConsentStore.current.value;
  bool _familyStatusConsent = false;
  OcrModelStatus _ocrStatus = OcrModelStatus.initial();
  String? _ocrNotice;
  String? _serverStatus;
  ConnectionDiagnostics? _diagnostics;
  bool _testingConnection = false;

  @override
  void initState() {
    super.initState();
    SettingsStore.load().then((s) {
      if (mounted) setState(() => _settings = s);
    });
    CloudVisionConsentStore.load().then((c) {
      if (mounted) setState(() => _cloudVision = c);
    });
    SaarthiBackendApi.shared.loadCustomBaseUrl().then((saved) {
      if (mounted && saved != null) _serverController.text = saved;
    });
    _loadFamilyState();
    _refreshOcrStatus();
  }

  Future<void> _refreshOcrStatus() async {
    final s = await SaarthiBridge.getOcrModelStatus(language: appLanguage.value.code);
    if (mounted) setState(() => _ocrStatus = s);
  }

  Future<void> _downloadOcrModels(AppLanguage lang) async {
    setState(() => _ocrNotice = null);
    final s = await SaarthiBridge.downloadOcrModels(language: lang.code);
    if (mounted) setState(() => _ocrStatus = s);
  }

  Future<void> _deleteOcrModels(AppLanguage lang) async {
    await SaarthiBridge.deleteOcrModels();
    final s = await SaarthiBridge.getOcrModelStatus(language: lang.code);
    if (!mounted) return;
    setState(() {
      _ocrStatus = s;
      _ocrNotice = OcrModelsCopy.deletedNotice(lang);
    });
  }

  Future<void> _setOcrWifiOnly(bool wifiOnly) async {
    setState(() => _ocrStatus = _ocrStatus.copyWith(wifiOnly: wifiOnly));
    await SaarthiBridge.setOcrWifiOnly(wifiOnly);
  }

  Future<void> _loadFamilyState() async {
    final consent = (await CompanionBridge.getConsents())['share_with_family'] ?? false;
    if (mounted) setState(() => _familyStatusConsent = consent);
  }

  @override
  void dispose() {
    _serverController.dispose();
    super.dispose();
  }

  Future<void> _update(SaarthiSettings next) async {
    setState(() => _settings = next);
    await SettingsStore.save(next);
  }

  Future<void> _sendConsent(bool on) async {
    final send = widget.onSmartSightConsent;
    if (send != null) {
      await send(on);
      return;
    }
    try {
      await SaarthiBackendApi.shared.updateConsentPreferences(
        lang: appLanguage.value,
        consentTrace: false,
        visualFallback: on,
      );
    } catch (_) {}
  }

  Future<void> _setSmartSight(AppLanguage lang, bool on) async {
    if (on) {
      final allowed = await showDialog<bool>(
        context: context,
        builder: (_) => SmartSightConsentDialog(lang: lang),
      );
      if (allowed != true || !mounted) return;
    }
    await _update(_settings.copyWith(smartSight: on));
    await _sendConsent(on);
    if (!on) await SaarthiBridge.deleteOcrModels();
    await _refreshOcrStatus();
  }

  Future<void> _setCloudVision(AppLanguage lang, bool on) async {
    if (on) {
      final agreed = await showDialog<bool>(
        context: context,
        builder: (_) => CloudVisionConsentDialog(lang: lang),
      );
      if (agreed != true || !mounted) return;
    }
    setState(() {
      _cloudVision = CloudVisionConsentState(
        granted: on,
        disclosureVersion: on ? CloudVisionDisclosure.version : null,
      );
    });
    await CloudVisionConsentStore.set(
      granted: on,
      send: widget.onCloudVisionConsent ??
          (granted, version) => SaarthiBackendApi.shared.updateCloudVisionConsent(
                lang: appLanguage.value,
                granted: granted,
                disclosureVersion: version,
              ),
    );
  }

  Future<void> _toggleFamilyConsent(AppLanguage lang, bool on) async {
    if (!on) {
      final done = await liveSharingControl(context).stopSharing(source: 'settings');
      if (done != null && mounted) setState(() => _familyStatusConsent = false);
      return;
    }
    if (!await confirmConsentDisclosure(context, lang, 'share_with_family')) return;
    await CompanionBridge.setConsent('share_with_family', true);
    await _loadFamilyState();
  }

  Future<void> _saveServerUrl(AppLanguage lang) async {
    await SaarthiBackendApi.shared.setCustomBaseUrl(_serverController.text);
    await _runConnectionDiagnostics(lang);
  }

  Future<void> _runConnectionDiagnostics(AppLanguage lang) async {
    setState(() => _testingConnection = true);
    final diag = await SaarthiBackendApi.shared.diagnoseConnections(lang);
    if (!mounted) return;
    setState(() {
      _testingConnection = false;
      _diagnostics = diag;
      if (diag.activeBase != null) {
        final modeLabel = switch (diag.status) {
          BackendStatus.connected => 'Connected',
          BackendStatus.degraded => 'Connected (quick guide mode — AI degraded)',
          BackendStatus.rateLimited => 'Connected (rate limited)',
          BackendStatus.unreachable => 'Unreachable',
        };
        _serverStatus = '$modeLabel: ${diag.activeBase}';
      } else {
        _serverStatus = pickLang(
          lang,
          en: 'Server unreachable on all candidates',
          ta: 'எந்த முகவரியிலும் சர்வர் கிடைக்கவில்லை',
          hi: 'किसी भी पते पर सर्वर उपलब्ध नहीं है',
          kn: 'ಯಾವುದೇ ವಿಳಾಸದಲ್ಲಿ ಸರ್ವರ್ ಸಿಗುತ್ತಿಲ್ಲ',
          te: 'ఏ చిరునామాలోనూ సర్వర్ అందుబాటులో లేదు',
          ml: 'ഒരു വിലാസത്തിലും സെർവർ ലഭ്യമല്ല',
        );
      }
    });
  }

  Future<void> _resetServerUrl() async {
    _serverController.clear();
    await SaarthiBackendApi.shared.setCustomBaseUrl(null);
    if (!mounted) return;
    setState(() {
      _serverStatus = null;
      _diagnostics = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<AppLanguage>(
      valueListenable: appLanguage,
      builder: (context, lang, _) {
        final p = SaarthiPalette.of(context);
        final rate = _settings.clampedRate;
        return Scaffold(
          appBar: AppBar(
            toolbarHeight: 76,
            titleSpacing: SaarthiSpace.lg,
            title: const SaarthiWordmark(size: 28),
            flexibleSpace: const SafeArea(
              child: Align(alignment: Alignment.topRight, child: LeafSprig(width: 72, height: 76)),
            ),
          ),
          body: ListView(
            key: const Key('settings_list'),
            padding: const EdgeInsets.all(SaarthiSpace.lg),
            children: [
              SaarthiPageTitle(
                title: pickLang(lang,
                    en: 'Settings', ta: 'அமைப்புகள்', hi: 'सेटिंग्स', kn: 'ಸೆಟ್ಟಿಂಗ್ಸ್', te: 'సెట్టింగ్స్', ml: 'സെറ്റിംഗ്സ്'),
                subtitle: pickLang(lang,
                    en: 'Make Saarthi work the way you like.',
                    ta: 'சாரதி உங்கள் விருப்பப்படி செயல்படட்டும்.',
                    hi: 'सारथी को अपनी पसंद से चलाएँ।',
                    kn: 'ಸಾರಥಿಯನ್ನು ನಿಮಗೆ ಇಷ್ಟವಾದಂತೆ ಹೊಂದಿಸಿ.',
                    te: 'సారథిని మీకు నచ్చినట్లు పనిచేసేలా చేయండి.',
                    ml: 'സാരഥിയെ നിങ്ങൾക്ക് ഇഷ്ടമുള്ളതുപോലെ ക്രമീകരിക്കൂ.'),
              ),
              const SizedBox(height: SaarthiSpace.lg),
              _LanguageCard(
                cardKey: const Key('settings_app_language'),
                title: pickLang(lang, en: 'App language', ta: 'செயலி மொழி', hi: 'ऐप की भाषा', kn: 'ಆಪ್ ಭಾಷೆ', te: 'యాప్ భాష', ml: 'ആപ്പ് ഭാഷ'),
                subtitle: pickLang(lang,
                    en: 'Buttons, menus and messages on the screen.',
                    ta: 'திரையில் உள்ள பொத்தான்கள், மெனுக்கள், செய்திகள்.',
                    hi: 'स्क्रीन पर बटन, मेन्यू और संदेश।',
                    kn: 'ಸ್ಕ್ರೀನ್‌ನ ಬಟನ್‌ಗಳು, ಮೆನುಗಳು ಮತ್ತು ಸಂದೇಶಗಳು.',
                    te: 'స్క్రీన్‌పై బటన్లు, మెనూలు, సందేశాలు.',
                    ml: 'സ്ക്രീനിലെ ബട്ടണുകൾ, മെനുകൾ, സന്ദേശങ്ങൾ.'),
                selected: lang,
                onChanged: appLanguage.setLanguage,
              ),
              const SizedBox(height: SaarthiSpace.md),
              ValueListenableBuilder<AppLanguage>(
                valueListenable: conversationLanguage,
                builder: (context, spoken, _) => _LanguageCard(
                  cardKey: const Key('settings_speaking_language'),
                  title: pickLang(lang, en: 'Speaking language', ta: 'பேசும் மொழி', hi: 'बोलचाल की भाषा', kn: 'ಮಾತನಾಡುವ ಭಾಷೆ', te: 'మాట్లాడే భాష', ml: 'സംസാര ഭാഷ'),
                  subtitle: pickLang(lang,
                      en: 'The language Saarthi speaks, listens and guides in. It can differ from the app language.',
                      ta: 'சாரதி பேசும், கேட்கும், வழிகாட்டும் மொழி. இது செயலி மொழியிலிருந்து வேறாக இருக்கலாம்.',
                      hi: 'जिस भाषा में सारथी बोलती, सुनती और राह दिखाती है। यह ऐप की भाषा से अलग हो सकती है।',
                      kn: 'ಸಾರಥಿ ಮಾತನಾಡುವ, ಕೇಳುವ, ದಾರಿ ತೋರಿಸುವ ಭಾಷೆ. ಇದು ಆಪ್ ಭಾಷೆಗಿಂತ ಬೇರೆ ಇರಬಹುದು.',
                      te: 'సారథి మాట్లాడే, వినే, దారి చూపే భాష. ఇది యాప్ భాషకు వేరుగా ఉండవచ్చు.',
                      ml: 'സാരഥി സംസാരിക്കുകയും കേൾക്കുകയും വഴികാട്ടുകയും ചെയ്യുന്ന ഭാഷ. ഇത് ആപ്പ് ഭാഷയിൽ നിന്ന് വ്യത്യസ്തമാകാം.'),
                  selected: spoken,
                  onChanged: conversationLanguage.setLanguage,
                ),
              ),
              const SizedBox(height: SaarthiSpace.md),
              ListTile(
                key: const Key('settings_speech_rate'),
                title: Text(
                  pickLang(lang,
                      en: 'How fast Saarthi speaks',
                      ta: 'சாரதி பேசும் வேகம்',
                      hi: 'सारथी कितनी तेज़ बोले',
                      kn: 'ಸಾರಥಿ ಎಷ್ಟು ವೇಗವಾಗಿ ಮಾತನಾಡಬೇಕು',
                      te: 'సారథి ఎంత వేగంగా మాట్లాడాలి',
                      ml: 'സാരഥി എത്ര വേഗത്തിൽ സംസാരിക്കണം'),
                ),
                subtitle: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Slider(
                      value: rate,
                      min: SaarthiSettings.minRate,
                      max: SaarthiSettings.maxRate,
                      divisions: 6,
                      label: '${rate.toStringAsFixed(2)}x',
                      semanticFormatterCallback: (v) => '${v.toStringAsFixed(2)}x',
                      onChanged: (v) => setState(() => _settings = _settings.copyWith(speechRate: v)),
                      onChangeEnd: (v) => _update(_settings.copyWith(speechRate: v)),
                    ),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Flexible(child: Text(pickLang(lang, en: 'Slower', ta: 'மெதுவாக', hi: 'धीमा', kn: 'ನಿಧಾನ', te: 'నెమ్మది', ml: 'പതുക്കെ'))),
                        Flexible(
                          child: Text(pickLang(lang, en: 'Faster', ta: 'வேகமாக', hi: 'तेज़', kn: 'ವೇಗ', te: 'వేగం', ml: 'വേഗത്തിൽ'),
                              textAlign: TextAlign.end),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              SwitchListTile(
                key: const Key('settings_natural_voice'),
                secondary: Icon(Icons.record_voice_over_outlined, color: p.inkMuted),
                title: Text(
                  pickLang(lang, en: 'Natural voice', ta: 'இயல்பான குரல்', hi: 'स्वाभाविक आवाज़', kn: 'ಸಹಜ ಧ್ವನಿ', te: 'సహజమైన స్వరం', ml: 'സ്വാഭാവിക ശബ്ദം'),
                ),
                subtitle: Text(
                  pickLang(
                    lang,
                    en: 'On: a clearer, human-like voice. The words Saarthi speaks are sent to our server and a voice service (Sarvam or ElevenLabs). Off, or without internet: the phone voice.',
                    ta: 'இயக்கினால்: தெளிவான, மனிதர் போன்ற குரல். சாரதி பேசும் வார்த்தைகள் எங்கள் சேவையகத்துக்கும் குரல் சேவைக்கும் (Sarvam அல்லது ElevenLabs) அனுப்பப்படும். அணைத்தால் அல்லது இணையம் இல்லையெனில்: தொலைபேசியின் குரல்.',
                    hi: 'चालू: साफ़, इंसान जैसी आवाज़। सारथी जो शब्द बोलता है वे हमारे सर्वर और आवाज़ सेवा (Sarvam या ElevenLabs) को भेजे जाते हैं। बंद, या इंटरनेट न हो तो: फ़ोन की आवाज़।',
                    kn: 'ಆನ್: ಸ್ಪಷ್ಟವಾದ, ಮನುಷ್ಯರಂತಹ ಧ್ವನಿ. ಸಾರಥಿ ಹೇಳುವ ಪದಗಳನ್ನು ನಮ್ಮ ಸರ್ವರ್ ಮತ್ತು ಧ್ವನಿ ಸೇವೆಗೆ (Sarvam ಅಥವಾ ElevenLabs) ಕಳುಹಿಸಲಾಗುತ್ತದೆ. ಆಫ್, ಅಥವಾ ಇಂಟರ್ನೆಟ್ ಇಲ್ಲದಿದ್ದರೆ: ಫೋನ್‌ನ ಧ್ವನಿ.',
                    te: 'ఆన్: స్పష్టమైన, మనిషిలాంటి స్వరం. సారథి పలికే మాటలు మా సర్వర్‌కు మరియు వాయిస్ సేవకు (Sarvam లేదా ElevenLabs) పంపబడతాయి. ఆఫ్, లేదా ఇంటర్నెట్ లేకపోతే: ఫోన్ స్వరం.',
                    ml: 'ഓൺ: വ്യക്തമായ, മനുഷ്യനെപ്പോലെയുള്ള ശബ്ദം. സാരഥി പറയുന്ന വാക്കുകൾ ഞങ്ങളുടെ സെർവറിലേക്കും ശബ്ദ സേവനത്തിലേക്കും (Sarvam അല്ലെങ്കിൽ ElevenLabs) അയക്കും. ഓഫ്, അല്ലെങ്കിൽ ഇന്റർനെറ്റ് ഇല്ലെങ്കിൽ: ഫോണിന്റെ ശബ്ദം.',
                  ),
                ),
                value: _settings.naturalVoice,
                onChanged: (v) => _update(_settings.copyWith(naturalVoice: v)),
              ),
              ListTile(
                key: const Key('settings_voice'),
                leading: Icon(Icons.face_outlined, color: p.inkMuted),
                title: Text(pickLang(lang, en: "Saarthi's voice", ta: 'சாரதியின் குரல்', hi: 'सारथी की आवाज़', kn: 'ಸಾರಥಿಯ ಧ್ವನಿ', te: 'సారథి స్వరం', ml: 'സാരഥിയുടെ ശബ്ദം')),
                subtitle: Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: SegmentedButton<String>(
                    segments: [
                      ButtonSegment(
                        value: 'daughter',
                        label: Text(pickLang(lang, en: 'Ishita', ta: 'இஷிதா', hi: 'इशिता', kn: 'ಇಶಿತಾ', te: 'ఇషిత', ml: 'ഇഷിത')),
                      ),
                      ButtonSegment(
                        value: 'son',
                        label: Text(pickLang(lang, en: 'Manan', ta: 'மனன்', hi: 'मनन', kn: 'ಮನನ್', te: 'మనన్', ml: 'മനൻ')),
                      ),
                    ],
                    selected: {_settings.voice},
                    onSelectionChanged: (v) => _update(_settings.copyWith(voice: v.first)),
                  ),
                ),
              ),
              ActionModeSettingsTile(lang: lang),
              const Divider(height: SaarthiSpace.xl),
              PreferencesMoreSection(
                lang: lang,
                settings: _settings,
                cloudVision: _cloudVision,
                familyStatusConsent: _familyStatusConsent,
                ocrStatus: _ocrStatus,
                ocrNotice: _ocrNotice,
                serverController: _serverController,
                serverStatus: _serverStatus,
                diagnostics: _diagnostics,
                testingConnection: _testingConnection,
                onUpdateSettings: _update,
                onSetSmartSight: (v) => _setSmartSight(lang, v),
                onSetCloudVision: (v) => _setCloudVision(lang, v),
                onToggleFamilyConsent: (v) => _toggleFamilyConsent(lang, v),
                onDownloadOcr: () => _downloadOcrModels(lang),
                onDeleteOcr: () => _deleteOcrModels(lang),
                onSetOcrWifiOnly: _setOcrWifiOnly,
                onSaveServerUrl: () => _saveServerUrl(lang),
                onRunDiagnostics: () => _runConnectionDiagnostics(lang),
                onResetServerUrl: _resetServerUrl,
              ),
            ],
          ),
        );
      },
    );
  }
}

class _LanguageCard extends StatelessWidget {
  const _LanguageCard({
    required this.cardKey,
    required this.title,
    required this.subtitle,
    required this.selected,
    required this.onChanged,
  });

  final Key cardKey;
  final String title;
  final String subtitle;
  final AppLanguage selected;
  final ValueChanged<AppLanguage> onChanged;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(SaarthiSpace.lg),
        child: Column(
          key: cardKey,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            Text(subtitle, style: TextStyle(fontSize: SaarthiType.body, color: p.inkMuted)),
            const SizedBox(height: SaarthiSpace.md),
            LanguageSelectorSection(
              selected: selected,
              showTitle: false,
              onChanged: onChanged,
            ),
          ],
        ),
      ),
    );
  }
}
