import 'package:flutter/material.dart';

import '../../core/app_language.dart';
import '../../core/backend_api.dart';
import '../../core/conversation_language.dart';
import '../../core/med_reminders.dart';
import '../../core/saarthi_bridge.dart';
import '../../core/speech_to_text.dart';
import '../../core/starter_curriculum.dart';
import '../companion_bridge.dart';
import '../med/med_bridge.dart';
import '../med/med_list_report.dart';
import '../memory/memory_bridge.dart';
import '../voice_answer.dart';
import 'family_link_api.dart';
import 'family_poller.dart';
import 'family_task_flow.dart';
import 'setup_report.dart';
import 'task_banner.dart';

/// Coordinates background Family Link polling, setup/medicine reporting, and family lesson invites
/// for the main screen without duplicating navigation shells.
class FamilySessionHost {
  FamilySessionHost({
    required BuildContext? Function() contextProvider,
    required Future<void> Function(CurriculumTask task) onRunLesson,
    bool startPolling = true,
  })  : _contextProvider = contextProvider,
        _onRunLesson = onRunLesson {
    if (startPolling) {
      _poller = FamilyPoller(
        api: _familyApi,
        say: _sayLine,
        onConnected: _onFamilyConnected,
        onConnectionStatus: _onFamilyConnectionStatus,
        onContactNumber: _onFamilyNumber,
        onMedicine: _onFamilyMedicine,
        onTaskOffer: offerFamilyTask,
        afterTick: _afterFamilyTick,
      )..start();
    }
    MedRemindersStore().migrate();
  }

  final BuildContext? Function() _contextProvider;
  final Future<void> Function(CurriculumTask task) _onRunLesson;

  FamilyPoller? _poller;
  late final FamilyLinkApi _familyApi = SaarthiBackendApi.shared.familyLink();
  late final SetupReporter _setupReporter =
      SetupReporter(read: readSetupSteps, send: _familyApi.reportSetup);
  late final MedListReporter _medListReporter =
      MedListReporter(read: _sharedMedicines, send: _familyApi.reportMedicines);

  final Map<String, (String, DateTime)> _awaitingDone = {};
  final Set<String> _stoppedReported = {};

  void dispose() {
    _poller?.stop();
  }

  /// Triggers an immediate poll tick when polling is enabled.
  Future<void> refreshNow() async {
    await _poller?.tick();
  }

  Future<void> _onFamilyConnectionStatus(bool connected) async {
    CompanionBridge.familyConnected.value = connected;
  }

  Future<List<MedReminderInfo>?> _sharedMedicines() async {
    final shared = (await CompanionBridge.getConsents())['share_with_family'] ?? false;
    return shared ? MedBridge.list() : null;
  }

  Future<void> _onFamilyConnected(String name, String? relation) async {
    await CompanionBridge.setFamilyLink(name: name);
    await MemoryBridge.savePerson(name: name, relation: relation);
  }

  Future<void> _onFamilyMedicine(FamilyMedicine m) async {
    await MedBridge.upsert(
      id: m.id,
      label: m.label,
      times: m.times,
      purpose: m.purpose,
      days: m.days,
      source: 'family',
    );
  }

  Future<void> _onFamilyNumber(String number) async {
    await CompanionBridge.setFamilyLink(phone: number);
    final name = await MemoryBridge.saveFamilyNumber(number);
    if (name != null) await _sayLine('memory.number_saved', {'family': name});
  }

