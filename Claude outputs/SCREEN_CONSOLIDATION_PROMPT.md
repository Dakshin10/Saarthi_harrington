# Coding prompt: reduce Saarthi's Flutter app from 11 screens to 5

Copy everything below the line into a coding agent session opened at the repo root.

---

## Goal

Saarthi is a voice-first Android helper for elderly and first-time smartphone users (Flutter app in `mobile/`, native Kotlin overlay in `mobile/android/`). The Flutter app has too many screens and duplicate entry points. Reduce it to five screens so an elder only ever sees **one main screen**, with everything else reachable by one tap or by voice.

Target structure:

| # | Screen | Built from |
|---|---|---|
| 1 | **Main (Talk) screen** | `home_screen.dart` + `chat_screen.dart` + `confirm_screen.dart` + `starter_curriculum_screen.dart` + the History tab |
| 2 | Medicines | `companion/med/medicines_screen.dart` (unchanged screen, single entry point) |
| 3 | Connect family | `companion/family/family_pair_screen.dart` (unchanged screen, single entry point) |
| 4 | Settings | `preferences_screen.dart`, split into Simple + "More" |
| 5 | Onboarding | `onboarding_screen.dart` with `consent_screen.dart` folded in |

`features/listening/listening_view.dart` stays as an overlay/widget inside the main screen, not a route.

## Current state (verified)

- Routes in `mobile/lib/main.dart:80-84`: `/` → `FirstRunGate`, `/home` → `AppShell`, `/chat` → `ChatScreen`.
- `features/shell/app_shell.dart` has a bottom `NavigationBar` with Home / History / Settings (lines ~264-279) and pushes `ChatScreen` (line ~239), `HistoryScreen` (line ~256).
- `features/home/home_screen.dart`: Talk button, tiles "Connect family", "Medicine reminders", "Message Chat", "Learn something", and a "Continue: <last task>" card. Pushes `ChatScreen` (108), `FamilyPairScreen` (126), `StarterCurriculumScreen` (138), `MedicinesScreen` (290), `HistoryScreen` (188).
- `chat_screen.dart:376` pushes `ConfirmScreen` as a full route for the "Shall I guide you?" yes/no.
- `preferences_screen.dart` (955 lines) duplicates Connect family (~642-660) and a Medicine reminders list with Add/Remove (~671-710).
- `onboarding_screen.dart:386` pushes `ConsentScreen` as a separate route.
- Strings use `pickLang(lang, en:, ta:, hi:, kn:, te:, ml:)` for 6 languages.

## Required changes

### 1. Main (Talk) screen: new `features/main/main_screen.dart`
- Top: one large "Talk to Saarthi" mic button (reuse the existing Talk button + `ListeningView`). Below it, a small text field "Or type here".
- Middle: the conversation list. Move the message list, send, and guidance-start logic out of `chat_screen.dart` into a reusable controller and view (e.g. `features/conversation/conversation_controller.dart` + `conversation_view.dart`). Extract, do not duplicate.
- Confirmation: replace the `ConfirmScreen` route with an inline card in the conversation ("Shall I guide you? [Yes] [No]"), keeping the exact confirm policy and the voice answer behaviour (`listenForAnswer`). Reuse `ConfirmScreen`'s widget body for the card if useful, but it must not be a route.
- Suggestion chips row (horizontal, large, ≥48 dp): "Continue: <last task>" first if present, then recent tasks (from History data, titled by the **task**, not the first step), then starter curriculum lessons (from the `starter_curriculum_screen.dart` data). Tapping a chip sends it as the user's request.
- Two cards under the chips: "Medicines" and "Family" (open screens 2 and 3).
- Settings: a gear icon in the app bar (opens screen 4).
- Remove the bottom `NavigationBar` from `AppShell` (or replace `AppShell` with `MainScreen`). Remove the "Message Chat" and "Learn something" tiles. Drop `HistoryScreen` as a tab; keep the history store/loader because chips use it.
- The conversation must persist when leaving and returning (today it is wiped). Keep it in the controller/store, not widget state.

