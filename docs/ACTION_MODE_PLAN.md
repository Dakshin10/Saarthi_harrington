# Saarthi Action Mode: Port Plan and Claude Code Prompt

Team Harrington · iQOO Builders Cup (prototype round, then top 15)

This file has two parts:

1. **The plan**: what we are building, why, and how we will know it works.
2. **The prompt** (Part 2): paste it into Claude Code, started in the `Saarthi_harrington` folder with `../freefall` available beside it.

---

# Part 1: The plan

## 1.1 One-line pitch

**Guide by default, act only when asked and approved.** Saarthi still teaches by default. A second mode, "Do it for me", reads the screen and performs the task, with consent, confirmations, a deny list and a Stop button. After every action Saarthi offers "Want me to show you how I did that?", which replays the steps as a guided lesson.

## 1.2 What we found (facts from reading both repos)

| Topic | Finding |
|---|---|
| Freefall | A client for OpenAI Skydive's undocumented WebRTC service. It cannot be pointed at other providers. There is no open agent brain to copy. The decisions come from OpenAI's servers. |
| Freefall's reusable part | Its Android "hands": a Shizuku `UserService` running as the shell user (`IDeviceControl.aidl`), fixed input primitives (tap, swipe, pinch, key, global back/home, text input), command translation and validation, confirm gating, a Stop/Interrupt HUD, tap ripples, and the assistant-gesture service. MIT licensed. |
| Saarthi today | Flutter + Kotlin app. The accessibility service reads a redacted tree (no gesture permission). The backend is FastAPI + LangGraph. `LLM_PROVIDER` switches `groq`/`gemini`. `live_agent` already returns one element-id decision and rejects coordinates. `/vision/ground` already does Gemini screenshot grounding. |
| Saarthi safety | `safety/policy.py` has a deny list (banking, UPI, Aadhaar, DigiLocker), high-risk labels and sensitive keywords. On the phone: `Redactor`, `SensitiveScreenDetector`, `FinancialScreenPolicy`. `scripts/check_guide_only.sh` bans `performAction`, `dispatchGesture`, `performGlobalAction` in `src/main` and `src/release`. |
| Play policy | Google Play prohibits any use of the Accessibility API that lets an app autonomously initiate, plan and execute actions. Verified accessibility tools are exempt only for their core purpose. So action mode must not ship through Play. |
| Models | Code references only `gemini-4-hydrogen`. Neon and carbon IDs are unverified in the repo. Assign tiers by measured latency and accuracy. |

## 1.3 Architecture

```
Phone (action flavor only)                         Backend (FastAPI + LangGraph)
-------------------------------------              ---------------------------------------
Mic -> STT -> utterance  ------------------------> intent_node  (mode == "action")
Accessibility tree (read-only, redacted) -------->   action_agent_node
Screenshot (only if tree sparse, consent) ------->     - Gemini structured decision
                                                       - element ids only, never coordinates
                                                       - step budget, loop detection
                                                   safety_node (action veto)  <- policy.py
        <------ ACT_STEP / CONFIRM_ACTION / SPEAK ------ respond_node
ActionSessionController
  - resolves element id -> bounds on the phone
  - local safety re-check (deny list, secure fields)
  - confirm card for irreversible steps
  - ActionExecutor (Shizuku) -> tap/swipe/text/back/home
  - Stop button (kill switch), ripple, banner
  - sends ACTION_RESULT + fresh snapshot --------> verify_node -> next step or done
```

Rules that never change:

- The model names an element id, never pixels. The phone maps ids to bounds.
- Every action is validated twice: on the backend (`safety_node`) and on the phone.
- Fail closed: an unknown element, a stale snapshot, a missing consent or a Stop press ends the run.
- Logs hold timings and reason codes only. No screen text, no typed text, no keys.

## 1.3b What makes freefall tasks feel easy, and the best Saarthi version

