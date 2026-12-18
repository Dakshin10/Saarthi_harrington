# Action Mode: progress log

Plan: `docs/ACTION_MODE_PLAN.md`. Branch: `feat/action-mode`, cut from `feat/speech-conversation` at `fb05d32` (6 commits ahead of `main`).

## Step 0: findings (2026-12-18)

### Environment

- No Android device attached (`adb devices` lists none). Phase 5 cannot run in this session.
- Global Python lacked backend deps. A local `backend/.venv` (gitignored) holds CI's fallback install list, plus `tzdata`, `greenlet`, `aiosqlite` and `opentelemetry-sdk`. Poetry pins (`httpx ^0.27`, `websockets ^12`) conflict with `google-genai >= 2.34`, so `poetry install` cannot resolve. CI has the same fallback.
- `mobile/pubspec.lock` was written by a newer Flutter than the local 3.38.3. `flutter pub get` rewrites 7 entries. That lock drift is never committed.
- `scripts/gen_models.py` is stale: its template is 42 lines behind the committed `schemas.py` and `Models.kt`. Running it deletes fields. The generated files are hand-maintained in practice, so action schemas go into a new hand-written module and the generator is not run.

### What the code says (where it differs from the plan)

| Plan assumption | Code reality | Consequence |
|---|---|---|
| Add flavors to a flavorless build | Build types `debug`, `release`, `demo`, `maga` exist. `maga` ("acting for her", Tier C) was made a build type on purpose so Flutter's flavorless commands keep working. `src/maga` is a stub. | Use a product flavor `mode` (`guide` default, `action`) plus `flutter: default-flavor: guide`, so flavorless `flutter run` still builds guide. Main code reaches action code only through one neutral hook interface with a no-op in `src/guide`. If default-flavor fails, fall back to an `action` build type. |
| Add `ACT_STEP` / `CONFIRM_ACTION` to the Directive union | Unknown directive types throw in `DirectiveDto.fromJson`. Unknown stream message types become `Error` and are ignored. | Action traffic uses new stream messages (`action_step`, `confirm_action`, `action_done`). It does not change the generated Directive union, so a guide phone can never act on them. |
| `ACTION_RESULT` as an `Event` type | `Event.type` is a closed Literal in generated code. | New client stream messages `action_start` / `action_result` / `action_control`, handled by a separate `_run_action_agent`. The guide `_run_agent` is unchanged. |
| Model names element ids; phone maps ids to bounds | Already true: `eN` is index N into `latestPxBoundsBySnapshot[snapshotId]`. | `ActionCommandMapper` reuses this contract. |
| Gemini tiers | `GeminiLLMClient` uses one `GEMINI_MODEL` for every tier. | Action calls build a client with `ACTION_*_MODEL` overrides (default `GEMINI_MODEL`). |
| Shizuku executor port | Freefall's control layer depends on `kotlinx.serialization`, its Skydive `ScreenFrame`, Compose activities and virtual displays. | Port a trimmed version: AIDL with `command` + `destroy` only, `UiAutomation` primitives, a small binder host. No video frames or virtual display in Phase 2. |
| Portal hands | AGPL-3.0. | Re-implemented from the patterns, not copied: turn counter, `canControl`, edge-safe swipe, typing with the password refusal. No Portal file is copied. |

### Port / adapt / skip

- **Port (freefall, MIT, with header):** `IDeviceControl.aidl` (trimmed), `ShizukuControlUserService` (trimmed), `ShizukuPrimitives` (gesture/key/text/global), tests for primitives and host.
- **Adapt:** `SkydiveCommands` validation ideas become `ActionCommandMapper` (reject, do not crash). From freefall's command loop: command ids, run-once, an `UNKNOWN` outcome, confirm that fails closed. Portal `Pictures` freshness becomes `SnapshotFreshness`. Portal `SkydiveSession`'s pure `Device` interface becomes `ActionExecutor` plus an Android-free `ActionRunStateMachine`.
- **Skip:** Skydive WebRTC/signaling/auth, `FreefallNotificationListener` (breaks the no-NotificationListener rule), virtual display (Phase 6 stretch), Portal SMS/APK/files/triggers/cloud.

### Surprises

1. The existing `maga` build type is the team's precedent against product flavors.
2. The generated-schema pipeline is stale (above).
3. Freefall's minSdk is 24, Portal's is 26, Saarthi's is 26. `dispatchGesture` continuation strokes need API 26, which is fine. The IME `commitText` path needs API 33 and falls back to `ACTION_SET_TEXT`.