### 2. Medicines and 3. Connect family
- Keep the screens as they are. Each must have exactly **one** UI entry point (its card on the main screen), plus voice.
- Remove the duplicate sections from `preferences_screen.dart`.

### 4. Settings
- Top "Simple" section only: App language, Speaking language, How fast Saarthi speaks, Natural voice, Voice persona.
- A "More settings (for family)" expandable section or sub-page with everything else: Caption script, Always check before guiding, Stop when I speak, Saarthi bubble, Smart sight, Cloud Vision, Share contact names, Share status with family, Simple Home Screen, OCR models, Scam Shield settings, server diagnostics.
- Do not change any default value or consent semantics. All privacy toggles stay OFF by default.

### 5. Onboarding
- Render the consent content as a step inside `onboarding_screen.dart` instead of pushing `ConsentScreen`. Keep identical consent text, defaults and stored keys.

### 6. Voice routing to screens
- In the conversation controller, before sending to the backend, match simple local intents in all 6 languages and open the screen directly: "add/show medicine(s)" → Medicines; "connect family / son / daughter" → Family; "settings / change language / speak slower" → Settings. Keep it a small keyword table; everything else goes to the backend as today. Medicine phrases already handled by the existing med intercept (`med_intercept`) must keep working.

### 7. Family lesson invites and deep links
- Anything that opened `StarterCurriculumScreen` or `/chat` (family lesson invites, task banner, lesson again, Continue) must now open the main screen with the request pre-filled or auto-sent. Keep `/chat` as an alias route to the main screen so existing intents don't break.

## Constraints

- Guide-only rule: never add code that performs taps or gestures for the user. `scripts/check_guide_only.sh` must stay green.
- Do not touch the Kotlin overlay, backend, or `family-web` in this change.
- Every new or moved string must have all 6 languages. No English-only strings.
- Elder accessibility: tap targets ≥48 dp, text scale respected, every control has a TalkBack label (see `test/elder_accessibility_test.dart`, `test/talkback_test.dart`).
- Immutable state objects; files under ~800 lines; functions under ~50 lines. Split `chat_screen.dart` logic instead of creating a new god-file.
- No behaviour change to safety flows (scam warnings, medicine red-flag card, financial screen policy).

## Tests

Update or replace the tests that reference removed routes or tabs: `app_shell_test.dart`, `app_flow_test.dart`, `home_screen_test.dart`, `chat_screen_test.dart`, `confirm_test.dart`, `history_screen_test.dart`, `learn_screen_test.dart`, `starter_curriculum_test.dart`, `settings_screen_test.dart`, `preferences_history_test.dart`, `consent_screen_test.dart`, `onboarding_test.dart`, `welcome_flow_test.dart`, `companion/family_task_flow_test.dart`, `companion/lesson_again_test.dart`, `companion/task_banner_test.dart`, and goldens in `test/golden/`.

Add tests:
- Main screen shows the mic, type box, chips, and Medicines and Family cards; no bottom nav.
- The confirm card appears inline; Yes starts guidance, No dismisses; the voice answer works.
- The conversation survives going to Settings and back.
- Chips: recent tasks show task titles; tapping a chip sends the request.
- Medicines and Family each have exactly one UI entry; Settings has no Medicines or Family section.
- Local voice intents open the right screen in en, ta and hi.
- A family lesson invite opens the main screen with the lesson request.

Run from `mobile/`:

```
flutter analyze
flutter test
```

Both must pass. Report the final screen list, files added and removed, and any test deleted with the reason.

## Done when

- The app has exactly the 5 user-facing screens listed above.
- No feature has two UI entry points.
- `flutter analyze` and `flutter test` are green; the guide-only check is green.
- A short before/after note describing the new navigation map is added to `docs/`.
