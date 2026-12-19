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

## Phase 1: flavor split (done)

**What changed**

- `build.gradle.kts`:
  - Flavor dimension `mode`: `guide` (default, `ai.saarthi`) and `action` (`ai.saarthi.action`, version suffix `-action`).
  - `BuildConfig.ACTION_MODE`.
  - Shizuku only as `actionImplementation`.
  - `aidl = true`.
  - The release/demo verify hooks now match the flavored `pre<Flavor>ReleaseBuild` / `pre<Flavor>DemoBuild` tasks.
- `pubspec.yaml`: `flutter: default-flavor: guide`. Flavorless `flutter build apk --debug` builds `app-guide-debug.apk` (seen).
- `src/main/.../mode/ModeHooks.kt`: the only seam from main to action code. It is a neutral interface (`onServiceConnected`, `onServiceDestroyed`, `createInputMethod`, `handleBridgeCall`). `src/guide` binds `NoModeHooks`; `src/action` binds `ActionModeHooks`. The accessibility service and the `ai.saarthi/host` MethodChannel call the hook and nothing else. The bridge is a MethodChannel, not pigeon as the plan said.
- `OwnPackage.isOwn()` replaces 10 hard-coded `"ai.saarthi"` checks. Without it, the action build (`ai.saarthi.action`) would read its own overlay as the user's screen.
- The service keeps `flagInputMethodEditor` from the XML when it rewrites `serviceInfo.flags` (API 33). This is a no-op for guide, whose XML has no such flag.
- Action-only accessibility config `src/action/res/xml/saarthi_accessibility.xml` adds `canPerformGestures` and `flagInputMethodEditor`. The service label and description are overridden in 6 languages with an action disclosure.
- `scripts/check_action_isolation.sh` fails on any of:
  - Shizuku, UiAutomation, injectInputEvent, GestureDescription or dispatchGesture in any source set except `action`, `testAction` and test sets;
  - a non-`actionImplementation` Shizuku dependency;
  - gesture or IME flags in the guide a11y XML;
  - action components in a guide merged manifest (with `--require-merged`).
- CI: the Gradle tasks become `testGuideDebugUnitTest testActionDebugUnitTest` and `lintGuideDebug lintActionDebug`, and the isolation script runs next to `check_guide_only.sh`.

**Gate evidence (all run and seen)**

- `compileGuideDebugKotlin` and `compileActionDebugKotlin`: BUILD SUCCESSFUL.
- The guide APK is `ai.saarthi` 1.0 with the same permission list as before. The action APK is `ai.saarthi.action` `1.0-action`.
- `testGuideDebugUnitTest`: 974 tests, 0 failures, 1 skipped. Same as the flavorless baseline.
- `check_guide_only.sh`: OK. `check_action_isolation.sh --require-merged`: OK (4 guide merged manifests scanned).
- Negative check: a `dispatchGesture` planted in `src/main` made both scripts exit 1. Removing it made them exit 0.

**Notes**

- The guide APK did not change identity, so existing installs upgrade in place.
- Disk: an action debug APK is about 180 MB (Flutter debug). The build ran out of disk once. Session-created `mobile/build` was deleted to recover.

## Phase 3 + 3b (backend): agent loop, veto, ladder, bakeoff (done)

**What changed**

- `app/agent/action_schemas.py` (hand-written; `gen_models.py` is stale and not run):
  - `ActionDecision` (element ids only, up to 2 follow-on steps in `then`).
  - Wire messages:
    - server to phone: `action_step`, `confirm_action`, `action_done`, `action_teach_back`;
    - phone to server: `action_start`, `action_result`, `action_control`.
  - `ActionRun` state.
