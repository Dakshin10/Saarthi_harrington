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

/// Action Mode switch on the main screen. Shown only in a build that has action mode. Off, it offers
/// "Do it for me"; on, it is the green "Action Mode" pill, and a tap goes back to guiding.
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
          builder: (context, mode, _) {
            final on = mode == AssistMode.action;
            return _ActionModePill(
              key: const Key('action_mode_toggle'),
              label: on ? ActionModeDisclosure.modeName(lang) : ActionModeDisclosure.actionLabel(lang),
              on: on,
              onTap: () => unawaited(_choose(context, on ? AssistMode.guide : AssistMode.action)),
            );
          },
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

/// The green "Action Mode" pill as a plain sign, for the voice screen.
class ActionModeBadge extends StatelessWidget {
  const ActionModeBadge({super.key, required this.lang});

  final AppLanguage lang;

  @override
  Widget build(BuildContext context) => _ActionModePill(label: ActionModeDisclosure.modeName(lang), on: true);
}

class _ActionModePill extends StatelessWidget {
  const _ActionModePill({super.key, required this.label, required this.on, this.onTap});

  final String label;
  final bool on;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    final glass = SaarthiGlass.of(context);
    final fg = on ? p.success : p.ink;
    final pill = DecoratedBox(
      decoration: glass.paneBox(radius: 28, colors: on ? [p.successBg, p.successBg] : null),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          customBorder: const StadiumBorder(),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: SaarthiSpace.md),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(on ? Icons.bolt_rounded : Icons.bolt_outlined, color: fg, size: 26),
                const SizedBox(width: SaarthiSpace.sm),
                Flexible(
                  child: Text(
                    label,
                    style: TextStyle(fontSize: SaarthiType.label, fontWeight: SaarthiType.bold, color: fg),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
    if (onTap == null) return pill;
    return Semantics(button: true, toggled: on, child: pill);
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