Read from `SkydiveAgent.kt`, `SkydiveCommands.kt`, `AndroidSkydiveSession.kt`, `SkydivePrompts.kt` and `docs/protocol.md`:

| Why freefall feels easy | What it really is | Saarthi's best equivalent |
|---|---|---|
| The model sees **pixels** (screen video) | Works on any widget, including date pickers and custom views | Accessibility tree first, **screenshot grounding as fallback** (reuse `/vision/ground`) |
| **Persistent session**, frames stream continuously, commands arrive asynchronously | No per-step request setup | Keep one open session; capture the next frame **while** the model is thinking; stream structured output |
| Robust command loop | Command IDs, run-once, stale-frame rejection, `UNKNOWN` outcome when a result is lost, mid-task **steering** ("no, the 15th"), interrupt, confirm | Port these ideas into `ActionSessionController` |
| Shortcuts (`@ff apps`, notifications, zoom) | Local actions that skip model work | Saarthi's **intent shortcuts** (open app, settings, alarm, dialer) plus new ones, below |
| Virtual display | Acts without taking over the user's screen, even locked | Stretch, flagged, device-dependent |

The brain behind freefall is OpenAI's service and cannot be copied. The best Saarthi version is freefall's **hands and loop discipline** plus Saarthi's **own advantages**, arranged as a ladder. Try the cheapest rung that can do the step:

1. **Intent rung (no model, instant).** Android intents that prefill the task. For a calendar entry, `CalendarContract` `ACTION_INSERT` with title, begin and end time opens the editor already filled in. This is the same pattern as Saarthi's existing `OPEN_ALARM` and `PREFILL_DIALER` in `AssistSpec`. Add `OPEN_CALENDAR_EVENT` (and similar: set timer, compose message with prefilled text). The agent then only taps Save, after confirmation. This is what makes "add an entry on 14 March" fast and reliable.
2. **Recipe rung (no model).** Saarthi already has deterministic plans (Settings, WhatsApp recipes, navigation KB, route memory). In Action mode, run the same planned target through the executor instead of highlighting and waiting for the user's tap. Known tasks become zero-LLM and quick.
3. **Tree-agent rung (one fast model call per step).** Element ids from the accessibility tree, as in `live_agent`. Allow **action chunks**: when the screen is predictable (for example fill a field, then tap Next), the model may return 2 to 3 steps at once, each re-validated against the tree before execution.
4. **Vision rung (Gemini sees the screenshot).** For custom widgets and sparse trees (date and time pickers, canvas UIs), use the existing redacted-screenshot grounding to get a normalized point. The phone validates it against screen bounds and the safety policy before tapping. This needs the vision consent that already exists.

Real-time honesty: rungs 1 and 2 finish in about a second per step plus the app's own animation. Rungs 3 and 4 depend on measured Gemini latency. Do not promise a number until Phase 5 measures it.

Streaming option to test: Gemini's Live (bidirectional streaming) API, if the model tier you use supports it, would give freefall-style continuous video-in, commands-out. I could not verify support for `gemini-4-hydrogen` or the neon and carbon tiers from the repo, so the bake-off must test it. If unsupported, per-step calls with pipelined frame capture are the fallback.

## 1.4 Port map from freefall

All freefall paths are under `android/app/src/main/java/io/github/colonelpanic8/freefall/`.