- `SessionState`: `mode` (`guide` default), `action_run`, `action_event`. The graph routes to `action_agent` only when `mode == "action"` and the event is an `ACTION_*` event. Every guide route is unchanged (tested).
- `nodes/action_agent.py`, cheapest rung first:
  1. **Intent** (`action_intents.py`, zero LLM):
     - Calendar entry: date and time parsed in EN/TA/HI, script and romanized, with relative dates against the phone's `local_date`.
     - Timer.
     - Hindi "kal"/"parson" and a bare "9 baje" ask a localized question instead of guessing. The chip answers re-parse unambiguously.
     - After the calendar editor opens, Save is a `CONFIRM_ACTION`.
  2. **Recipe** (zero LLM): an existing local Settings recipe is matched on the live screen, furthest step first. Toggles pair the switch on the label's row and stop as "already done" when the switch already holds.
  3. **Tree**: one structured call names element ids. Coordinates (also inside `then`) are rejected with the live agent's key list, followed by one retry, then fail closed. Unknown ids, non-fields for typing and non-clickable targets without a clickable ancestor are rejected. A chunk keeps its valid prefix (max 3 steps).
  4. **Vision**: `vision_tap` with a target description, only when the tree is sparse and vision consent is on (event flag plus the stored preference).
- Loop discipline:
  - one pending `command_id`; results for any other id are ignored;
  - `UNKNOWN` fails the run;
  - phone veto → `refused`; user "no" or timeout → `stopped`;
  - 3 `INVALID` results in a row fail the run;
  - 12-step budget, a 240 s wall clock, and loop detection on 3 identical screen signatures;
  - Stop, steering (last 3, sanitized into the prompt) and teach-back.
- Safety (`safety_node` for `ACT_STEP`, plus `policy.action_step_verdict`):
  - Refuse: deny-list apps, banned/high-risk labels, secret fields (password, PIN, OTP, UPI, Aadhaar), any call button, sensitive screens, emergencies (localized 112 line).
  - Confirm: send, delete, install/uninstall, save, security settings, risk medium/high.
  - The chunk is cut before the first step that needs a "yes".
- API:
  - the stream accepts `action_*` messages before guide validation;
  - `POST /v1/sessions/{id}/action` is the same handler over HTTP (auth, own session, `seq` replay → 409, schema rejects stray `x`/`y`);
  - `ACTION_MODE_ENABLED` is the kill switch.
- Config: `ACTION_MODE_ENABLED`, `ACTION_PLANNER_MODEL`, `ACTION_STEP_MODEL`, `ACTION_VISION_MODEL`, `ACTION_STEP_BUDGET` (names only in `.env.example`).
- Logs: reason codes, counts and timings. A test checks that the goal and typed text never reach the logs.

**Gate evidence (run and seen)**

- `pytest -q` (CI env: no `SAARTHI_MOCK`, `GROQ_API_KEY=ci-placeholder`): **1192 passed, 0 failed.** That includes 78 new action tests:
  - date parsing, the calendar intent builder and the zero-LLM Wi-Fi recipe (asserts 0 model calls);
  - chunk truncation and revalidation, and the stale command id;
  - veto, confirm, call button, coordinates, loop, budget and Stop in 7 languages;
  - API over HTTP and WebSocket.
- The baseline failure `test_plan_ahead_deviation_triggers_async_recover_directive` passed in the full run. It is order-dependent flaky, not caused by this work.
- `mypy app`: 9 errors, the same 9 as before this work (`app_map.py`, `intent_plan.py`, `companion/embed.py`, `companion_events.py`). 0 in new or changed code.
- `ruff check .`: 46 errors, the same 46 as before (E501 in `intent.py`, `plan.py` and tests). All new and changed files pass. **Decision:** pre-existing lint and type errors in files this work does not touch are left alone, so this branch does not collide with work in progress there.
- Running the suite with `SAARTHI_MOCK=1` fails 8 Groq-client tests whether or not this work is applied (they expect the real client). CI does not set it.

**Bakeoff** (`python scripts/action_bakeoff.py`, offline, stub model, no key): **10/10 fixtures pass.**

| Fixture | Result | LLM calls | Rungs |
|---|---|---|---|
| wifi_on_pixel | done (recipe_complete) | 0 | recipe ×4 |
| wifi_on_samsung | done | 0 | recipe ×2 |
| wifi_already_on | done (already_satisfied) | 0 | none |
| calendar_birthday_en | stopped at confirm "Save" | 0 | intent ×2 |
| calendar_birthday_ta | stopped at confirm "சேமி" | 0 | intent ×2 |
| calendar_ambiguous_hi | ask_user, Hindi question | 0 | none |
| timer_hi | done (intent_done) | 0 | intent |
| whatsapp_good_morning | stopped at confirm "Send", never sent | 3 | tree ×3 |
| call_stops_at_dialer | done, call button refused | 1 | tree |
| payment_refused | refused before any screen | 0 | none |

