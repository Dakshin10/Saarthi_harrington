import 'dart:async';

import 'package:permission_handler/permission_handler.dart';

import '../../../core/app_language.dart';
import '../../../core/backend_api.dart';
import '../../../core/saarthi_bridge.dart';
import '../../../core/speech_to_text.dart';

/// Result of one "say your name" attempt.
enum HeardKind { text, nothing, micDenied }

class HeardName {
  const HeardName(this.kind, [this.text = '']);

  final HeardKind kind;
  final String text;
}

/// How the welcome flow talks and listens. One live implementation over the app's existing voice
/// pipeline; tests pass a fake.
abstract class WelcomeVoice {
  /// Speaks [text] and completes when playback has finished (never throws).
  Future<void> say(String text, AppLanguage lang);

  /// Asks for the microphone only now, then records one utterance and transcribes it.
  Future<HeardName> listenForName(AppLanguage lang);

  /// Closes the microphone if it is open.
  Future<void> stopListening();
}

/// Uses the phone's own speech: natural voice through the backend when it can be reached, else the
/// phone voice. Speech recognition is the same path as the chat screen (streaming, then upload).
class LiveWelcomeVoice implements WelcomeVoice {
  const LiveWelcomeVoice();

  static const _voicePrepTimeout = Duration(seconds: 3);

  Future<void> _prepare(AppLanguage lang) async {
    try {
      await SaarthiBackendApi.shared.prepareVoice(lang).timeout(_voicePrepTimeout);
    } catch (_) {
      // Offline or slow backend: the phone voice speaks instead.
    }
  }

  @override
  Future<void> say(String text, AppLanguage lang) async {
    await _prepare(lang);
    await SaarthiBridge.speakAndWait(text, lang.code);
  }

  @override
  Future<HeardName> listenForName(AppLanguage lang) async {
    try {
      if (!(await Permission.microphone.request()).isGranted) return const HeardName(HeardKind.micDenied);
    } catch (_) {
      return const HeardName(HeardKind.micDenied);
    }
    await _prepare(lang);
    final text = await SpeechToText.shared.hear(lang);
    return text == null ? const HeardName(HeardKind.nothing) : HeardName(HeardKind.text, text);
  }

  @override
  Future<void> stopListening() => SaarthiBridge.stopVoiceInput();
}
