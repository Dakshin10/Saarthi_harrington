import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'saarthi_bridge.dart';

/// U16: user settings, saved on the phone (fixes B-06). Smart sight is ON by default (owner decision,
/// 2026-12-19: vision is part of how Saarthi works); every other consent defaults OFF.
@immutable
class SaarthiSettings {
  const SaarthiSettings({
    this.speechRate = 0.85,
    this.captionScript = 'native',
    this.alwaysConfirm = false,
    this.smartSight = true,
    this.shareContactNames = false,
    this.orbAlwaysAvailable = false,
    this.naturalVoice = true,
    this.voice = defaultVoice,
    this.stopWhenISpeak = false,
    this.keepListening = true,
  });

  /// Spoken guidance speed (0.6–1.2).
  final double speechRate;

  /// 'native' | 'latin' | 'english'.
  final String captionScript;

  /// Always show "I understood this" before guidance (otherwise only when unsure, U6).
  final bool alwaysConfirm;

  /// Smart sight: on-screen picture help when the accessibility tree is not enough. Separate consent.
  final bool smartSight;

  final bool shareContactNames;

  /// U17: show the Saarthi bubble in other apps even when no guide is running. Off by default.
  final bool orbAlwaysAvailable;

  /// Natural voice (Sarvam / ElevenLabs) when online. Off, or offline: the phone's own voice.
  final bool naturalVoice;

  /// A09: Saarthi speaks as a 'daughter' or a 'son'. Daughter is the voice shipped before.
  final String voice;

  /// A07: speaking over Saarthi stops its voice. OFF until a device run shows no false stops.
  final bool stopWhenISpeak;

  /// After Saarthi asks a question the mic stays ready for 5 s (never over media). ON by default.
  final bool keepListening;

  static const defaultVoice = 'daughter';
  static const voices = ['daughter', 'son'];

  static const minRate = 0.6, maxRate = 1.2;

  double get clampedRate => speechRate.clamp(minRate, maxRate).toDouble();

  SaarthiSettings copyWith({
    double? speechRate,
    String? captionScript,
    bool? alwaysConfirm,
    bool? smartSight,
    bool? shareContactNames,
    bool? orbAlwaysAvailable,
    bool? naturalVoice,
    String? voice,
    bool? stopWhenISpeak,
    bool? keepListening,
  }) =>
      SaarthiSettings(
        speechRate: speechRate ?? this.speechRate,
        captionScript: captionScript ?? this.captionScript,
        alwaysConfirm: alwaysConfirm ?? this.alwaysConfirm,
        smartSight: smartSight ?? this.smartSight,
        shareContactNames: shareContactNames ?? this.shareContactNames,
        orbAlwaysAvailable: orbAlwaysAvailable ?? this.orbAlwaysAvailable,
        naturalVoice: naturalVoice ?? this.naturalVoice,
        voice: voice ?? this.voice,
        stopWhenISpeak: stopWhenISpeak ?? this.stopWhenISpeak,
        keepListening: keepListening ?? this.keepListening,
      );
}

/// The three speaking speeds offered at first run. Each is a real [SaarthiSettings.speechRate]:
/// the phone voice applies it with setSpeechRate and the natural voice sends it as Sarvam's pace.
enum SpeechPace {
  slow(0.7),
  medium(0.85),
  fast(1.05);

  const SpeechPace(this.rate);

  final double rate;

  /// The preset closest to [rate], so a rate set with the Settings slider still shows a choice.
  static SpeechPace nearest(double rate) {
    var best = SpeechPace.medium;
    for (final p in SpeechPace.values) {
      if ((p.rate - rate).abs() < (best.rate - rate).abs()) best = p;
    }
    return best;
  }
}

class SettingsStore {
  static const _rate = 'settings_speech_rate';
  static const _script = 'settings_caption_script';
  static const _confirm = 'settings_always_confirm';
  static const _smartSight = 'settings_smart_sight';
  static const _contacts = 'settings_share_contact_names';
  static const _orb = 'settings_orb_always_available';
  static const _naturalVoice = 'settings_natural_voice';
  static const _voice = 'settings_voice';
  static const _stopWhenISpeak = 'settings_stop_when_i_speak';
  static const _keepListening = 'settings_keep_listening';

  /// Latest settings for screens that react to them (e.g. the Smart sight indicator).
  static final ValueNotifier<SaarthiSettings> current = ValueNotifier(const SaarthiSettings());

  static Future<SaarthiSettings> load() async {
    var s = const SaarthiSettings();
    try {
      final p = await SharedPreferences.getInstance();
      s = SaarthiSettings(
        speechRate: p.getDouble(_rate) ?? s.speechRate,
        captionScript: p.getString(_script) ?? s.captionScript,
        alwaysConfirm: p.getBool(_confirm) ?? false,
        smartSight: p.getBool(_smartSight) ?? s.smartSight,
        shareContactNames: p.getBool(_contacts) ?? false,
        orbAlwaysAvailable: p.getBool(_orb) ?? false,
        naturalVoice: p.getBool(_naturalVoice) ?? s.naturalVoice,
        voice: _knownVoice(p.getString(_voice)),
        stopWhenISpeak: p.getBool(_stopWhenISpeak) ?? false,
        keepListening: p.getBool(_keepListening) ?? true,
      );
    } catch (_) {
      // Storage unavailable (tests without mocks): defaults.
    }
    current.value = s;
    return s;
  }

  static Future<void> save(SaarthiSettings s) async {
    current.value = s;
    try {
      final p = await SharedPreferences.getInstance();
      await p.setDouble(_rate, s.clampedRate);
      await p.setString(_script, s.captionScript);
      await p.setBool(_confirm, s.alwaysConfirm);
      await p.setBool(_smartSight, s.smartSight);
      await p.setBool(_contacts, s.shareContactNames);
      await p.setBool(_orb, s.orbAlwaysAvailable);
      await p.setBool(_naturalVoice, s.naturalVoice);
      await p.setString(_voice, _knownVoice(s.voice));
      await p.setBool(_stopWhenISpeak, s.stopWhenISpeak);
      await p.setBool(_keepListening, s.keepListening);
    } catch (_) {}
    await SaarthiBridge.applySettings(
      smartSight: s.smartSight,
      speechRate: s.clampedRate,
      orbAlwaysAvailable: s.orbAlwaysAvailable,
      naturalVoice: s.naturalVoice,
      voice: _knownVoice(s.voice),
      stopWhenISpeak: s.stopWhenISpeak,
      keepListening: s.keepListening,
    );
  }

  static String _knownVoice(String? v) =>
      SaarthiSettings.voices.contains(v) ? v! : SaarthiSettings.defaultVoice;
}
