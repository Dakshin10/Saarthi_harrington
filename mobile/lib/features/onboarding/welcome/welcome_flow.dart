import 'dart:async';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../../companion/family/setup_report.dart' show kVoiceTestDoneKey;
import '../../../core/app_language.dart';
import '../../../core/conversation_language.dart';
import '../../../core/design_tokens.dart';
import '../../../core/saarthi_flower.dart';
import '../../../core/saarthi_glass.dart';
import '../../../core/saarthi_ui.dart';
import '../../../core/settings_store.dart';
import '../../../core/user_profile.dart';
import 'welcome_copy.dart';
import 'welcome_machine.dart';
import 'welcome_steps.dart';
import 'welcome_voice.dart';

/// What the voice is doing right now. Only one at a time: the mic never opens while Saarthi talks.
enum VoiceActivity { idle, speaking, listening }

/// First-run welcome: speaking language, name, age, voice, speed, app language, summary.
/// Progress is saved after every step, so a closed app resumes where it stopped.
class WelcomeFlow extends StatefulWidget {
  const WelcomeFlow({super.key, required this.onFinished, this.voice = const LiveWelcomeVoice()});

  /// Called once every choice has been written to the app's stores.
  final VoidCallback onFinished;
  final WelcomeVoice voice;

  @override
  State<WelcomeFlow> createState() => _WelcomeFlowState();
}

class _WelcomeFlowState extends State<WelcomeFlow> with WidgetsBindingObserver {
  WelcomeState _s = const WelcomeState();
  bool _loading = true;
  bool _finishing = false;
  VoiceActivity _activity = VoiceActivity.idle;

  /// Bumped on every screen change and interruption; a voice result from an older epoch is dropped.
  int _epoch = 0;

