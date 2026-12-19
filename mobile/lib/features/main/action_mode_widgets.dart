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

  Future<void> _choose(BuildContext context, AssistMode m) async {
    if (ActionMode.select(m)) return;
    // Action without consent: ask first; "Not now" keeps guide mode.
    await askActionModeConsent(context, lang);
  }
}

/// Two halves in one pill; the filled half slides to the chosen mode.
class _ModeSwitch extends StatelessWidget {
  const _ModeSwitch({super.key, required this.lang, required this.mode, required this.onChoose});

  final AppLanguage lang;
  final AssistMode mode;
  final ValueChanged<AssistMode> onChoose;

  static const double _radius = 28;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    final action = mode == AssistMode.action;
    final slide = SaarthiMotion.reduced(context) ? Duration.zero : SaarthiMotion.base;
    return Container(
      padding: const EdgeInsets.all(SaarthiSpace.sm),
      decoration: glass.paneBox(radius: _radius + SaarthiSpace.sm, colors: [p.card, p.card]),
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: p.surface,
          borderRadius: BorderRadius.circular(_radius),
          border: Border.all(color: p.divider),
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
                      color: p.primary,
                      borderRadius: BorderRadius.circular(_radius),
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
              constraints: const BoxConstraints(minHeight: 52),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaarthiSpace.md),
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(icon, color: fg, size: 26),
                      const SizedBox(width: SaarthiSpace.sm),
                      Text(
                        label,
                        style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: fg),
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
