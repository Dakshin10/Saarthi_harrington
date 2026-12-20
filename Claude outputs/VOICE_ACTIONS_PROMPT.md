# Coding prompt — "Do it for me" voice actions

Paste everything below the line into the coding agent.

---

## Goal

Add an **additional, opt-in mode** to Saarthi: the senior says a command ("turn on the torch",
"volume up", "open my medicines", "turn on Wi-Fi", "speak slower") and Saarthi **does it**,
then says what it did. Teaching mode stays the default and is unchanged.

The split is decided by how the senior speaks:

| Utterance | Mode | What happens |
|---|---|---|
| "How do I turn on Wi-Fi?" | Teach (existing) | Normal guide, step cards, senior taps |
| "Turn on Wi-Fi" + **Do it for me ON** | Do (new) | Saarthi turns it on, says "Wi-Fi is on" |
| "Turn on Wi-Fi" + **Do it for me OFF** | Teach (existing) | Normal guide |

Questions always mean teach. Imperatives mean do, only when the setting is ON.

## Rules that do not change

- `SafetyGuard` / `ScamGuard` run first. A safety hit is never executed.
- Never act inside another app's content: no sending messages, no payments, no calls
  (`ACTION_CALL` stays banned; dialer prefill only), nothing in `SafeIntentShortcuts.BLOCKED_PACKAGES`.
  Requests like "send hi to my son on WhatsApp" stay guided through the backend.
- Medicine questions ("did I take my BP tablet?") still go to `MedQuestionRouter`.
- No transcript leaves the phone for this feature. Matching is local.

## Setting

`settings/NativeSettings.kt`: add `KEY_DO_IT_FOR_ME`, `DEFAULT_DO_IT_FOR_ME = false`,
`saveDoItForMe()` / `doItForMe()`, in the same style as `keepListening`.

Flutter `lib/features/preferences/preferences_screen.dart`: one `SwitchListTile`
"Do it for me" with subtitle "When you say 'turn on torch', Saarthi does it. Ask 'how do I…' to learn instead."
in all 6 languages via `pickLang`. Mark non-English strings NEEDS NATIVE REVIEW.
Sync it through the existing `applySettings` bridge path.

Saarthi's own screens (medicines, family, settings) already open by voice through
`voice_screen_router.dart`. That stays ON for everyone. The new setting gates everything else.

## New pure-Kotlin files (`voice/`)

### `VoiceAction.kt`
```kotlin
enum class ActionTarget {
    TORCH, VOLUME, RINGER, WIFI, BLUETOOTH, MOBILE_DATA, AIRPLANE, LOCATION, BRIGHTNESS, ALARM,
    SAARTHI_SPEECH_RATE, SAARTHI_NATURAL_VOICE, SAARTHI_KEEP_LISTENING, SAARTHI_VOICE,
    SAARTHI_SCAM_SHIELD, SAARTHI_MED_REMINDERS,
}
enum class ActionOp { ON, OFF, UP, DOWN, MAX, MUTE, SET, OPEN }
data class VoiceAction(val target: ActionTarget, val op: ActionOp, val value: String? = null)
```

### `VoiceActionMatcher.kt`
`fun match(text: String): VoiceAction?`, pure, no Android imports.
- Return `null` for questions: reuse `TaskSwitchDetector`'s `questionStart` regex and the trailing `?`
  check. Make that regex `internal` instead of copying it.
- Verb lexicon (on / off / up / down / open / set) × target lexicon, in en, ta, hi, kn, te, ml,
  plus romanised Hindi/Tamil ("torch jalao", "torch podu", "wifi on karo", "volume kam karo").
  Mark non-English lexicons NEEDS NATIVE REVIEW.
- "it" / "that" / "adhu" / "use" resolve to the last action's target if it was under 60 s ago
  (keep `lastTarget` + timestamp in a small `ActionMemory` object with an injected clock).
- Alarm: parse "6:30", "six thirty", "6 baje", "kaalai 6 mani" into `value = "06:30"`;
  "evening/shaam/maalai" adds 12 h.