  bool _typing = false;
  String? _nameError;
  String? _ageError;
  bool _ageInvalid = false;
  bool _previewPlayed = false;
  final TextEditingController _nameCtrl = TextEditingController();
  final TextEditingController _ageCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _start();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _epoch++;
    if (_activity == VoiceActivity.listening) unawaited(widget.voice.stopListening());
    if (_activity == VoiceActivity.speaking) unawaited(widget.voice.stopSpeaking());
    _nameCtrl.dispose();
    _ageCtrl.dispose();
    super.dispose();
  }

  /// Leaving the app closes the mic; the screen stays where it was.
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused || state == AppLifecycleState.inactive) _interrupt();
  }

  void _interrupt() {
    if (_activity == VoiceActivity.idle) return;
    final wasListening = _activity == VoiceActivity.listening;
    final wasSpeaking = _activity == VoiceActivity.speaking;
    _epoch++;
    if (wasListening) unawaited(widget.voice.stopListening());
    if (wasSpeaking) unawaited(widget.voice.stopSpeaking());
    if (mounted) setState(() => _activity = VoiceActivity.idle);
  }

  Future<void> _start() async {
    final saved = await WelcomeStore.loadProgress();
    final settings = SettingsStore.current.value;
    final profile = UserProfileStore.current.value;
    final fresh = WelcomeState(
      draft: WelcomeDraft(
        conversation: conversationLanguage.value,
        uiLanguage: appLanguage.value,
        name: profile.name ?? '',
        age: profile.age,
        voice: settings.voice,
        pace: SpeechPace.nearest(settings.clampedRate),
      ),
    );
    if (!mounted) return;
    setState(() {
      _s = saved ?? fresh;
      _loading = false;
    });
    _prepareStage();
    _speakPrompt();
  }

  // --- Language shown on screen and spoken ---

  /// Questions mirror what Saarthi says, so they use the speaking language; the summary uses the
  /// app language just chosen.
  AppLanguage get _display => _s.stage == WelcomeStage.summary ? _s.draft.resolvedUi : _s.draft.conversation;
  AppLanguage get _spoken => _s.draft.conversation;

  // --- Transitions ---

  void _go(WelcomeState next, {bool typing = false, String? prefill, bool speak = true}) {
    if (identical(next, _s)) return;
    _interrupt();
    _epoch++;
    final stageChanged = next.stage != _s.stage;
    setState(() {
      _s = next;
      _typing = typing;
      _nameError = null;
      _ageError = null;
      _ageInvalid = false;
      if (prefill != null) _nameCtrl.text = prefill;
    });
    unawaited(WelcomeStore.saveProgress(next));
    if (stageChanged) {
      _prepareStage();
      if (speak) _speakPrompt();
    }
  }

  void _prepareStage() {
    if (_s.stage == WelcomeStage.age) _ageCtrl.text = _s.draft.age?.toString() ?? '';
    if (_s.stage == WelcomeStage.name && _nameCtrl.text.isEmpty) _nameCtrl.text = _s.draft.name;
  }

  /// Each screen's question is spoken once when it opens. The language screen stays quiet: the
  /// speaking language is not known yet.
  void _speakPrompt() {
    final line = switch (_s.stage) {
      WelcomeStage.language => null,
      WelcomeStage.name => WelcomeCopy.greeting,
      WelcomeStage.nameConfirm => WelcomeCopy.confirmQuestion,
      WelcomeStage.age => WelcomeCopy.ageQuestion,
      WelcomeStage.voice => WelcomeCopy.voiceQuestion,
      WelcomeStage.speed => WelcomeCopy.speedQuestion,
      WelcomeStage.uiLanguage => WelcomeCopy.uiQuestion,
      WelcomeStage.summary => WelcomeCopy.summarySpoken,
    };
    if (line != null) unawaited(_say(line.of(_spoken)));
  }

  Future<void> _say(String text) async {
    if (_activity == VoiceActivity.listening) return;
    final epoch = ++_epoch;
    setState(() => _activity = VoiceActivity.speaking);
    try {
      await widget.voice.say(text, _spoken);
    } catch (_) {
      // Speech failure never blocks the flow: every line is also on screen.
    }
    if (mounted && epoch == _epoch) setState(() => _activity = VoiceActivity.idle);
  }

  // --- Name ---

  Future<void> _onMic() async {
    if (_activity == VoiceActivity.listening) {
      unawaited(widget.voice.stopListening());
      return;
    }
    if (_activity == VoiceActivity.speaking) return;
    final epoch = ++_epoch;
    setState(() {
      _activity = VoiceActivity.listening;
      _nameError = null;
    });
    HeardName heard;
    try {
      heard = await widget.voice.listenForName(_spoken);
    } catch (_) {
      heard = const HeardName(HeardKind.nothing);
    }
    if (!mounted || epoch != _epoch) return;
    setState(() => _activity = VoiceActivity.idle);
    switch (heard.kind) {
      case HeardKind.micDenied:
        setState(() {
          _nameError = WelcomeCopy.micDenied.of(_display);
          _typing = true;
        });
      case HeardKind.nothing:
        setState(() => _nameError = WelcomeCopy.notHeard.of(_display));
        unawaited(_say(WelcomeCopy.notHeard.of(_spoken)));
      case HeardKind.text:
        final next = WelcomeMachine.heard(_s, heard.text);
        if (next.stage == WelcomeStage.nameConfirm) {
          _go(next);
        } else {
          setState(() => _nameError = WelcomeCopy.notHeard.of(_display));
        }
    }
  }

  void _submitTyped() {
    final next = WelcomeMachine.typedName(_s, _nameCtrl.text);
    if (identical(next, _s)) {
      setState(() => _nameError = WelcomeCopy.notHeard.of(_display));
      return;
    }
    _go(next);
  }

  void _editHeard() {
    final heard = _s.draft.heardName ?? _s.draft.name;
    _go(WelcomeMachine.back(_s), typing: true, prefill: heard, speak: false);
  }

  void _sayAgain() {
    _go(WelcomeMachine.back(_s), speak: false);
    unawaited(_onMic());
  }

  void _confirmName() {
    if (_s.draft.heardName != null) {
      _go(WelcomeMachine.confirmHeard(_s));
    } else {
      _go(WelcomeMachine.next(_s));
    }
  }

  // --- Other steps ---

  void _pickConversation(AppLanguage lang) {
    _go(WelcomeMachine.update(_s, (d) => d.copyWith(conversation: lang)));
    unawaited(WelcomeStore.applyConversation(lang));
  }

  Future<void> _pickVoice(String voice) async {
    _go(WelcomeMachine.update(_s, (d) => d.copyWith(voice: voice)));
    await WelcomeStore.applyVoice(voice: voice, pace: _s.draft.pace);
    _previewPlayed = true;
    unawaited(_say(WelcomeCopy.voiceSample.of(_spoken)));
  }

  Future<void> _pickPace(SpeechPace pace) async {
    _go(WelcomeMachine.update(_s, (d) => d.copyWith(pace: pace)));
    await WelcomeStore.applyVoice(voice: _s.draft.voice, pace: pace);
    _previewPlayed = true;
    unawaited(_say(WelcomeCopy.speedSample.of(_spoken)));
  }

  Future<void> _onAgeMic() async {
    if (_activity == VoiceActivity.listening) {
      unawaited(widget.voice.stopListening());
      return;
    }
    if (_activity == VoiceActivity.speaking) return;
    final epoch = ++_epoch;
    setState(() {
      _activity = VoiceActivity.listening;
      _ageError = null;
      _ageInvalid = false;
    });
    HeardName heard;
    try {
      heard = await widget.voice.listenForName(_spoken);
    } catch (_) {
      heard = const HeardName(HeardKind.nothing);
    }
    if (!mounted || epoch != _epoch) return;
    setState(() => _activity = VoiceActivity.idle);
    switch (heard.kind) {
      case HeardKind.micDenied:
        setState(() => _ageError = WelcomeCopy.micDeniedAge.of(_display));
      case HeardKind.nothing:
        setState(() => _ageError = WelcomeCopy.ageNotHeard.of(_display));
        unawaited(_say(WelcomeCopy.ageNotHeard.of(_spoken)));
      case HeardKind.text:
        final age = parseSpokenAge(heard.text);
        if (age != null) {
          final text = '$age';
          _ageCtrl.value = TextEditingValue(
            text: text,
            selection: TextSelection.collapsed(offset: text.length),
          );
          final updated = WelcomeMachine.update(_s, (d) => d.copyWith(age: age));
          setState(() {
            _s = updated;
            _ageInvalid = false;
            _ageError = null;
          });
          unawaited(WelcomeStore.saveProgress(updated));
        } else {
          setState(() => _ageError = WelcomeCopy.ageNotHeard.of(_display));
          unawaited(_say(WelcomeCopy.ageNotHeard.of(_spoken)));
        }
    }
  }

  void _submitAge() {
    final text = _ageCtrl.text.trim();
    if (text.isEmpty) {
      _go(WelcomeMachine.next(WelcomeMachine.update(_s, (d) => d.copyWith(clearAge: true))));
      return;
    }
    final age = UserProfileStore.parseAge(text);
    if (age == null) {
      setState(() => _ageInvalid = true);
      return;
    }
    _go(WelcomeMachine.next(WelcomeMachine.update(_s, (d) => d.copyWith(age: age))));
  }

  Future<void> _continue() async {
    switch (_s.stage) {
      case WelcomeStage.name:
        if (_typing) {
          _submitTyped();
          return;
        }
      case WelcomeStage.nameConfirm:
        _confirmName();
        return;
      case WelcomeStage.age:
        _submitAge();
        return;
      case WelcomeStage.speed:
        // Hearing a preview and moving on is the voice check the family's setup list shows.
        if (_previewPlayed) unawaited(_markVoiceHeard());
      case WelcomeStage.summary:
        return _finish();
      default:
        break;
    }
    _go(WelcomeMachine.next(_s));
  }

  Future<void> _markVoiceHeard() async {
    try {
      await (await SharedPreferences.getInstance()).setBool(kVoiceTestDoneKey, true);
    } catch (_) {}
  }

  Future<void> _finish() async {
    if (_finishing) return;
    _interrupt();
    setState(() => _finishing = true);
    await WelcomeStore.commit(_s.draft);
    if (mounted) widget.onFinished();
  }

  // --- Build ---

  @override
  Widget build(BuildContext context) {
    if (_loading) return const SaarthiScaffold(body: SizedBox.shrink());
    final lang = _display;
    final compact = MediaQuery.sizeOf(context).height < 720;
    final still = MediaQuery.maybeDisableAnimationsOf(context) ?? false;
    return PopScope(
      canPop: !_s.canGoBack,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _go(WelcomeMachine.back(_s));
      },
      child: SaarthiScaffold(
        body: SafeArea(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _TopBar(
                lang: lang,
                state: _s,
                onBack: () => _go(WelcomeMachine.back(_s)),
                onSkip: () => _go(WelcomeMachine.skip(_s)),
              ),
              Expanded(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, SaarthiSpace.sm, SaarthiSpace.xl, SaarthiSpace.lg),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Center(child: _bloom(compact)),
                      SizedBox(height: compact ? SaarthiSpace.md : SaarthiSpace.lg),
                      AnimatedSwitcher(
                        duration: still ? Duration.zero : const Duration(milliseconds: 380),
                        switchInCurve: Curves.easeOutCubic,
                        transitionBuilder: (child, a) => FadeTransition(
                          opacity: a,
                          child: SlideTransition(
                            position: Tween(begin: const Offset(0, 0.04), end: Offset.zero).animate(a),
                            child: child,
                          ),
                        ),
                        child: KeyedSubtree(key: ValueKey(_s.stage), child: _stepBody(lang)),
                      ),
                    ],
                  ),
                ),
              ),
              if (_showsContinue)
                Padding(
                  padding: const EdgeInsets.fromLTRB(SaarthiSpace.xl, 0, SaarthiSpace.xl, SaarthiSpace.lg),
                  child: FilledButton(
                    key: const Key('welcome_continue'),
                    onPressed: _finishing ? null : _continue,
                    style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(64), textStyle: kBigButtonText),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Flexible(
                          child: Text(
                            _s.stage == WelcomeStage.summary ? WelcomeCopy.begin.of(lang) : WelcomeCopy.next.of(lang),
                            textAlign: TextAlign.center,
                          ),
                        ),
                        const SizedBox(width: SaarthiSpace.md),
                        const Icon(Icons.arrow_forward_rounded, size: 28),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }

  /// The name screens have their own buttons; every other screen has "Continue".
  bool get _showsContinue => switch (_s.stage) {
        WelcomeStage.name || WelcomeStage.nameConfirm => false,
        _ => true,
      };

  Widget _bloom(bool compact) {
    final mood = switch (_activity) {
      VoiceActivity.speaking => BloomMood.speaking,
      VoiceActivity.listening => BloomMood.listening,
      VoiceActivity.idle => BloomMood.idle,
    };
    final label = switch (_activity) {
      VoiceActivity.speaking => WelcomeCopy.speaking.of(_display),
      VoiceActivity.listening => WelcomeCopy.listening.of(_display),
      VoiceActivity.idle => null,
    };
    // The language screen shows a small, already-formed flower. Saarthi "comes alive" (gathers and
    // forms) when the conversation starts on the name screen.
    if (_s.stage == WelcomeStage.language) {
      return SaarthiBloom(key: const ValueKey('bloom_small'), size: compact ? 84 : 104, assemble: false);
    }
    return Padding(
      // Room for the rings around the flower.
      padding: const EdgeInsets.symmetric(vertical: SaarthiSpace.xl),
      child: SaarthiBloom(
        key: const ValueKey('bloom_alive'),
        size: compact ? 104 : 148,
        mood: mood,
        semanticLabel: label,
      ),
    );
  }

  Widget _stepBody(AppLanguage lang) {
    final d = _s.draft;
    return switch (_s.stage) {
      WelcomeStage.language => LanguageStep(lang: lang, onPick: _pickConversation),
      WelcomeStage.name => NameStep(
          lang: lang,
          listening: _activity == VoiceActivity.listening,
          speaking: _activity == VoiceActivity.speaking,
          typing: _typing,
          error: _nameError,
          controller: _nameCtrl,
          onMic: _onMic,
          onType: () => setState(() {
            _typing = true;
            _nameError = null;
          }),
          onSubmitTyped: _submitTyped,
        ),
      WelcomeStage.nameConfirm => NameConfirmStep(
          lang: lang,
          name: d.heardName ?? d.name,
          onYes: _confirmName,
          onEdit: _editHeard,
          onAgain: _sayAgain,
        ),
      WelcomeStage.age => AgeStep(
          lang: lang,
          controller: _ageCtrl,
          invalid: _ageInvalid,
          onSubmit: _submitAge,
          listening: _activity == VoiceActivity.listening,
          speaking: _activity == VoiceActivity.speaking,
          voiceError: _ageError,
          onMic: _onAgeMic,
        ),
      WelcomeStage.voice => VoiceStep(lang: lang, voice: d.voice, onPick: _pickVoice),
      WelcomeStage.speed => SpeedStep(lang: lang, pace: d.pace, onPick: _pickPace),
      WelcomeStage.uiLanguage => UiLanguageStep(
          lang: lang,
          draft: d,
          onSame: () => _go(WelcomeMachine.update(_s, (x) => x.copyWith(uiSameAsConversation: true))),
          onPick: (l) => _go(WelcomeMachine.update(_s, (x) => x.copyWith(uiLanguage: l, uiSameAsConversation: false))),
        ),
      WelcomeStage.summary => SummaryStep(lang: lang, draft: d, onEdit: (st) => _go(WelcomeMachine.edit(_s, st))),
    };
  }
}

