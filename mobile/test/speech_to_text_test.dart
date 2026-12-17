import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:saarthi/core/app_language.dart';
import 'package:saarthi/core/saarthi_bridge.dart';
import 'package:saarthi/core/speech_to_text.dart';

/// Records which engines ran, so each test can check the fallback order.
class Engines {
  Engines({this.heard, this.uploaded, this.clip, this.live});

  final VoiceHeard? heard;
  final String? uploaded;
  final DeviceHeard? clip;
  final DeviceHeard? live;
  final calls = <String>[];

  SpeechToText build() => SpeechToText(
        listen: (lang) async {
          calls.add('listen:$lang');
          return heard;
        },
        transcribe: (wav, lang) async {
          calls.add('upload');
          return uploaded;
        },
        recognizeOnDevice: (lang, wav) async {
          calls.add(wav == null ? 'device-live:$lang' : 'device-clip:$lang');
          return (wav == null ? live : clip) ?? const DeviceHeard();
        },
      );
}

final _wav = Uint8List.fromList(List.filled(64, 1));

void main() {
  test('streamed text is used and no fallback runs', () async {
    final e = Engines(heard: const VoiceHeard(text: ' Meena '));
    expect(await e.build().hear(AppLanguage.ta), 'Meena');
    expect(e.calls, ['listen:ta']);
  });

  test('silence returns null without any fallback', () async {
    final e = Engines();
    expect(await e.build().hear(AppLanguage.en), isNull);
    expect(e.calls, ['listen:en']);
  });

  test('backend streamed an empty answer: the person did not speak', () async {
    final e = Engines(heard: const VoiceHeard(text: ''));
    expect(await e.build().hear(AppLanguage.en), isNull);
    expect(e.calls, ['listen:en']);
  });

  test('clip upload is tried before Android', () async {
    final e = Engines(heard: VoiceHeard(wav: _wav), uploaded: 'hello');
    expect(await e.build().hear(AppLanguage.en), 'hello');
    expect(e.calls, ['listen:en', 'upload']);
  });

  test('backend fails: Android recognises the same clip', () async {
    final e = Engines(
      heard: VoiceHeard(wav: _wav),
      clip: const DeviceHeard(text: 'வணக்கம்'),
    );
    expect(await e.build().hear(AppLanguage.ta), 'வணக்கம்');
    expect(e.calls, ['listen:ta', 'upload', 'device-clip:ta']);
  });

  test('older Android cannot take the clip: it listens live once', () async {
    final e = Engines(
      heard: VoiceHeard(wav: _wav),
      clip: const DeviceHeard(error: DeviceHeard.clipUnsupported),
      live: const DeviceHeard(text: 'yes'),
    );
    expect(await e.build().hear(AppLanguage.hi), 'yes');
    expect(e.calls, ['listen:hi', 'upload', 'device-clip:hi', 'device-live:hi']);
  });

  test('Android heard nothing in the clip: no second listen', () async {
    final e = Engines(heard: VoiceHeard(wav: _wav), clip: const DeviceHeard());
    expect(await e.build().hear(AppLanguage.kn), isNull);
    expect(e.calls, ['listen:kn', 'upload', 'device-clip:kn']);
  });

  test('Android unavailable: null, nothing else runs', () async {
    final e = Engines(heard: VoiceHeard(wav: _wav), clip: const DeviceHeard(error: 'unavailable'));
    expect(await e.build().hear(AppLanguage.en), isNull);
    expect(e.calls, ['listen:en', 'upload', 'device-clip:en']);
  });

  test('a throwing backend upload still reaches Android', () async {
    final calls = <String>[];
    final stt = SpeechToText(
      listen: (_) async => VoiceHeard(wav: _wav),
      transcribe: (_, __) async => throw Exception('offline'),
      recognizeOnDevice: (lang, wav) async {
        calls.add('device');
        return const DeviceHeard(text: 'ok');
      },
    );
    expect(await stt.hear(AppLanguage.en), 'ok');
    expect(calls, ['device']);
  });

  test('textOf alone runs the same fallback for the chat screen', () async {
    final e = Engines(clip: const DeviceHeard(text: 'call son'));
    final stt = e.build();
    expect(await stt.textOf(VoiceHeard(wav: _wav), AppLanguage.en), 'call son');
    expect(e.calls, ['upload', 'device-clip:en']);
  });
}