### `VoiceActionPolicy.kt`
`fun decide(action: VoiceAction): Decision` where
`Decision = Instant | Confirm(prompt) | Blocked(reason)`.
- **Instant**: torch on/off, volume up/down/max, Bluetooth on, Wi-Fi on, brightness up/down,
  all Saarthi speech settings, any `OPEN`.
- **Confirm** ("Shall I…? Say yes or no."): anything that turns OFF connectivity
  (Wi-Fi off, data off, airplane ON), ringer mute/silent, alarm set,
  scam shield OFF, medicine reminders OFF.
- **Blocked**: scam shield and medicine reminders OFF when a family member has locked them
  (read from existing `ConsentStore` / family link state if present; else not blocked).

### `UtteranceRouter.kt` change
Add `Route.Action(val action: VoiceAction)` and a third injected check
`matchAction: (String) -> VoiceAction?` (returns null when the setting is OFF).
New order:
1. Safety
2. **Action** (before Medicine, so "turn off medicine reminders" is an action, not a med question)
3. Medicine
4. Guide controls (only while a guide runs)
5. Task switch / ask / new request (unchanged)

Update the class KDoc order list to match.

## Android executor (`voice/VoiceActionExecutor.kt`)

`fun execute(action: VoiceAction): Result` where
`Result = Done(spokenLine) | NeedsPermission(kind) | Fallback(spokenLine)`.
One mechanism per target, in this order of preference:

| Target | Mechanism | Notes |
|---|---|---|
| Torch | `CameraManager.setTorchMode(id, on)` | No permission needed. Track state with `TorchCallback`. |
| Volume | `AudioManager.adjustStreamVolume(STREAM_MUSIC / RING, dir, FLAG_SHOW_UI)` | Show UI so the senior sees it change. |
| Ringer silent/vibrate | `AudioManager.ringerMode` | Silent needs `ACCESS_NOTIFICATION_POLICY` grant → `NeedsPermission`. |
| Brightness | `Settings.System.SCREEN_BRIGHTNESS` | Needs `WRITE_SETTINGS` (`Settings.System.canWrite`) → else `NeedsPermission`. Turn off auto-brightness first. |
| Alarm | `AlarmClock.ACTION_SET_ALARM` with `EXTRA_SKIP_UI = true` | Only after spoken yes. Build this intent here, not in `SafeIntentShortcuts` (that file keeps its skip_ui ban for guides). |
| Wi-Fi, mobile data, Bluetooth, airplane, location, NFC | Android blocks direct toggles (API 29+). Open `Settings.Panel.ACTION_WIFI` / `ACTION_INTERNET_CONNECTIVITY`, or `ACTION_BLUETOOTH_SETTINGS` / `ACTION_LOCATION_SOURCE_SETTINGS`, then **auto-tap** (below). | |
| Saarthi settings | `NativeSettings.save*` + push to Flutter via the existing settings event | Instant. |
| `OPEN` Saarthi screens | Existing `_openLocalScreen` path in `conversation_controller.dart` | Unchanged. |

### Auto-tap (`accessibility/SettingsAutoTapper.kt`)
The only place Saarthi taps for the user. Keep it narrow:
- Runs only when Do it for me is ON **and** the foreground package is in
  `AUTO_TAP_PACKAGES = setOf("com.android.settings", "com.android.systemui")`
  plus OEM settings packages found on test devices (iQOO/vivo: check `com.vivo.settings` etc. on a
  real device and add only what you confirm). Any other package → refuse.
- Finds the target switch by `AccessibilityNodeInfo` with `isCheckable`, matching a localised label
  set for the target (reuse `LabelVariants` / `LabelNormalizer`).
- Reads `isChecked` first. Already in the wanted state → no tap, say "Wi-Fi is already on".
- Taps once with `ACTION_CLICK`. Waits for `SettleDetector`, re-reads `isChecked`.
  Verified → `Done`. Not verified in 3 s, or switch not found → fall back to the **existing
  guide**: highlight the switch with the normal spotlight and say "Tap the blue switch".