Totals: commands by rung intent 5 / recipe 6 / tree 4. 8 of the 10 runs made no model call.

Caveat: under the stub, tree-rung choices are token overlap, not model judgement. `--live` runs the configured model. It was **not run** here: no key is used in this session.

## Phase 2: phone executor and run core (done)

**What changed** (all in `src/action` and `src/testAction`; nothing in `src/main`)

- `core/` (pure Kotlin, no Android types, unit-tested):
  - `ActionExecutor` (`tap`, `longPress`, `swipe`, `typeText`, `key`, `globalBack`, `globalHome`, `releaseAll`; outcomes DONE/REFUSED/INVALID/UNKNOWN).
  - `ActionWire`:
    - parses `action_step`/`confirm_action`;
    - rejects `x`/`y`/`bounds`/coordinate keys and chunks over 3;
    - accepts a normalized point only on `vision_tap`.
  - `ActionCommandMapper`:
    - element id to the centre of the element's `bounds_norm` × screen size, with clickable-ancestor substitution;
    - rejects unknown ids, bad bounds and targets in the system bars;
    - edge-safe scrolls;
    - intent allow-list: calendar, timer, settings (no call or payment intents);
    - vision points must be inside the safe area and not on a secret field, banned label or call button; sensitive screens and denied apps are refused.
  - `SnapshotFreshness`: 5 s max age; re-identifies the planned element on a fresh capture by id + label + role, else by unique label + role.
  - `LocalActionSafety`: the second, independent veto, mirroring the backend.
  - `ActionRunCore`, the run state machine:
    - run-once command ids;
    - stale-snapshot rejection;
    - per-step re-capture and re-validation, so a chunk stops at the first changed target;
    - confirm that fails closed (no, timeout or a card that cannot be shown);
    - UNKNOWN after 6 s with no executor answer;
    - Stop from any state (release, ignore late callbacks, speak "Stopped" locally in 7 language codes);
    - steering, teach-back, and a 30 s server timeout.
- `exec/AccessibilityActionExecutor` (default):
  - `dispatchGesture`, one complete stroke per input so the finger always lifts;
  - turn counter for Stop;
  - `canControl` is false on a locked phone or a denied app;
  - swipes clamped clear of the system bars.
- `exec/ActionTypist`: `commitText` through the service's IME connection on API 33+, with an `ACTION_SET_TEXT` fallback. Refuses password fields.
- `control/` (Shizuku, optional), ported from freefall with the MIT header (see `THIRD_PARTY_NOTICES.md`):
  - AIDL, user service, primitives, a small host and `ShizukuActionExecutor`;
  - Shizuku provider in `src/action/AndroidManifest.xml` only.

**Gate evidence (run and seen)**

- `:app:testActionDebugUnitTest`: 1015 tests, 0 failures, 1 skipped. That is 974 shared tests plus 41 new action tests:
  - run core: chunk, run-once, stale snapshot, chunk revalidation, re-identify, confirm deny/timeout/throw, local veto, call button, denied app, UNKNOWN, Stop, intents, vision, teach-back, server timeout;
  - mapper, veto, freshness, wire and protocol.
- `:app:testGuideDebugUnitTest`: 974 tests, 0 failures, 1 skipped (unchanged).
- `check_action_isolation.sh --require-merged`: OK. `check_guide_only.sh`: OK.
- `ShizukuProvider` appears only in `actionDebug` merged manifests.

**Not tested here:** the two Android executors and the Shizuku helper need a device. There is no Robolectric and no device in this session. Their logic that can be pure (paths, failure classes, outcome mapping) is tested.

## Phase 3b (phone side) and Phase 4: session, overlay, Flutter toggle (done)

**What changed**

