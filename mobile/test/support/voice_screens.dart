import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:saarthi/core/action_mode.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/voice_session/voice_session_copy.dart';
import 'package:saarthi/features/voice_session/voice_session_driver.dart';
import 'package:saarthi/features/main/main_screen.dart';

/// The main screen while Saarthi listens. The online check never answers, so it stays there.
Widget voiceListening(AppLanguage lang) {
  final controller = ConversationController(connectivityChecker: () => Completer<bool>().future);
  controller.voice.open(listen: true);
  return MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller);
}

/// The main screen asking a yes/no question.
Widget voiceConfirming(AppLanguage lang) {
  final controller = ConversationController(connectivityChecker: () async => true);
  controller.voice.open(listen: false, typed: true);
  controller.voice.startPrepared(VoiceReply(
    sentence: voiceShallIGuide(lang),
    choices: [voiceYes(lang), voiceNo(lang)],
    isYesNo: true,
    launch: () async => true,
  ));
  return MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller);
}

/// The main screen in Action Mode, with the plan showing just before Saarthi opens the other app.
/// Turns Action Mode on; call ActionMode.reset() afterwards.
Widget voiceStartingAction(AppLanguage lang) {
  ActionMode.available.value = true;
  ActionMode.consent.value = true;
  ActionMode.mode.value = AssistMode.action;
  final controller = ConversationController(connectivityChecker: () => Completer<bool>().future);
  controller.voice.open(listen: false, typed: true);
  controller.voice.submit('Send good morning to my own chat on WhatsApp.', fromVoice: false);
  controller.voice.startPrepared(VoiceReply(
    sentence: ActionModeDisclosure.starting(lang),
    launch: () => Completer<bool>().future,
  ));
  return MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller);
}

/// The main screen without internet, with the quick guides.
Widget voiceOfflineScreen(AppLanguage lang) {
  final controller = ConversationController(connectivityChecker: () async => false);
  controller.voice.open(listen: true);
  return MainScreen(accessibilityEnabled: true, familyPolling: false, controller: controller);
}
