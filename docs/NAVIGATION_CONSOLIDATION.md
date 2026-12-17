# Navigation Consolidation: 11 Screens to 5

Saarthi's Flutter UI (`mobile/lib/`) has been consolidated from 11 screens to 5 user-facing screens so an elder only ever sees one primary screen, with every destination reachable in one tap or by voice.

## Before (11 screens)

- `AppShell` (bottom `NavigationBar`: Home / History / Settings)
- `HomeScreen` (Ask Saarthi, Connect family, Medicine reminders, Message Chat, Learn something, Continue)
- `ChatScreen` (separate message & plan screen)
- `ConfirmScreen` (full-screen route for "I understood this" yes/no)
- `HistoryScreen` (tab / route showing past task outcomes)
- `StarterCurriculumScreen` (separate "First 15 Phone Skills" screen)
- `PreferencesScreen` (mixed Simple + Advanced + duplicate Connect family + duplicate Medicine reminders)
- `OnboardingScreen` + separate `ConsentScreen` route
- `MedicinesScreen` (reached from Home and duplicated in Settings)
- `FamilyPairScreen` (reached from Home and duplicated in Settings)

## After (5 screens)

| # | Screen | File | Entry points |
|---|---|---|---|
| 1 | **Main (Talk) screen** | `mobile/lib/features/main/main_screen.dart` | `/` (via `FirstRunGate`), `/home`, `/chat` (alias). Combines Talk button + `ListeningView` overlay, "Or type here" field, persistent `ConversationView` (`ConversationController.shared`), inline `ConfirmCard`, horizontal suggestion chips (`Continue` → recent task titles from `TaskHistoryStore` → `StarterCurriculum` lessons), and `Medicines` + `Family` cards. |
| 2 | **Medicines** | `mobile/lib/companion/med/medicines_screen.dart` | Single UI entry point (`Medicines` card on Main) + local voice routing. |
| 3 | **Connect family** | `mobile/lib/companion/family/family_pair_screen.dart` | Single UI entry point (`Family` card on Main) + local voice routing. |
| 4 | **Settings** | `mobile/lib/features/preferences/preferences_screen.dart` | Single UI entry point (AppBar gear icon on Main) + local voice routing. Top "Simple" section (App language, Speaking language, speech rate, Natural voice, voice persona) + expandable "More settings (for family)" (`preferences_more_section.dart`). |
| 5 | **Onboarding** | `mobile/lib/features/onboarding/onboarding_screen.dart` | Initial first-run / missing-permission flow (`FirstRunGate`), with privacy consent (`onboarding_consent_step.dart`) folded in as the final step. |

## Local Voice Routing (`voice_screen_router.dart`)

Before calling the backend (and after `MedIntercept`, active guide commands, `SharingControl`, and `MemoryIntercept`), `ConversationController` matches local intents in all 6 languages (`en`, `ta`, `hi`, `kn`, `te`, `ml`):
- Add / show medicines → opens **Medicines**
- Connect family / son / daughter → opens **Connect family**
- Settings / change language / speak slower → opens **Settings**