/// Back, the progress bar ("Step 3 of 8") and Skip on optional steps.
class _TopBar extends StatelessWidget {
  const _TopBar({required this.lang, required this.state, required this.onBack, required this.onSkip});

  final AppLanguage lang;
  final WelcomeState state;
  final VoidCallback onBack, onSkip;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final stepText = fill(WelcomeCopy.stepOf.of(lang), {'n': '${state.stepNumber}', 'm': '${WelcomeState.stepCount}'});
    return Padding(
      padding: const EdgeInsets.fromLTRB(SaarthiSpace.sm, SaarthiSpace.sm, SaarthiSpace.sm, 0),
      child: Row(
        children: [
          SizedBox(
            width: 56,
            height: 56,
            child: state.canGoBack
                ? IconButton(
                    key: const Key('welcome_back'),
                    tooltip: WelcomeCopy.back.of(lang),
                    iconSize: 30,
                    onPressed: onBack,
                    icon: const Icon(Icons.arrow_back_rounded),
                  )
                : null,
          ),
          Expanded(
            child: Semantics(
              label: stepText,
              child: ExcludeSemantics(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(SaarthiRadius.chip),
                      child: TweenAnimationBuilder<double>(
                        tween: Tween(end: state.stepNumber / WelcomeState.stepCount),
                        duration: const Duration(milliseconds: 400),
                        builder: (context, v, _) => LinearProgressIndicator(value: v, minHeight: 8, backgroundColor: p.card),
                      ),
                    ),
                    const SizedBox(height: SaarthiSpace.xs),
                    Text(stepText, style: TextStyle(fontSize: 15, color: p.inkMuted)),
                  ],
                ),
              ),
            ),
          ),
          SizedBox(
            width: 96,
            child: state.canSkip
                ? TextButton(
                    key: const Key('welcome_skip'),
                    onPressed: onSkip,
                    style: TextButton.styleFrom(minimumSize: const Size(56, 56), textStyle: const TextStyle(fontSize: 18)),
                    child: Text(WelcomeCopy.skip.of(lang)),
                  )
                : null,
          ),
        ],
      ),
    );
  }
}
