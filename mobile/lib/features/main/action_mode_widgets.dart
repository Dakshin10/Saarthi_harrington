import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/design_tokens.dart';
import '../../core/saarthi_glass.dart';

/// Asks once for "Do it for me" consent. Returns true only on an explicit "I agree".
Future<bool> askActionModeConsent(BuildContext context, AppLanguage lang) async {
  final agreed = await showDialog<bool>(
    context: context,
    builder: (_) => ActionModeConsentDialog(lang: lang),
  );
  if (agreed != true) return false;
  return ActionMode.setConsent(true);
}

class ActionModeConsentDialog extends StatelessWidget {
  const ActionModeConsentDialog({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      key: const Key('action_consent_dialog'),
      title: Text(ActionModeDisclosure.title(lang)),
      content: SingleChildScrollView(child: Text(ActionModeDisclosure.body(lang))),
      actions: [
        TextButton(
          key: const Key('action_consent_not_now'),
          onPressed: () => Navigator.of(context).pop(false),
          child: Text(ActionModeDisclosure.notNow(lang)),
        ),
        FilledButton(
          key: const Key('action_consent_agree'),
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(ActionModeDisclosure.agree(lang)),
        ),
      ],
    );
  }
}

/// Guide | Action switch on the main screen. Shown only in a build that has action mode.
class ActionModeToggle extends StatelessWidget {
  const ActionModeToggle({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<bool>(
      valueListenable: ActionMode.available,
      builder: (context, available, _) {
        if (!available) return const SizedBox.shrink();
        return ValueListenableBuilder<AssistMode>(
          valueListenable: ActionMode.mode,
          builder: (context, mode, _) => _ModeSwitch(
            key: const Key('action_mode_toggle'),
            lang: lang,
            mode: mode,
            onChoose: (m) => unawaited(_choose(context, m)),
          ),
        );
      },
    );
  }

  Future<void> _choose(BuildContext context, AssistMode m) => chooseAssistMode(context, lang, m);
}

/// Picks a mode. Action without consent asks first; "Not now" keeps guide mode.
Future<void> chooseAssistMode(BuildContext context, AppLanguage lang, AssistMode m) async {
  if (ActionMode.select(m)) return;
  await askActionModeConsent(context, lang);
}

/// Two halves in one frosted pill; the terracotta half slides to the chosen mode.
class _ModeSwitch extends StatelessWidget {
  const _ModeSwitch({super.key, required this.lang, required this.mode, required this.onChoose});

  final AppLanguage lang;
  final AssistMode mode;
  final ValueChanged<AssistMode> onChoose;