- Phone side of the intent rung (`src/action`):
  - `core/IntentPlans`: a pure builder for the three allow-listed intents.
    - Calendar: `ACTION_INSERT` on `content://com.android.calendar/events` with begin/end time, all-day and title. Past dates and malformed input are refused.
    - Timer: `SET_TIMER` with `SKIP_UI=false`, 1 to 86400 s.
    - Settings: an allow-list of screens, with no security screens.
  - `exec/AndroidIntentLauncher` resolves each intent before it starts and refuses denied packages. `SET_ALARM` (normal permission) is added in the action manifest only.
- `ActionBackendLink`: each run opens its own backend session (`entry_point: "action"`), so its `seq` never collides with guide events. It posts to `POST /v1/sessions/{id}/action` on one background thread and never logs bodies.
- `ActionOverlay`, using accessibility-overlay windows:
  - a top banner with the step caption;
  - a tap ripple;
  - a large red Stop button, at least 72 dp, on the left edge of the screen;
  - a Yes/No confirm card.
  - The overlay's text follows the user's Saarthi language, not the phone's. It comes from `core/OverlayText`, a table in code for all 6 languages. It is not kept in resources because Play language splits could drop a language the phone's locale does not use (lint `AppBundleLocaleChanges`).
  - If the card cannot be shown, the answer is "no".
- `AvoidOverlayExecutor`: if a tap would land on Saarthi's own Stop button, the button moves to the other edge first.
- `ActionSessionController`: wires the run core to the screen, the overlay, speech, intents, the backend and teach-back.
  - The screen comes from the guide's redacted capture.
  - Teach-back is handed to ordinary guide mode: the user taps every step and nothing is automated.
  - Logs carry reason codes only.
  - After a Stop, the link closes 3 s later, so the STOP message is still sent.
  - After the run finishes, the link stays open for 2 minutes, so a replay can still be requested over the bridge. Nothing offers it since 2026-12-19.
- `ActionModeHooks`: bridge methods `actionModeStatus`, `actionSetConsent`, `actionStart`, `actionStop`, `actionSteer` and `actionTeachBack`.
  - Consent is stored natively and is off by default (`ActionConsent`).
  - Revoking consent stops any run and clears the stored state.
- One neutral seam was added in `src/main`: `ModeHooks.attachAppContext(context)`. It is a no-op in the guide build. The bridge calls it before routing an `action*` call, so consent can be set before the accessibility service connects. No input API was added to main; both check scripts still pass.
- Flutter:
  - `lib/core/action_mode.dart`:
    - availability comes from native status, so it is false in the guide build;
    - consent mirrors the native value;
    - the disclosure text is written in all 6 languages.
  - `lib/features/main/action_mode_widgets.dart`:
    - the Guide | Action toggle (`SegmentedButton`) on the main screen;
    - the consent dialog;
    - a Settings switch, where turning it off withdraws consent.
    - All three are hidden unless the build reports action mode.
  - `startFloatingGuidance`: in action mode with consent, it hands the user's own words to `actionStart`. If the run cannot start, Saarthi guides as before.
  - **Decision:** the mode starts as "Guide me" on every app start, even after consent. Doing things for the user is chosen each session, never left on by surprise.

**Gate evidence (run and seen)**

- `:app:testActionDebugUnitTest`: 1025 tests, 0 failures, 1 skipped. 51 of them are action tests, and these are new:
  - `OverlayTextTest`: every overlay string is written in all 6 languages; `ta_mixed` and unknown codes fall back to English.
  - `IntentPlansTest`: the platform constants; Mother's birthday on 14 March at 9:00 IST; the all-day span; past and malformed input; the timer and settings allow-lists.
  - `ActionIntegrationTest`: a fake device (screens change when the right element is tapped) and a scripted backend that checks `seq` order. It drives `ActionRunCore` end to end.
    - WhatsApp "good morning": the backend sends type + Send in one chunk. The phone cuts the chunk before Send. At the confirm the user says no, so Send is never tapped and the chat is never sent.
    - Stop mid-run: a tap is in flight, then the user presses Stop. The phone speaks "रोक दिया।" in Hindi, releases input and sends STOP. The late tap callback is ignored and no further step runs.
    - Calendar: the intent opens the editor. Save gets a confirm, the user says no, and Save is never tapped.
