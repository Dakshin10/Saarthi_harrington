import 'dart:typed_data';

import 'app_language.dart';
import 'backend_api.dart';
import 'saarthi_bridge.dart';

typedef ListenFn = Future<VoiceHeard?> Function(String language);
typedef TranscribeFn = Future<String?> Function(Uint8List wav, AppLanguage lang);
typedef DeviceRecognizeFn = Future<DeviceHeard> Function(String language, Uint8List? wav);

/// The one speech-to-text path for every screen:
/// 1. Saarthi's backend (streamed while recording, else the clip upload);
/// 2. when the backend gives no words, Android's own recogniser on the same clip (Android 13+);
/// 3. on older Android, Android's recogniser listens live once more.
///
/// Silence is not retried: when the recorder heard nobody, [listen] returns null.
class SpeechToText {
  SpeechToText({
    ListenFn? listen,
    TranscribeFn? transcribe,
    DeviceRecognizeFn? recognizeOnDevice,
  })  : _listen = listen ?? SaarthiBridge.listenAndTranscribe,
        _transcribe = transcribe ?? SaarthiBackendApi.shared.transcribeVoice,
        _device = recognizeOnDevice ?? _bridgeDevice;

  static SpeechToText shared = SpeechToText();

  final ListenFn _listen;
  final TranscribeFn _transcribe;
  final DeviceRecognizeFn _device;

  static Future<DeviceHeard> _bridgeDevice(String language, Uint8List? wav) =>
      SaarthiBridge.recognizeOnDevice(language, wav: wav);

  /// Records one utterance. Null when nothing was said or the mic could not record.
  Future<VoiceHeard?> listen(AppLanguage lang) => _listen(lang.code);

  /// Words for an utterance [listen] captured, trying each engine in turn. Null when none heard any.
  Future<String?> textOf(VoiceHeard heard, AppLanguage lang) async {
    final streamed = _clean(heard.text);
    if (streamed != null) return streamed;
    final wav = heard.wav;
    if (wav != null) {
      final uploaded = _clean(await _safe(() => _transcribe(wav, lang)));
      if (uploaded != null) return uploaded;
    } else if (heard.text != null) {
      // The backend streamed and heard nothing: the person did not speak.
      return null;
    }
    return _onDevice(lang, wav);
  }

  /// [listen] then [textOf] in one call.
  Future<String?> hear(AppLanguage lang) async {
    final heard = await listen(lang);
    return heard == null ? null : textOf(heard, lang);
  }

  Future<String?> _onDevice(AppLanguage lang, Uint8List? wav) async {
    if (wav != null) {
      final fromClip = await _safeDevice(lang.code, wav);
      final text = _clean(fromClip.text);
      if (text != null) return text;
      if (fromClip.error != DeviceHeard.clipUnsupported) return null;
    }
    // Older Android cannot take the clip: Android's recogniser listens once more.
    return _clean((await _safeDevice(lang.code, null)).text);
  }

  Future<DeviceHeard> _safeDevice(String language, Uint8List? wav) async {
    try {
      return await _device(language, wav);
    } catch (_) {
      return const DeviceHeard(error: 'failed');
    }
  }

  static Future<String?> _safe(Future<String?> Function() call) async {
    try {
      return await call();
    } catch (_) {
      return null;
    }
  }

  static String? _clean(String? text) {
    final t = text?.trim();
    return (t == null || t.isEmpty) ? null : t;
  }
}
