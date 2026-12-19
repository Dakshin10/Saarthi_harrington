import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/saarthi_glass.dart';
import '../../core/user_profile.dart';
import 'onboarding_screen.dart';
import 'welcome/welcome_flow.dart';
import 'welcome/welcome_machine.dart';
import 'welcome/welcome_voice.dart';

/// The app's first screen. A new install meets Saarthi through the welcome flow, then the existing
/// privacy, permission and consent steps (OnboardingScreen). Anyone who already finished either
/// goes straight to OnboardingScreen, which sends a set-up phone home without asking again.
class FirstRunGate extends StatefulWidget {
  const FirstRunGate({super.key, this.speak, this.voice = const LiveWelcomeVoice()});

  /// Passed to OnboardingScreen (tests replace the phone's speech).
  final Future<void> Function(String text, String languageCode)? speak;
  final WelcomeVoice voice;

  @override
  State<FirstRunGate> createState() => _FirstRunGateState();
}

class _FirstRunGateState extends State<FirstRunGate> {
  bool? _needsWelcome;

  @override
  void initState() {
    super.initState();
    _decide();
  }

  Future<void> _decide() async {
    final needs = await needsWelcome();
    if (mounted) setState(() => _needsWelcome = needs);
  }

  /// True only for a phone that has done neither the welcome nor the older onboarding, and has no
  /// saved name (installs from before the welcome existed keep their setup).
  static Future<bool> needsWelcome() async {
    if (await WelcomeStore.isDone()) return false;
    try {
      final prefs = await SharedPreferences.getInstance();
      if (prefs.getBool(kOnboardingDoneKey) ?? false) return false;
    } catch (_) {}
    final profile = await UserProfileStore.load();
    return profile.name?.isEmpty ?? true;
  }

  @override
  Widget build(BuildContext context) {
    final needs = _needsWelcome;
    if (needs == null) return const SaarthiScaffold(body: SizedBox.shrink());
    if (!needs) return OnboardingScreen(speak: widget.speak);
    return WelcomeFlow(
      voice: widget.voice,
      onFinished: () => setState(() => _needsWelcome = false),
    );
  }
}
