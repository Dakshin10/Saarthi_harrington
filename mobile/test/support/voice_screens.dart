import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/features/conversation/conversation_controller.dart';
import 'package:saarthi/features/voice_session/voice_session_copy.dart';
import 'package:saarthi/features/voice_session/voice_session_driver.dart';
import 'package:saarthi/features/voice_session/voice_session_screen.dart';

/// The voice screen while it listens. The online check never answers, so it stays there.
Widget voiceListening(AppLanguage lang) {
  final controller = ConversationController(connectivityChecker: () => Completer<bool>().future);
  controller.voice.open(listen: true);
  return VoiceSessionScreen(controller: controller);
}

/// The voice screen asking a yes/no question.
Widget voiceConfirming(AppLanguage lang) {
  final controller = ConversationController(connectivityChecker: () async => true);
  controller.voice.open(listen: false, typed: true);
  controller.voice.startPrepared(VoiceReply(
    sentence: voiceShallIGuide(lang),
    choices: [voiceYes(lang), voiceNo(lang)],
    isYesNo: true,
    launch: () async => true,
  ));
  return VoiceSessionScreen(controller: controller);
}

/// The voice screen without internet, with the quick guides.
Widget voiceOfflineScreen(AppLanguage lang) {
  final controller = ConversationController(connectivityChecker: () async => false);
  controller.voice.open(listen: true);
  return VoiceSessionScreen(controller: controller);
}
