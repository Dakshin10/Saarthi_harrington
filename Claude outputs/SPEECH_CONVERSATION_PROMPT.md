# Coding prompt: two-way speech for Saarthi (conversation loop, talk during guidance, medicine voice)

Copy everything below the line into a coding agent session opened at the repo root.
Run it **after** the 5-screen consolidation (`feat/consolidate-5-screens`) is merged: it builds on the new main screen in `mobile/lib/features/main/`.

---

## Goal

Make Saarthi a natural back-and-forth voice companion for elderly users:

1. **Conversation loop:** the user speaks, Saarthi answers, then listens again. No need to press buttons between turns.
2. **Talk during guidance:** while a guide runs over another app, the user can speak ("where is it?", "I can't find it", "what is this button?") and Saarthi answers, then continues the guide.
3. **Medicine voice:** the user can ask about their own medicines by voice ("what do I take now?", "tell me all my medicines", "did I take the morning one?") and get spoken answers.

Out of scope: the mascot character, helper-recorded guides, family-web, wake word.

## Fixed rules (do not change)

- **Guide-only.** Voice may explain, repeat, re-check or move between guide steps. It never taps, types or performs gestures for the user. No `performAction`, `dispatchGesture`, `performGlobalAction`. `scripts/check_guide_only.sh` must stay green.
- **Medicines:** follow `docs/companion/MEDICINES_TAB_CODING_PROMPT.md` "Fixed decisions". No medical knowledge from an AI. Medicine answers come only from what was saved (label, purpose, times, label text). Medicine text is spoken with the **on-device Android voice only** (not `NeuralVoicePlayer`). Never log medicine text.
- **No new permissions.** `RECORD_AUDIO` already exists.
- **Mic is never always-on.** It opens only on a tap or in a short answer window right after Saarthi speaks. Never open the mic while media is playing (existing `isMediaPlaying` check, A06) or while Saarthi itself is speaking (except the existing barge-in monitor, which records nothing).
- **Six languages** (en, ta, hi, kn, te, ml) for every new spoken or visible string, using `pickLang(...)` in Flutter and `TemplateLines` / existing string helpers in Kotlin. Mark new kn/te/ml words `NEEDS NATIVE REVIEW` (existing convention in `ControlGrammar.kt`).
- Elder accessibility: tap targets ≥ 48 dp, TalkBack labels on every new control, respect font scale and reduce-motion.

## What already exists (reuse, do not rebuild)

| Piece | Where | Notes |
|---|---|---|
| Spoken control commands | `mobile/android/.../voice/ControlGrammar.kt` | REPEAT, SHOW_AGAIN, SLOWER, LOUDER, STOP, BACK, YES, NO, DONE, HELP; ≤ 4 words, fuzzy ≥ 0.85, 6 languages |
| Guide command handler | `SaarthiAccessibilityService.handleVoiceControlCommand` (~line 1007) | Maps commands to repeat / help / slower / re-check / stop / back |
| Bridge | `bridge/SaarthiHostApiImpl.kt` `"handleVoiceCommand"`, `"startVoiceInput"`, `"stopVoiceInput"`, `"isMediaPlaying"` | Only reachable from Flutter today |
| Mic + STT | `VoiceClipRecorder.kt`, `StreamingTranscriber.kt` (WS `/v1/voice/listen`), `DeviceSpeechRecognizer.kt`, `DeviceSttPolicy.kt`, `ListeningState.kt` | |
| TTS | `TtsSpeaker.kt`, `NeuralVoicePlayer.kt`, `OfflinePromptPlayer.kt` | |
| Barge-in | `BargeInMonitor.kt`, `BargeInDetector.kt` | Stops TTS when the user speaks |
| Orb | `overlay/MicBubbleView.kt` (IDLE, LISTENING, THINKING, SPEAKING), `OrbPlacement`, `OrbPolicy` | **Hidden during guidance** (`OverlayManager.kt:39`) |
| Step card | `overlay/StepCardView.kt` | Repeat, Help, Slower, Stop, More buttons |
| Recovery | `resolve/EscalationLadder.kt`, `PathVerifier.kt`, `PostconditionEvaluator.kt`, `StepEngine.kt` | |
| Medicine router | `companion/med/MedQuestionRouter.kt` (Kinds: RED_FLAG, ANSWER, DECLINE, TAKEN, NONE), `MedModel.kt`, Flutter `companion/med/med_intercept.dart` | Red flag first, then dose log, then label answers, then decline |
| Backend | `POST /v1/sessions/{id}/events`, `/recover`, WS `/{id}/stream`, `/circle-ask`; voice `/v1/voice/listen`, `/transcribe`, `/tts*` | Prompt safety: `agent/prompts/sanitization.py` (`wrap_untrusted_ui_block`) |

