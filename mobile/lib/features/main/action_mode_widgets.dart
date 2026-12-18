import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/action_mode.dart';
import '../../core/app_language.dart';
import '../../core/design_tokens.dart';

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
          builder: (context, mode, _) => Padding(
            padding: const EdgeInsets.only(top: SaarthiSpace.md),
            child: SegmentedButton<AssistMode>(
              key: const Key('action_mode_toggle'),
              showSelectedIcon: false,
              style: SegmentedButton.styleFrom(minimumSize: const Size(0, SaarthiSize.minTarget)),
              segments: [
                ButtonSegment(
                  value: AssistMode.guide,
                  icon: const Icon(Icons.touch_app_outlined),
                  label: Text(ActionModeDisclosure.guideLabel(lang)),
                ),
                ButtonSegment(
                  value: AssistMode.action,
                  icon: const Icon(Icons.smart_toy_outlined),
                  label: Text(ActionModeDisclosure.actionLabel(lang)),
                ),
              ],
              selected: {mode},
              onSelectionChanged: (s) => unawaited(_choose(context, s.first)),
            ),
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