  Future<void> offerFamilyTask(FamilyTaskOffer offer) async {
    final initialCtx = _contextProvider();
    if (initialCtx == null || !initialCtx.mounted) return;
    final lang = appLanguage.value;
    await waitInFront(
      inFront: appInFront,
      untilInFront: untilAppInFront,
      showBanner: () async => CompanionBridge.showTaskBanner(
        title: 'Saarthi',
        line: _bannerLine(offer.caregiverName, lang),
        open: pickLang(lang, en: 'Open', ta: 'திற', hi: 'खोलें', kn: 'ತೆರೆಯಿರಿ', te: 'తెరవండి', ml: 'തുറക്കുക'),
        later: pickLang(lang, en: 'Later', ta: 'பிறகு', hi: 'बाद में', kn: 'ನಂತರ', te: 'తర్వాత', ml: 'പിന്നീട്'),
      ),
      hideBanner: CompanionBridge.hideTaskBanner,
    );
    final ctx = _contextProvider();
    if (ctx == null || !ctx.mounted) return;
    DateTime? acceptedAt;
    final flow = FamilyTaskFlow(
      answer: (id, a) {
        if (a == 'accepted') {
          acceptedAt = DateTime.now();
          _awaitingDone[id] = (offer.skillId, acceptedAt!);
        }
        return _familyApi.answerTask(id, a);
      },
      askYesNo: (key, vars) async {
        final line = await CompanionBridge.getLine(key, lang.code, vars) ?? vars['skill'] ?? '';
        final dialogCtx = _contextProvider();
        if (dialogCtx == null || !dialogCtx.mounted) return false;
        return askFamilyTaskDialog(
          dialogCtx,
          line,
          () => SaarthiBridge.speak(line, lang.code),
          listen: () => _answerWindow(lang).listen(),
          stopListening: SaarthiBridge.stopVoiceInput,
        );
      },
      runGuide: _onRunLesson,
      verifiedSince: _verifiedSince,
      say: (key, vars) async => _sayLine(key, vars),
    );
    final result = await flow.handle(offer, lang);
    if (result != FamilyTaskResult.startedUnverified) _awaitingDone.remove(offer.taskId);
  }

  String _bannerLine(String caregiverName, AppLanguage lang) {
    final name = caregiverName.isEmpty
        ? pickLang(lang,
            en: 'Your family',
            ta: 'உங்கள் குடும்பம்',
            hi: 'आपके परिवार',
            kn: 'ನಿಮ್ಮ ಕುಟುಂಬ',
            te: 'మీ కుటుంబం',
            ml: 'നിങ്ങളുടെ കുടുംബം')
        : caregiverName;
    return pickLang(
      lang,
      en: '$name sent you a lesson.',
      ta: '$name ஒரு பாடம் அனுப்பியுள்ளார்.',
      hi: '$name ने एक पाठ भेजा है।',
      kn: '$name ನಿಮಗೆ ಒಂದು ಪಾಠ ಕಳುಹಿಸಿದ್ದಾರೆ.',
      te: '$name మీకు ఒక పాఠం పంపారు.',
      ml: '$name നിങ്ങൾക്ക് ഒരു പാഠം അയച്ചു.',
    );
  }

  AnswerWindow _answerWindow(AppLanguage lang) => AnswerWindow(
        mediaPlaying: SaarthiBridge.isMediaPlaying,
        stop: SaarthiBridge.stopVoiceInput,
        hear: () => SpeechToText.shared.hear(lang),
      );

  static Future<bool> _verifiedSince(String skillId, DateTime since) async =>
      FamilyTaskFlow.hasVerified(await SaarthiBridge.getTaskOutcomes(), skillId, since);

  Future<void> _afterFamilyTick() async {
    await _checkAwaitingDone();
    await MedBridge.flush();
    await _setupReporter.tick();
    await _medListReporter.tick();
  }

  Future<void> _checkAwaitingDone() async {
    if (_awaitingDone.isEmpty) return;
    final outcomes = await SaarthiBridge.getTaskOutcomes();
    for (final entry in _awaitingDone.entries.toList()) {
      final (skillId, since) = entry.value;
      if (FamilyTaskFlow.hasVerified(outcomes, skillId, since)) {
        if (await _familyApi.answerTask(entry.key, 'done')) _awaitingDone.remove(entry.key);
        continue;
      }
      if (!_stoppedReported.contains(entry.key) &&
          FamilyTaskFlow.hasStopped(outcomes, skillId, since) &&
          await _familyApi.answerTask(entry.key, 'stopped')) {
        _stoppedReported.add(entry.key);
      }
    }
  }

  Future<bool> _sayLine(String key, Map<String, String> vars) async {
    final code = conversationLanguage.value.code;
    final text = await CompanionBridge.getLine(key, code, vars);
    if (text == null) return false;
    await SaarthiBridge.speak(text, code);
    return true;
  }
}