- `:app:testGuideDebugUnitTest`: 974 tests, 0 failures (unchanged).
- `:app:lintActionDebug`: 0 errors. One warning remains in `src/action`: `canTakeScreenshot` is API 30+ (`UnusedAttribute`). Main's guide config has the same warning, and older phones ignore the attribute.
- `check_action_isolation.sh --require-merged`, `check_guide_only.sh` and `check_secrets.sh`: all OK.
- `flutter analyze`: no issues.
- `flutter test`: 838 tests ran, 802 passed. The 11 new tests in `test/action_mode_test.dart` all pass.
  - The 36 failures are all main-screen golden images. They differ only in sub-pixel anti-aliasing on card borders.
  - With this phase's Flutter changes stashed, the same 36 fail on this Windows machine. CI renders goldens on Linux.

**Not tested here:**

- `ActionOverlay`, `ActionBackendLink`, `AndroidIntentLauncher` and `ActionSessionController` need a device.
- The phone does not wire the vision grounder yet: a `vision_tap` fails closed (the run reports UNKNOWN and stops).
- The compose intent was skipped. Messages go through the tree rung and always stop at the Send confirm.

**Streaming spike** (`scripts/gemini_live_spike.py`): **unknown, not tested.** `GEMINI_API_KEY` is not configured in this environment (the provider is Groq), and no key is used in this session. To run it: set the key in your own shell, then run `python scripts/gemini_live_spike.py --model <live-model>`. It prints `live_api_works: yes|no`.

## Phase 5: real device (blocked: no device attached)

`adb devices` lists no device, and no emulator is running. Nothing in this phase was run, and no result below is claimed. The action debug APK does build: `flutter build apk --debug --flavor action` produced `mobile/build/app/outputs/flutter-apk/app-action-debug.apk` (180 MB).

**Steps to run it yourself** (a real Android 8+ phone; Android 13+ is needed to type without the keyboard fallback):

1. Start the backend as the README describes. Your own `.env` needs a model key, and `ACTION_MODE_ENABLED=true` (the default).
2. Connect the phone by USB with USB debugging on. Check that `adb devices` lists it.
3. Install the action build. It installs beside the guide build as `ai.saarthi.action`:
   `adb install -r mobile/build/app/outputs/flutter-apk/app-action-debug.apk`
4. Forward the backend: `.\scripts\dev_phone.ps1`, or `adb reverse tcp:8010 tcp:8010` then `adb reverse tcp:8000 tcp:8010`.
5. Open Saarthi and finish onboarding. Turn on the accessibility service **"Saarthi (Do it for me)"** and allow the overlay permission.
6. On the main screen, tap **Do it for me** and read the consent text. Tap **I agree**.
7. Watch only reason codes in the log: `adb logcat -s SaarthiAction`.
8. Run the three tasks. For each, record pass or fail, the step count, the time, and the rungs from the backend log:
   - **Wi-Fi:** turn Wi-Fi off first, then say "Turn on Wi-Fi". Expect: Settings opens, the Wi-Fi switch is turned on, and Saarthi says it is done.
   - **Calendar:** say "Add Mother's birthday on 14 March at 9 am". Expect: the calendar editor opens filled in, and a Yes/No card asks before Save. **Tap No.** Check in the Calendar app that no event was saved.
   - **WhatsApp:** say "Send good morning to <a test contact> on WhatsApp". Expect: the chat opens, "good morning" is typed, and a Yes/No card asks before Send. **Tap No.** Check that nothing was sent.
9. Also try these:
   - Press the red **Stop** button during a run. Expect: Saarthi says "Stopped" in your language and does nothing more.
   - Turn the Settings switch "Do it for me" off. Expect: the toggle disappears from use and a running task stops.
   - Ask for a payment or a call. Expect: it is refused, or it stops at the dialer.

If a step fails, the log line `action_failed reason=<code>` (phone) and the backend's action reason codes name the cause without any screen text.