**Gap today:** during guidance the user is inside another app, the orb is hidden, and `handleVoiceControlCommand` can only be reached from Flutter. So the user cannot talk mid-guide.

## Steps (in this order; one commit each; tests with each step)

### Step 0: Prerequisites (backend)

1. **STT billing fix.** `backend/app/integrations/voice/listen.py` re-sends all audio so far on every partial, but `voice.py:~329` charges only `session.duration_s`. Track seconds actually sent to the provider per request and charge those via `charge_stt`. Log `billed_stt_seconds` per provider (no transcript). Test: a 10 s session with partials charges the summed sent seconds.
2. **Spoken PII masking.** Before any transcript reaches the LLM (intent node, the new ask endpoint below), mask OTP-like digit runs (4–8 digits), phone numbers, UPI IDs and card-like numbers. Reuse patterns from `app/nav/ingest.py` `detect_pii_reason` where possible; put the masker in one module (e.g. `app/agent/prompts/transcript_redact.py`). Test: "my OTP is 123456" reaches the LLM as "my OTP is [number]". Spoken OTP sharing must still trigger the scam warning.

### Step 1: Conversation turn engine (Kotlin, shared)

Create `mobile/android/.../voice/ConversationTurnEngine.kt`, a small state machine:
`IDLE → LISTENING → THINKING → SPEAKING → ANSWER_WINDOW → (LISTENING | IDLE)`.

- `ANSWER_WINDOW`: after Saarthi finishes a spoken reply that expects an answer, keep the mic ready for **5 s** (named constant). If the user speaks, go to LISTENING; if silent, go to IDLE with no sound.
- A setting "Keep listening after Saarthi asks" (Settings → Simple section), **default ON**, used only after replies that ask the user something, never after plain step instructions. Tap-to-talk always works.
- Never listen while TTS plays. Barge-in (`BargeInMonitor`) stops TTS and moves to LISTENING.
- If media is playing, skip ANSWER_WINDOW.
- Emit every state change as one stream (Kotlin `StateFlow`) and forward it over the bridge to Flutter, so the main screen and orb can show it (and a future mascot can). Map to `MicBubbleView.BubbleState`.
- Two failed understandings in a row → say "Sorry, I didn't catch that. You can use the buttons." and go IDLE.
- Routing order for each transcript (one function, unit-tested):
  1. Safety: scam / OTP / red-flag phrases (existing checks) → warning, stop.
  2. Medicine (`MedQuestionRouter`, Step 4) → spoken answer, on device.
  3. Guide controls (`ControlGrammar` + new commands, Step 3) when a guide is active.
  4. Screen shortcuts (open Medicines / Family / Settings) when on the main screen.
  5. Otherwise → backend (new task, or ask-during-guide in Step 3).

Unit tests: state transitions, window timeout, no listening during TTS, media skip, routing order.

### Step 2: Mic in the overlay during guidance (Kotlin)

- Add a large mic button to `StepCardView` (≥ 56 dp, TalkBack label "Talk to Saarthi" in 6 languages). Do **not** add a third overlay window; it lives on the step card.
- Tapping it starts `ConversationTurnEngine` listening directly in the service (no Flutter round trip), using the same recorder/STT path as the main screen.
- Show listening state on the card (pulsing mic, live partial text if available).
- The answer window (Step 1) applies after questions Saarthi asks during the guide (e.g. "Did you find it?").
- The step card must never cover the highlighted target (keep the existing flip logic).

### Step 3: Talk during guidance (Kotlin + backend)

1. **Extend `ControlGrammar`** with:
   - `WHERE` ("where", "where is it", "kahan hai", "எங்கே") → pulse the highlight + speak the target hint.
   - `CANT_FIND` ("I can't find it", "not there") → next rung of `EscalationLadder` (scroll hint, overflow menu, replan), never a tap.
   - `WRONG_SCREEN` ("this is wrong", "different screen") → `PathVerifier` back-cue.

   Keep the ≤ 4-word and 0.85 rules; "no, I meant X" must still not match NO. Wire them in `handleVoiceControlCommand`.
2. **Open questions mid-guide.** New endpoint `POST /v1/sessions/{session_id}/ask` with `{question, language, step_index}`.
   - The backend builds context from the current plan step and the last redacted screen snapshot (wrapped with `wrap_untrusted_ui_block`), runs the masked question (Step 0) through the safety node first, and returns `{answer_text, resume: bool}`.
   - The answer is at most 2 short sentences in the user's language. It must never contain actions or coordinates.
   - Rate-limit like other session endpoints. Add a Pydantic schema and a contract test.
   - Phone: speak the answer, then re-speak the current step and continue the guide.
   - Medicine and money/OTP questions are routed before this (Step 1 order) and never sent here.