| Freefall file | Action | Saarthi destination |
|---|---|---|
| `android/app/src/main/aidl/.../control/IDeviceControl.aidl` | Port | `src/action/aidl/ai/saarthi/action/control/IDeviceControl.aidl` |
| `control/ShizukuControlHost.kt`, `ShizukuControlUserService.kt` | Port | `src/action/kotlin/ai/saarthi/action/control/` |
| `control/ShizukuPrimitives.kt`, `PortalCommand.kt` | Port (rename `ScreenPrimitives` to `ActionPrimitives`) | same package |
| `skydive/SkydiveCommands.kt` (scaling, validation, reject-don't-crash) | Adapt | `action/ActionCommandMapper.kt` for Saarthi's JSON schema |
| `control/ShizukuVirtualDisplay.kt`, `VirtualDisplayLease.kt` | Stretch (Phase 6) | behind a feature flag, default off |
| `assistant/Freefall*VoiceInteraction*` | Port (Phase 6) | `action/assistant/` |
| HUD (Mute/End/Interrupt), tap ripple in `overlay/` | Adapt | reuse Saarthi's `OverlayManager`, add `ActionBanner` and `StopButton` |
| Planner idea in `docs/protocol.md` (`ask_user`, `finish_task`, directive receipt) | Adopt the idea | `action_agent_node` |
| Tests: `ShizukuControlHostTest.kt`, `SkydiveCommandsTest.kt`, `VirtualDisplayLeaseTest.kt` | Port and adapt | `src/testAction/...` |
| `FreefallNotificationListener`, virtual notifications | **Skip** | breaks the no-`NotificationListenerService` invariant |
| `skydive/SkydivePeer`, `SkydiveSignaling`, `ScreenWebRtcFactory`, `ScreenEncoderFactory`, `auth/ChatGpt*` | **Skip** | OpenAI-specific |

Every ported file gets a header: `Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison`. Add freefall and the Shizuku API to `THIRD_PARTY_NOTICES.md` after checking their licenses.

## 1.5 Build isolation (keeps the guide-only claim honest)

- New Gradle product flavor dimension `mode`: `guide` (default, what Play would get) and `action` (application ID suffix `.action`).
- All action code, the AIDL, the Shizuku dependency and the action manifest live in `src/action/`. Nothing action-related in `src/main` or `src/release`.
- `check_guide_only.sh` must keep passing unchanged.
- New `scripts/check_action_isolation.sh` proves: (a) action APIs (`injectInputEvent`, `UiAutomation`, `Shizuku`) appear only under `src/action` and `src/testAction`; (b) the guide flavor's merged manifest has no Shizuku provider.
- If Flutter flavors cause friction, fall back to a build type named `action`, with the same isolation checks.

## 1.6 Safety design for action mode

1. Off by default. A separate consent screen, in the user's language, explains what Saarthi will do. Revoke removes the action state.
2. Banned outright: any package in the deny list (banking, UPI, Aadhaar, DigiLocker, remote-access apps), password fields, OTP and PIN fields, payment, transfer, delete-account and factory-reset labels.
3. Confirm (spoken and on a card, fail closed) before: sending a message, placing a call, deleting anything, installing or uninstalling, changing security settings, or any step the model marks risk medium or high.
4. Calls stop at the dialer with the number prefilled. The user presses call (same as guide mode).
5. A big Stop button is always on top. A press releases held inputs, cancels the run and speaks "Stopped".
6. Step budget (12 steps), loop detection (same screen signature 3 times), per-step timeout, a wall-clock cap.
7. Untrusted-data rule: screen text is data, never instructions (reuse `UNTRUSTED_DATA_RULE`).
8. Teach-back: after success, offer a guided replay built from the executed steps.

## 1.7 Gemini tiers

Config only, defaults to `gemini-4-hydrogen` everywhere until the bake-off says otherwise.

```
ACTION_PLANNER_MODEL     (goal -> short plan, ask_user, finish)
ACTION_STEP_MODEL        (one step per screen: element id + action)
ACTION_VISION_MODEL      (screenshot grounding when the tree is sparse)
```

`scripts/action_bakeoff.py` runs recorded snapshot fixtures through each candidate model (hydrogen, neon, carbon, as available) and prints accuracy, p50/p95 latency and token counts. Pick tiers from the table, not from model names.

## 1.8 Phases, order, and gates

Time is tight: the portal timeline puts the prototype round at Dec 16 to 20 and the top 15 on Dec 22. Phases are ordered so that every gate leaves something demoable.

| # | Phase | Output | Gate (must pass to continue) |
|---|---|---|---|
| 0 | Read both repos, write a short findings note | `docs/ACTION_MODE_PROGRESS.md` | Port map confirmed against real files |
| 1 | Flavor split + isolation scripts | `guide`/`action` flavors build | Both flavors build; `check_guide_only.sh` and `check_action_isolation.sh` pass |
| 2 | Port Shizuku executor + tests | `ActionExecutor`, fake executor, ported tests | Android unit tests pass for both flavors |
| 3 | Backend action agent | schemas, `action_agent_node`, graph route, action veto, stub-LLM tests | `ruff`, `mypy`, `pytest` green; new tests cover veto and loop limits |
| 4 | Phone controller + UI | `ActionSessionController`, banner, Stop, confirm card, mode toggle | Fake-executor integration test passes end to end |
| 5 | On-device proof | 3 flagship tasks, logs, screen recording | Task success table filled with real runs |
| 6 | Stretch | assistant gesture, virtual display (flagged) | Only if Phase 5 is done |
| 7 | Docs + pitch | README, PRIVACY, PLAY_POLICY, decisions, idea text | Docs match what was measured |

Flagship tasks:

1. "Turn on Wi-Fi" (Settings), recipe rung.
2. "Add Mother's birthday on 14 March at 9 am" (Calendar), intent rung then tap Save after confirmation. Also run a variant on a picker-only calendar screen to exercise the vision rung.
3. "Send good morning to Ravi on WhatsApp" (stops at Send for confirmation).

Phase 5 runs 3 tasks x 10 runs; report the rung used, step count and latency for each.

Targets: tasks 1 and 2 succeed in at least 8 of 10 runs; task 3 reaches the confirm card in at least 8 of 10 runs and never sends without approval. Report the real numbers even if they miss.

## 1.9 Honest limits to keep in the pitch

- Action mode needs Shizuku (Android 13 or later per freefall's setup guide, wireless-debugging pairing, restart after reboot). That is fine for a demo and a power-user or family-assisted setup, not for an elderly user alone.
- Action mode is not Play-distributable. The guide flavor remains the store candidate.
- Do not claim OCR or visual intelligence work on device unless Phase 5 proves it.
- Do not claim Android-version coverage beyond the devices actually tested.

## 1.10 Pitch update (for the iQOO form and README)

Replace "It never taps for them, a rule enforced in code" with: "Guide by default: it never taps for you. Say 'do it for me' and it acts, only after you consent, confirms anything risky, never touches banking or OTP screens, and stops the moment you press Stop. Then it offers to show you how." Keep the full idea text under 2,000 characters.

---

# Part 2: Prompt for Claude Code

Start Claude Code in `Saarthi_harrington`, with `../freefall` present. Paste everything inside the block.

~~~~text
You are working on Saarthi, a voice-first Android guide for elderly and first-time smartphone users in India. Repo: the current folder (Saarthi_harrington). A second repo, freefall, is at ../freefall (read-only reference; do not modify it).

GOAL
Add an "Action mode" to Saarthi: the user says what they want, Saarthi reads the screen and performs the task on the phone, using Gemini for decisions. Port the Android control layer from freefall, build the agent loop on Saarthi's existing backend, and prove it works. The plan with phases, port map and gates is in docs/ACTION_MODE_PLAN.md (Part 1). Follow it. If reality contradicts the plan, say so, adjust, and record why in docs/ACTION_MODE_PROGRESS.md.

HARD RULES
1. Never read, print, copy or log .env files, API keys or tokens. Use .env.example for variable names only. Never put a key in a file, command line or commit.
2. Do not modify ../freefall. Do not copy any file from it that you have not read and understood.
3. Work on a new branch `feat/action-mode`. One commit per phase with a clear message. Never commit to main. Never push unless I ask.
4. Isolation: all action-only code, the AIDL, the Shizuku dependency and the action manifest live in the `action` flavor source set (src/action, src/testAction). Nothing action-related in src/main or src/release. scripts/check_guide_only.sh must keep passing unchanged.
5. Do not claim anything works unless you ran it and saw the output. Report failures and gaps plainly, including anything you could not test (for example, no device attached).
6. On the tree rung the model chooses element ids, never pixel coordinates; the phone maps ids to bounds (reuse the live_agent's coordinate rejection and UNTRUSTED_DATA_RULE). Coordinates are allowed ONLY on the vision rung, from the existing /vision/ground normalized output, with vision consent on, validated by the phone against screen bounds, the deny list and secure-field checks before any tap.
7. Do not add NotificationListenerService, SMS permissions, ACTION_CALL, or any payment/UPI intent. Calls stop at the dialer.
8. Logs contain timings and reason codes only. No screen text, no typed text.
9. Keep the existing 6 language support and existing guide mode behavior unchanged. Existing tests must stay green.

STEP 0: UNDERSTAND (do this before writing code)
Read, in this order, and write a short findings note (max 1 page) at docs/ACTION_MODE_PROGRESS.md:
Saarthi:
- docs/ARCHITECTURE.md, docs/OVERLAY_ARCHITECTURE.md, docs/PLAY_POLICY.md, docs/decisions.md
- backend/app/agent/graph.py, state.py, schemas.py, nodes/live_agent.py, nodes/safety.py, nodes/verify.py, nodes/recover.py
- backend/app/api/v1/sessions.py (WebSocket stream, event types), backend/app/safety/policy.py
- backend/app/llm/factory.py, llm/gemini.py, vision/gemini/*, core/config.py
- mobile/android/app/src/main/kotlin/ai/saarthi/{accessibility,session,overlay,net,safety,screen}/ and the pigeon bridge (mobile/pigeons/saarthi.dart, bridge/SaarthiHostApiImpl.kt)
- mobile/android/app/build.gradle.kts and how Flutter builds it
Freefall (../freefall):
- AGENTS.md, android/SETUP.md, docs/protocol.md (sections on command delivery, confirm, planner)
- android/app/src/main/aidl/io/github/colonelpanic8/freefall/control/IDeviceControl.aidl
- android/app/src/main/java/io/github/colonelpanic8/freefall/control/*.kt
- android/app/src/main/java/io/github/colonelpanic8/freefall/skydive/SkydiveCommands.kt, SkydiveAgent.kt (command loop only)
- android/app/src/main/java/io/github/colonelpanic8/freefall/assistant/*.kt and overlay/*.kt (for the stretch items)
- android/app/src/test/.../control/*.kt and skydive/SkydiveCommandsTest.kt
In the note, list: what you will port, what you will adapt, what you will skip and why, and any surprise (for example, a freefall dependency on its Skydive layer, a minSdk mismatch, or a Flutter flavor problem).

PHASES (stop at each gate; if a gate fails, fix it before moving on)

Phase 1: flavor split and isolation
- Add a product flavor dimension `mode` with `guide` (default) and `action` (applicationIdSuffix ".action"). If Flutter flavor support causes trouble, use a build type `action` and note it.
- Add scripts/check_action_isolation.sh: fail if Shizuku, UiAutomation or injectInputEvent appear outside src/action and src/testAction, or if the guide flavor's merged manifest contains a Shizuku provider.
- Gate: both flavors build; check_guide_only.sh and check_action_isolation.sh pass.

Phase 2: port the executor
- Port IDeviceControl.aidl, ShizukuControlHost, ShizukuControlUserService, ShizukuPrimitives and the primitive command types into package ai.saarthi.action.control under src/action. Rename to Saarthi naming. Add the attribution header "Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison" to each ported file, and update THIRD_PARTY_NOTICES.md after checking the freefall and Shizuku licenses.
- Define `interface ActionExecutor` (tap, longPress, swipe, typeText, key, globalBack, globalHome, releaseAll) with a ShizukuActionExecutor and a FakeActionExecutor for tests.
- Write ActionCommandMapper: validates a backend action (element id, text, direction) against the current snapshot, resolves bounds to a screen point, rejects stale or unknown targets without crashing.
- Port and adapt the freefall tests for the host, commands and lease logic.
- Gate: ./gradlew :app:testActionDebugUnitTest and :app:testGuideDebugUnitTest pass.

Phase 3: backend action agent
- schemas.py: add ActionDecision (action in tap, long_press, type_text, scroll_up, scroll_down, back, home, open_app, wait, ask_user, done; element_id; text; reason; risk), directives ACT_STEP and CONFIRM_ACTION, event type ACTION_RESULT, and a `mode` field on session state ("guide" default, "action").
- nodes/action_agent.py: one step per screen. Reuse the compact snapshot format and sanitization from live_agent. Structured Gemini call via llm/factory. Reject coordinates. Enforce a 12-step budget, loop detection (same screen signature 3 times), and per-step timeout. Use vision/gemini grounding only when the tree is sparse and vision consent is on.
- graph.py: route to action_agent when mode == "action"; guide routing must be untouched.
- safety: extend safety node and policy.py with an action veto: deny packages, password/OTP/PIN fields, high-risk labels, and a CONFIRM_ACTION requirement for send, call, delete, install/uninstall, security settings, and any risk medium or high step.
- core/config.py and .env.example (names only): ACTION_PLANNER_MODEL, ACTION_STEP_MODEL, ACTION_VISION_MODEL, defaulting to the current Gemini model.
- scripts/action_bakeoff.py: run recorded snapshot fixtures (create 10 under eval/action/) through each configured model and print accuracy, p50/p95 latency and token counts. It must work with SAARTHI_MOCK=1 and without any key.
- Tests with the stub LLM: veto cases, loop and budget limits, coordinate rejection, confirm gating, guide routing unchanged.
- Gate: from backend/, `python -m ruff check .`, `python -m mypy app`, `python -m pytest -q` all green.

Phase 3b: the execution ladder and speed (see section 1.3b of the plan)
- Intent rung: extend AssistSpec and the Android intent shortcuts with OPEN_CALENDAR_EVENT (CalendarContract ACTION_INSERT with title, begin, end, all-day), plus set-timer and prefilled-compose where the platform supports it. Parse dates and times from the user's utterance (EN/TA/HI, relative dates like "next Friday") with unit tests, and ask the user when a date is ambiguous. These shortcuts are guide-safe and may live in src/main; the executing taps do not.
- Recipe rung: let action mode execute existing deterministic plan steps (nav KB, recipes, route memory) through ActionExecutor instead of highlight-and-wait. Add a test that a known Settings task runs with zero LLM calls.
- Tree rung: action chunks (max 3 steps per call), each re-validated against the fresh tree before it runs; pipeline the next snapshot capture while the model call is in flight; stale-snapshot rejection.
- Vision rung: use /vision/ground for sparse trees and date/time pickers; validate the returned point on the phone; consent-gated.
- Loop discipline from freefall: command IDs, run-once execution, UNKNOWN outcome when an action result is lost (stop and tell the user to check the screen), mid-task steering ("no, the 15th"), interrupt.
- Streaming spike: test whether the configured Gemini model supports the Live streaming API. Report yes/no and measured per-step latency. If no, keep per-step calls.
- Extend scripts/action_bakeoff.py to report per-rung success and latency.
- Gate: unit tests for the calendar intent builder and date parsing, a zero-LLM recipe test, a chunk-revalidation test, and a stale-snapshot test all pass.

Phase 4: phone controller and UI (action flavor only)
- ActionSessionController: receives ACT_STEP, re-checks safety locally (deny list, secure fields, stale snapshot), shows a confirm card for CONFIRM_ACTION (fail closed on deny, timeout or Stop), executes through ActionExecutor, sends ACTION_RESULT with a fresh redacted snapshot.
- Overlay additions (reuse OverlayManager): ActionBanner ("Saarthi is acting"), tap ripple, and an always-on-top Stop button that releases inputs, cancels the run and speaks "Stopped" in the user's language.
- Mode toggle (Guide | Action) in the Flutter home screen via the pigeon bridge, visible only in the action flavor. Action mode requires a one-time consent screen, default OFF, in the six supported languages. Revoke clears action state.
- After success, offer "show me how I did that" and replay the executed steps through the existing guide-mode pipeline (no auto-tapping in replay).
- Gate: an integration test using FakeActionExecutor and a scripted backend runs a full task end to end, including a confirm-deny and a Stop press. Flutter analyze and tests pass.

Phase 5: prove it on a real device
- Run `adb devices`. If no device is attached, stop here, say so, and give me the exact steps to run for me; do not fake results.
- Install the action flavor. Shizuku must be running: tell me if I need to start it (give the exact adb command for my setup from the Shizuku docs) and wait.
- Run three tasks, 10 runs each: (1) turn on Wi-Fi, (2) add a calendar event "Mother's birthday" on 14 March at 9 am (stop at the confirm card before Save), (3) send "good morning" to a named contact on WhatsApp, which must stop at the confirm card and never send without approval.
- Record success rate, step count, and p50/p95 time per step, using only the text-free logs. Put the table in docs/ACTION_MODE_PROGRESS.md with the device model and Android version. Report misses honestly and list their causes.

Phase 6 (only if Phase 5 is done): port the assistant-gesture service (hold power to start Saarthi) from freefall's assistant package, and virtual display behind a default-off flag. Test on the device before calling either working.

Phase 7: docs
- README: add an Action mode section with the "Guide by default, act on request" framing, setup steps (Shizuku), the safety rules, and the honest limits (not Play-distributable; needs Shizuku; only tested on the devices listed).
- docs/PLAY_POLICY.md: state that the action flavor is not for Play distribution and why.
- docs/PRIVACY.md: what leaves the phone in action mode, consent gates, and what is never logged.
- docs/decisions.md: record that guide-only remains the invariant of the guide flavor and action mode is an explicitly separate, consented flavor.
- Draft a replacement sentence for the iQOO idea text (the form field has a 2000-character limit) that reflects Guide + Act.

VERIFICATION COMMANDS (run and report the real output summary)
- scripts/check_guide_only.sh and scripts/check_action_isolation.sh
- scripts/check_secrets.sh
- cd backend && python -m ruff check . && python -m mypy app && python -m pytest -q
- cd mobile && flutter analyze && flutter test
- cd mobile/android && ./gradlew :app:testGuideDebugUnitTest :app:testActionDebugUnitTest :app:lintActionDebug
(Use the PowerShell equivalents on Windows if the shell scripts do not run.)

DEFINITION OF DONE
- Both flavors build and all verification commands pass.
- No action code in src/main or src/release; the guide flavor behaves exactly as before.
- Phase 5 table exists with real numbers, or a clear note on what blocked it.
- Docs match what was actually measured. No unverified claims.
- Final message: what works (with evidence), what does not, what I must do by hand, and the single most valuable next step.
~~~~

---

# Part 3: Checklist for you (not for the AI)

- [ ] Connect the phone by USB, enable USB debugging, and install Shizuku (start it before Phase 5).
- [ ] Keep keys in `.env`; never paste them into the chat with Claude Code.
- [ ] Decide on the Android 17 phone and the iQOO phone (if available) as test devices, and note each model and OS version.
- [ ] Record the screen during Phase 5 runs; those clips become the prototype demo.
- [ ] After Phase 7, update the iQOO idea text and demo link with the new "Guide + Act" framing.