  static const double _radius = 30;
  static const double _inset = 6;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    final action = mode == AssistMode.action;
    final slide = SaarthiMotion.reduced(context) ? Duration.zero : SaarthiMotion.base;
    return Container(
      padding: const EdgeInsets.all(_inset),
      decoration: glass.frostBox(radius: _radius + _inset),
      child: DecoratedBox(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [glass.frost.first, glass.frost.last],
          ),
          borderRadius: BorderRadius.circular(_radius),
          border: Border.all(color: glass.rim),
        ),
        child: Stack(
          children: [
            Positioned.fill(
              child: AnimatedAlign(
                duration: slide,
                curve: Curves.easeOutCubic,
                alignment: action ? Alignment.centerRight : Alignment.centerLeft,
                child: FractionallySizedBox(
                  widthFactor: 0.5,
                  heightFactor: 1,
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: glass.buttonGradient,
                      borderRadius: BorderRadius.circular(_radius),
                      boxShadow: [
                        BoxShadow(color: glass.glow.withValues(alpha: 0.45), blurRadius: 16, offset: const Offset(0, 4)),
                      ],
                    ),
                  ),
                ),
              ),
            ),
            Row(
              children: [
                _half(p, AssistMode.guide, Icons.near_me_rounded, ActionModeDisclosure.guideLabel(lang)),
                _half(p, AssistMode.action, Icons.bolt_rounded, ActionModeDisclosure.actionLabel(lang)),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _half(SaarthiPalette p, AssistMode half, IconData icon, String label) {
    final selected = half == mode;
    final fg = selected ? p.onPrimary : p.ink;
    return Expanded(
      child: Semantics(
        button: true,
        selected: selected,
        inMutuallyExclusiveGroup: true,
        child: Material(
          color: Colors.transparent,
          child: InkWell(
            key: Key('mode_${half.name}'),
            customBorder: const StadiumBorder(),
            onTap: () => onChoose(half),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 56),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md),
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(icon, color: fg, size: 26),
                      const SizedBox(width: SaarthiSpace.md),
                      Text(
                        label,
                        style: TextStyle(fontSize: 20, fontWeight: SaarthiType.bold, color: fg),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Name of a mode as a title: "Guide Mode" or "Action Mode".
String assistModeTitle(AssistMode mode, AppLanguage lang) => mode == AssistMode.action
    ? ActionModeDisclosure.modeName(lang)
    : pickLang(
        lang,
        en: 'Guide Mode',
        ta: 'வழிகாட்டி முறை', // NEEDS NATIVE REVIEW
        hi: 'गाइड मोड', // NEEDS NATIVE REVIEW
        kn: 'ಮಾರ್ಗದರ್ಶಿ ಮೋಡ್', // NEEDS NATIVE REVIEW
        te: 'గైడ్ మోడ్', // NEEDS NATIVE REVIEW
        ml: 'ഗൈഡ് മോഡ്', // NEEDS NATIVE REVIEW
      );

IconData assistModeIcon(AssistMode mode) => mode == AssistMode.action ? Icons.bolt_rounded : Icons.near_me_rounded;

/// The current mode in the conversation header, with a small menu to change it. Shown only in a
/// build that has action mode; a change applies to the next request.
class AssistModePill extends StatelessWidget {
  const AssistModePill({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<bool>(
      valueListenable: ActionMode.available,
      builder: (context, available, _) {
        if (!available) return const SizedBox.shrink();
        return ValueListenableBuilder<AssistMode>(
          valueListenable: ActionMode.mode,
          builder: (context, mode, _) => _pill(context, mode),
        );
      },
    );
  }

  Widget _pill(BuildContext context, AssistMode mode) {
    final p = SaarthiPalette.of(context);
    return DecoratedBox(
      decoration: SaarthiGlass.of(context).frostBox(radius: 26),
      child: PopupMenuButton<AssistMode>(
        key: const Key('voice_mode_pill'),
        tooltip: assistModeTitle(mode, lang),
        initialValue: mode,
        position: PopupMenuPosition.under,
        color: SaarthiGlass.of(context).pane.first,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(SaarthiRadius.control)),
        onSelected: (m) => unawaited(chooseAssistMode(context, lang, m)),
        itemBuilder: (_) => [
          for (final m in AssistMode.values)
            PopupMenuItem<AssistMode>(
              key: Key('voice_mode_${m.name}'),
              value: m,
              height: SaarthiSize.minTarget,
              child: Row(
                children: [
                  Icon(assistModeIcon(m), color: p.primary),
                  const SizedBox(width: SaarthiSpace.md),
                  Text(assistModeTitle(m, lang),
                      style: TextStyle(fontSize: SaarthiType.body, fontWeight: SaarthiType.bold, color: p.ink)),
                ],
              ),
            ),
        ],
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 52),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(SaarthiSpace.md, 0, SaarthiSpace.sm, 0),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(assistModeIcon(mode), color: p.primary, size: 24),
                const SizedBox(width: SaarthiSpace.xs),
                Flexible(
                  child: Text(
                    assistModeTitle(mode, lang),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontSize: 17, fontWeight: SaarthiType.bold, color: p.ink),
                  ),
                ),
                Icon(Icons.keyboard_arrow_down_rounded, color: p.ink, size: 22),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The green "Action Mode" pill: a plain sign on the voice screen.
class ActionModeBadge extends StatelessWidget {
  const ActionModeBadge({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    return DecoratedBox(
      decoration: SaarthiGlass.of(context).paneBox(radius: 28, colors: [p.successBg, p.successBg]),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: SaarthiSpace.md),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.bolt_rounded, color: p.success, size: 26),
            const SizedBox(width: SaarthiSpace.sm),
            Flexible(
              child: Text(
                ActionModeDisclosure.modeName(lang),
                style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: p.success),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Settings switch: turning it off withdraws consent, stops any run and clears action state.
class ActionModeSettingsTile extends StatelessWidget {
  const ActionModeSettingsTile({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<bool>(
      valueListenable: ActionMode.available,
      builder: (context, available, _) {
        if (!available) return const SizedBox.shrink();
        return ValueListenableBuilder<bool>(
          valueListenable: ActionMode.consent,
          builder: (context, granted, _) => SwitchListTile(
            key: const Key('settings_action_mode'),
            secondary: const Icon(Icons.smart_toy_outlined),
            title: Text(ActionModeDisclosure.settingsTitle(lang)),
            subtitle: Text(ActionModeDisclosure.settingsSubtitle(lang)),
            value: granted,
            onChanged: (on) => unawaited(on ? askActionModeConsent(context, lang) : ActionMode.setConsent(false)),
          ),
        );
      },
    );
  }
}