3. **Topic switch.** If the utterance is a new task ("actually I want to call my son"), ask "Stop this guide and start the new one?" (answer window). Yes → end the current session (`/end`), start a **new session id** (do not reuse the old one), plan the new task. No → resume.
4. **"Done" behaviour** stays as today: a fresh check only, never a forced advance.

Tests: grammar matches in en/ta/hi plus the negative cases; `/ask` returns no actions, respects safety (an OTP question gets the scam warning), masks PII, answers in the request language; a topic switch creates a new session id.

### Step 4: Medicine voice conversation (Kotlin + Flutter, on device)

Extend `MedQuestionRouter` (keep its order: red flag first, decline for medical questions) with new answer kinds, all from saved data only:

| User says | Answer |
|---|---|
| "What do I take now?" | the open dose(s) now: label + purpose + "after food" if saved |
| "Tell me all my medicines" | each saved medicine: label, purpose, times (max 5 per turn, then "Shall I continue?" in the answer window) |
| "When is my next medicine?" | the next scheduled dose today, or "tomorrow at …" |
| "What is <name> for?" | the saved purpose, else "Your family did not save what it is for." |
| "Did I take the morning one?" | from today's dose log (exists) |
| "I took it" | existing TAKEN logic, unchanged |
| "Remind me in 10 minutes" / "later" | snooze the open dose with the existing reminder scheduler (one-shot, max 60 min) |
| "Can I take two?" / "With milk?" / any dosing or medical advice | existing warm decline + "Shall I call <family name>?" (dialer pre-filled, never an automatic call) |
| Red-flag symptoms | existing red-flag card (108 / call family / no) |

- **Multi-turn:** if a name matches more than one medicine or a question is ambiguous ("which one?"), ask a short follow-up in the answer window and resolve it with the next utterance. Keep the pending question for 30 s.
- **On-device speech for medicine:** when the Medicines screen is open or a medicine follow-up is pending, use `DeviceSpeechRecognizer` with prefer-offline, so medicine speech does not go to cloud STT. If offline recognition is unavailable for the language, show the buttons and say so; do not silently fall back to cloud STT on the Medicines screen.
- Spoken answers use the on-device Android voice only.
- Speak times naturally ("eight in the morning"), using existing time-phrase helpers if present.
- Works from the main screen, the Medicines screen and the orb.

Tests (`MedQuestionRouterTest` + Flutter `med_intercept` tests): each row above in en/ta/hi; medical questions always decline; red flag wins over everything; no medicine text in logs; snooze capped at 60 min; ambiguity triggers a follow-up and resolves.

### Step 5: Flutter main screen wiring

- The main screen mic uses `ConversationTurnEngine` via the bridge; show its states (listening ring, thinking dots, speaking wave) on the Talk button.
- Show each turn as a chat bubble in the conversation (user text + Saarthi reply). The conversation persists across screens.
- Medicine answers appear as a bubble with a small "Medicines" chip that opens the Medicines screen.

## Do not

- Do not add a wake word or continuous listening.
- Do not send medicine text, medicine questions or label text to the backend, Groq, Sarvam or ElevenLabs.
- Do not let `/ask` or any LLM output produce taps, coordinates or actions.
- Do not reuse a session id across tasks.
- Do not grow `SaarthiAccessibilityService.kt` (4,238 lines): put new logic in `voice/` and `resolve/` classes and call them from there.

## Verify

From `backend/`:
```
pytest
```
From `mobile/`:
```
flutter analyze
flutter test
```
From `mobile/android/`:
```
./gradlew testDebugUnitTest
```
Plus `scripts/check_guide_only.sh` and `scripts/check_secrets.sh`.

Manual device check (write results to `docs/evals/device_runs/speech_<date>.md`):
1. Bluetooth guide: mid-guide say "where is it?" → highlight pulses, hint spoken. Say "what is this button?" → short answer, then the step repeats.
2. Say "I can't find it" on a wrong page → back-cue or scroll hint, no tap.
3. Mid-guide "actually, call my son" → confirm → new session id in logs.
4. Main screen: "what do I take now?", "tell me all my medicines", "can I take two?" (decline), "chest pain" (red-flag card).
5. A 10 s spoken turn shows billed STT seconds ≈ audio seconds in logs.

## Done when

- All six steps (0–5) are merged with tests; all commands above are green.
- The user can complete a guide while talking to Saarthi without touching the step-card buttons.
- Medicine questions are answered by voice on device, never leave the phone, and never give medical advice.
- Report: files added and changed, new endpoints, the device-run results, and anything left `DONE-UNVERIFIED`.