- Never taps more than one node per command. Never scrolls into sub-pages.
- Then presses Back once (`performGlobalAction(GLOBAL_ACTION_BACK)`) to close the panel, only if
  the panel was opened by this command. Update `BackNavigation.kt`'s KDoc: guides still never press Back;
  Do-it-for-me may close a panel it opened.

`SaarthiAccessibilityService` owns the tapper. `GuideTalkHost` exposes
`executeVoiceAction(action)` to `GuideVoiceController`.

## Wiring

- **Outside a guide (main screen, Flutter)**: in `conversation_controller.dart`, before
  `matchVoiceScreenTarget` (line ~182), call new bridge method
  `SaarthiBridge.matchVoiceAction(text)` → native runs safety first, then the matcher. If it
  returns an action, run the policy/confirm/execute flow natively and return the spoken result;
  Flutter shows a small result card. If null, continue as today.
  Add `"matchVoiceAction"` and `"executeVoiceAction"` cases to `SaarthiHostApiImpl.kt`.
- **During a guide (floating mic)**: `GuideVoiceController` handles `Route.Action`.
  Torch/volume/Saarthi-setting actions run without stopping the guide, then the current step is
  repeated. Actions that open another screen (Wi-Fi panel etc.) go through the existing
  TaskSwitch confirm ("Stop this guide and turn on Wi-Fi?").
- **Confirm turns**: reuse `ConversationTurnEngine`'s yes/no answer window
  (`keepListening` 5 s, never over media). No answer = no action, say "Okay, I left it".
- **Undo**: "undo" / "go back" / "wapas" / "thirumba" within 15 s reverses the last instant
  action (torch, volume, brightness, Saarthi settings). Connectivity undo opens the same panel again.
- **Feedback**: always speak the result in the app language via `TtsSpeaker` /
  `NeuralVoicePlayer`, and show the overlay result chip "Torch ON · say 'turn off torch'".
- **Permission needed**: say "I need one permission for this, I'll open it" and open
  `ACTION_MANAGE_WRITE_SETTINGS` / `ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS`; next time it works.
- **Log**: add a `TaskOutcomeLog` entry `source = "voice_action"`, target + op only, no transcript.

## Manifest / policy

- No new dangerous permissions. `WRITE_SETTINGS` and `ACCESS_NOTIFICATION_POLICY` are special-access,
  requested on first use only.
- Update the accessibility service description string and the Play accessibility disclosure:
  "When you turn on Do it for me, Saarthi can tap the switch in Settings that you asked for."

## Tests (write first, JVM, no Android)

- `VoiceActionMatcherTest`
  - Imperatives in all 6 languages + romanised → correct `VoiceAction`.
  - Questions → `null`: "how do I turn on wifi", "wifi kaise on kare?", "torch eppadi podradhu".
  - "turn it off" after "torch on" 30 s ago → TORCH OFF; after 90 s → `null`.
  - Alarm parsing: "6:30", "six thirty in the evening" → `18:30`, "kaalai 6 mani" → `06:00`.
  - Payment / message lookalikes ("turn on UPI", "send money") → `null`.
- `VoiceActionPolicyTest`: each target/op lands in the right Instant / Confirm / Blocked bucket.
- `UtteranceRouterTest`: new order (safety beats action; action beats medicine;
  setting OFF → old behaviour unchanged, all existing cases still pass).
- `SettingsAutoTapperTest` with a fake node tree: wrong package → refuse; already checked → no tap;
  two matching switches → tap none and fall back; verify failure → fallback.
- Flutter: `conversation_controller_test.dart` — action path runs before screen targets; setting OFF skips it.

Target: 80%+ coverage on the new pure-Kotlin files.

## Done when

- With the setting ON, on a real iQOO phone: "turn on torch", "volume up", "speak slower",
  "turn on Wi-Fi", "set alarm for 6 30" all work by voice in English and Hindi, each with a spoken result.
- "How do I turn on Wi-Fi?" still starts the normal guide.
- With the setting OFF, behaviour is identical to today (all existing tests green).
- Nothing auto-taps outside the allow-listed Settings packages.
