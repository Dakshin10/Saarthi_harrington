c# Coding prompt: voice screen, continuous conversation, understanding partial speech

Paste everything below the line into a coding agent opened at the repo root.

---

## Goal

Saarthi is a voice guide for elderly users (Flutter + Kotlin app in `mobile/`, FastAPI backend in `backend/`). Fix three problems:

1. **Own voice screen.** Today the transcript, the numbered step list and the Start Guidance / Cancel buttons pile up on the main screen, pushing Medicines and Family down. Talking must happen on a full-screen voice view. The main screen stays clean.
2. **Continuous conversation.** One tap starts a conversation. Saarthi listens, answers and listens again until the user finishes. No tap between turns.
3. **Understand partial speech.** "Letters are too small", "bigger", "can't hear anything" must be enough. Saarthi works out the likely meaning and starts the guide, or asks one short question.

Target experience:

> User taps the mic: "WhatsApp letters small"
> Saarthi: "I'll help you make the letters bigger in WhatsApp." The guide starts by itself.

> User: "Letters are too small"
> Saarthi: "In WhatsApp, or on the whole phone?" The mic opens by itself.
> User: "Whole phone"
> Saarthi: "Okay, the whole phone." The guide starts by itself.

## Rules that do not change

- **Guide-only.** "Start the guide" means: open the target app and highlight each step. The user still makes every tap. Do not add `performAction`, `dispatchGesture` or `performGlobalAction`. `scripts/check_guide_only.sh` must pass. Voice-executed toggles are a separate task (`VOICE_ACTIONS_PROMPT.md`); do not build them here.
- **Safety first.** Scam, OTP and payment checks run before any interpretation. A partial phrase is never interpreted into a payment, a deletion or an account change.
- **Medicine stays on the phone.** Keep `MedIntercept` before the backend. Medicine follow-ups keep using on-device speech recognition and on-device TTS.
- **The mic is never open in secret.** It opens only inside a conversation the user started, with a visible listening state. No wake word. It closes when the voice screen closes or the app goes to the background.
- **No transcripts in logs.**
- **Six languages** (en, ta, hi, kn, te, ml) for every new string, through `pickLang` / `get_message` / `GuidedStrings`. Mark new kn, te and ml text `NEEDS NATIVE REVIEW`.
- Tap targets at least 48 dp, TalkBack labels, large-font support, and reduced motion respected.

## Before you start

The working tree has unfinished onboarding changes plus `VoiceEndpointDetector.kt`, and `stopSpeaking` in `SaarthiHostApiImpl.kt` and `saarthi_bridge.dart`. Keep all of it, and do not mix it into your commits. `stopSpeaking` is needed here. Some Kotlin and Dart files use mixed line endings: edit in place and do not rewrite whole files.

## Causes already found in the code

Confirm each one, then fix the cause and not the symptom.

| # | Problem | Cause |
|---|---|---|
| A | Steps and buttons fill the main screen | `main_screen.dart` embeds `ConversationView`, and `_MessageBubble` in `conversation_view.dart` renders every `plan.steps` entry plus the buttons |
| B | Old plans keep live buttons | `hideActions` only compares against the current `pendingConfirm`. Once that clears, every old plan shows Start Guidance again |
| C | Conversation stops after a plan | `_sendToBackend` in `conversation_controller.dart` sets `voiceMode: false` when the reply has steps. It calls `_answerWindow()` only when `plan.steps.isEmpty` |
| D | Silence or an unclear answer ends everything | `_listenOnce` sets `voiceMode: false` when nothing is heard. `_handleUnheardSpeech` does too. `ConfirmCard._listen` listens once, and an unclear answer leaves only buttons |
| E | Saarthi asks for confirmation almost every time | The app sends `echo_enabled: true`, so `confirm_node` in `plan.py` returns `CONFIRM_INTENT` for every plan with 2 or more steps. `ConfirmPolicy` treats that as `serverRequested`, so its confidence rules are never reached. `EventResponse` has no confidence field |
| F | Partial phrases get "What exactly would you like me to help with?" | `is_bare_or_unclear_utterance` (`intent_fidelity.py`) is true for "letters are too small", "whatsapp letters small", "I can't hear anything", "too loud", "bigger", "internet not coming" and "call my son". `_classify_utterance` then asks, unless the model returned both an app and a rewritten goal. `IntentResult` has no confidence and no alternatives |
| G | "Why is there no sound" gets a text answer | `is_question_utterance` is true. If no app or setting is recognised, the result is `how_to_question` even though a guide would help |
| H | Wrong plan: "Tap Appearance, Tap Back" | `plan_from_app_map` runs before the recipe lookup. `com.whatsapp.json` has no Font size control (its Chats settings page was never crawled). `_controls()` offers "Back" as a destination, and the only Back that gives this route is the one on the Appearance page |
| I | The same request gives different plans | `plan_node` builds `goal_text` from the raw transcript first. Filler such as "text of font size … maybe" reaches the planner and the confirmation text |
| J | Follow-ups lose their meaning | `sendUtterance` calls `_startFreshSession` once a task exists, so "no, in the phone" arrives with no earlier goal or turns |
| K | Clarifying questions are in the wrong language | `AskDirective`s in `intent.py` hardcode romanised Tamil `speech_text` and English `caption_text`. The app shows and speaks `caption_text`, so Hindi and Tamil users hear English |

## Part 1: Voice screen (Flutter)

Create `mobile/lib/features/voice_session/`:

- `voice_session_machine.dart`: pure Dart state machine (Part 2)
- `voice_session_screen.dart`: full-screen route
- `voice_session_widgets.dart`: orb, caption and choice buttons

**Layout, top to bottom:**

1. Close button (X) and the Saarthi wordmark.
2. Saarthi's latest sentence in large text. One sentence only.
3. A large orb showing the state: Listening, Understanding, Speaking, or Opening. Reuse the visuals from `listening_view.dart`, including the live mic level.
4. The user's live caption from `SaarthiBridge.voicePartial`, replaced by the final text.
5. When Saarthi asks something: 2 or 3 large answer buttons, full width, at least 64 dp high. The user can speak or tap.
6. A small "Type instead" link that opens a text field on this screen.

**Never show a numbered step list.** Steps appear one at a time on the overlay during the guide.

**Main screen changes:**

- The mic opens `VoiceSessionScreen` and starts listening at once. This replaces the in-place `ListeningView` swap.
- The text field sends the text to the same voice screen, in typed mode: the mic stays closed unless the user taps it.
- Remove `ConversationView` from `main_screen.dart`. The main screen keeps the greeting, mic, text field, Medicines, Family and footer, with no transcript.
- `_startPendingRequest`, `initialPrompt`, `startListening` and `_runFamilyLesson` also open the voice screen. Never open two copies: if one is open, send the request to it.
- Offline: show the offline notice and quick-guide cards on the voice screen.
- When the user returns to Saarthi after a guide, show the clean main screen, not the old plan.

Keep `ConversationController` as the owner of routing, intercepts and guide start. Move its turn-taking into the new machine. Delete UI that becomes unused, including the plan block in `_MessageBubble`.

## Part 2: Continuous conversation

`VoiceSessionMachine` has the states `idle, listening, understanding, speaking, choosing, launching, ended`. It is immutable and has no Flutter or bridge imports, so it can be unit-tested. The controller performs its effects.

| Event | Next |
|---|---|
| Mic tapped | listening |
| Text heard | understanding |
| Reply finished, no guide to start | listening, whether or not the reply was a question |
| Reply finished with choices | choosing, with the mic open |
| Reply finished, guide ready | launching, then `startFloatingGuidance`, then close the voice screen |
| Guide failed to start | speak the reason, show the permission button, stay on the screen |
| Orb tapped while speaking | `SaarthiBridge.stopSpeaking()`, then listening |
| Silence, first time | say once "I'm listening. What would you like to do?", then listening |
| Silence, second time in a row | ended, without speaking. The orb shows "Tap to talk" |
| Speech not understood twice in a row | show 3 suggestion buttons and keep listening once more |
| "stop", "bye", "that's all", "thank you, enough" (six languages) | say a short goodbye, then ended |
| Close, back, app in background, incoming call | stop mic and voice, then ended |

Details:

- Never record while Saarthi is speaking. Wait for `speakAndWait` to finish, then about 250 ms, so the mic does not hear Saarthi's own voice.
- Give every turn an id. Ignore any result from an older turn, so a late network reply cannot speak or start a guide after the user closed the screen or said something new.
- If understanding takes more than 1.5 s, say one short line such as "One moment". Do not repeat it.
- Keep `END_SILENCE_MS` at 900 for normal turns. If the text so far ends in an unfinished way ("I want to", "in the", "and"), listen once more and join both parts before sending.
- The setting `keepListening` still applies. ON: the loop above. OFF: one turn, then "Tap to talk". Update its description to match.
- Media playing: do not reopen the mic automatically; show "Tap to talk".
- Replace `ConfirmCard`'s own single listen with the machine's `choosing` state. `parseYesNo` unclear: treat the words as a new or corrected request. "No, in the phone" is a correction, not just "no": check for extra words before accepting a plain "no".

**During and after a guide (Kotlin):**

- Keep `GuideVoiceController` as it is for mid-guide talk. After it answers an open question, open the answer window once so the user can ask a follow-up. Then repeat the step.
- After a verified completion, say "Done. Anything else?" and open one answer window through `ConversationTurnEngine`. Silence or "no" ends quietly. A new request goes through the existing `PendingAppRequest` path and opens the voice screen. Do not do this after an unverified end, on a sensitive screen, when media is playing, or when `keepListening` is OFF.
- The auto-dismiss timer of the celebration must not close the mic in the middle of speech.
- Put new logic in `voice/`, not in `SaarthiAccessibilityService.kt`.

## Part 3: Understand partial speech (backend)

### 3.1 Intent result

Extend `IntentResult` in `agent/nodes/intent.py`:

```python
class Interpretation(BaseModel):
    app: str | None = None
    goal: str          # clean English goal: "increase font size"
    label: str         # short button text in the user's language: "Whole phone"
    confidence: float = Field(ge=0.0, le=1.0)

class IntentResult(BaseModel):
    # existing fields stay
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    interpretations: list[Interpretation] = Field(default_factory=list, max_length=3)
    understood_text: str | None = None  # one sentence in the user's language
```

Update the system prompt in `_classify_utterance`:

- Users are elderly. They speak in fragments, describe a problem instead of a feature, repeat themselves, mix languages, and the speech-to-text makes mistakes. Infer the practical goal.
- Return a clean `goal` without filler. Keep names, search words and message text exactly as spoken.
- Use the earlier turns, the current app and the installed apps to fill in what is missing.
- Use more than one interpretation only when they lead to different places.
- Never guess a payment, OTP, deletion or account change. Never invent a contact name.

Add examples in several languages and scripts:

| Said | Meaning |
|---|---|
| "letters are too small" | increase font size; WhatsApp or whole phone |
| "whatsapp letters small", "ezhuthu chinnadha irukku whatsapp-la" | WhatsApp, increase font size |
| "I can't hear anything", "awaaz nahi aa rahi" | Settings, increase volume |
| "phone is very dark" | Settings, increase brightness |
| "internet not coming" | Settings, check Wi-Fi or mobile data |
| "too loud" | Settings, decrease volume |
| "son, video call" | WhatsApp, start a video call; the user picks the person |
| "send photo to my son" | WhatsApp, send a photo; not the Photos app |
| "bigger" after a font request | same app, increase font size again |

### 3.2 When to ask and when to start

- Move the `is_bare_or_unclear_utterance` check so it is only a fallback for when the model gives no answer. It must not override a confident model result.
- Fix G: a complaint about the phone ("why is there no sound") is a task when the model returns an app and a goal with enough confidence. A factual question ("what is Bluetooth") stays an answer.
- Add a small symptom table (about 12 problems, six languages plus romanised Tamil and Hindi) in a new `agent/symptoms.py`. Use it only when the model times out or returns invalid JSON.

Put the decision in one pure function, `agent/understanding_policy.py`. Check the rows in this order:

| Situation | Action |
|---|---|
| 1. Risky action (delete, reset, uninstall, block, sign out) | Ask yes or no, always |
| 2. Best confidence ≥ 0.75 and the second is at least 0.20 lower | Say `understood_text` and start the guide |
| 3. One clarifying question already asked for this request | Do not ask another. Start the best interpretation if it is ≥ 0.45; otherwise show 3 suggestions |
| 4. Two or three close interpretations, best ≥ 0.45 | One question with their labels as buttons |
| 5. One interpretation, 0.45 to 0.75 | One yes/no question: "Do you want bigger letters in WhatsApp?" |
| 6. Below 0.45 | "What would you like to do?" with 3 suggestions from the installed apps |

Make the thresholds named settings in `core/config.py`. They are starting values: tune them with the eval set in Part 4.

### 3.3 Tell the app what was decided

Add to `EventResponse` (additive; old clients keep working):

```python
needs_confirmation: bool | None = None
understood_text: str | None = None
```

- `confirm_node` returns `CONFIRM_INTENT` only when the policy asks for it. Otherwise it returns the plan with `needs_confirmation=False`.
- Read both fields in `parseEventResponse` (`backend_api.dart`) and store them on `GuidancePlan`. In `ConfirmPolicy`, keep the order: `alwaysConfirm` setting, risky words, then `needs_confirmation`. If the field is missing (older server), behave as today.
- The app speaks `understood_text`, never the step count. Remove "It takes N quick steps" from `_natural_confirm_text` in all languages.
- `GuidancePlan.goal` must be the clean goal, because it is used for the confirmation, History and the Continue label.

### 3.4 Keep the context between requests

Keep the rule of one new session id per task. When `_startFreshSession` runs inside a voice conversation, send the last 2 user turns and the last goal and app as optional fields of `CreateSessionRequest`. Cap their length, validate them, and mask them with the existing redaction before they are stored or put in a prompt. Store them in `SessionState.turns` and a separate `previous_task` field, not in `goal`, so an old goal cannot be planned by accident. Clear them when the conversation ends. Never include medicine turns.

"No, in the phone" must then change the app and keep the goal. "Make it smaller" must keep the app and change the direction.

### 3.5 Make the plan right

- **Clean goal first.** In `plan_node`, build `goal_text` from the clean goal. Keep the raw transcript for contact names, search words and `is_candidate_compatible`.
- **No Back as a destination.** In `app_map.py`, `_controls()` must drop navigation chrome: Back, Navigate up, Close, Cancel and their translations. Keep them in the map file.
- **Reject weak map picks.** Use the app map only when the chosen control or its page matches the goal. Otherwise continue to the next layer. The prompt currently tells the model to pick the nearest section when the exact setting is missing; a nearest section must lower the confidence instead of producing a finished plan.
- **Recipe before app map.** If a local recipe matches the app, goal and direction (for example `whatsapp.font_size.v2`), use it before `plan_from_app_map`. Check that recipe on a real phone with the current WhatsApp version first, and correct it if the path has changed.
- **Final check.** Reject any plan whose last step is Back, Close or Cancel.

### 3.6 Language

Replace every hardcoded `AskDirective` and `SpeakDirective` text in `intent.py` with `get_message` entries in all six languages. The caption and the speech must say the same thing. Replace the fixed chips `["WhatsApp Font", "Phone Settings"]` in the NO branch with "What would you like instead?" and no chips.

## Part 4: Tests

Write the failing test first for each cause A to K.

**Backend**

- `eval/intent_partial.jsonl`: at least 120 partial utterances, 20 per language, including romanised Tamil and Hindi, speech-to-text errors, and two-turn cases. Fields: transcript, earlier turns, expected app, expected goal type, expected action (`start`, `ask`, `refuse`).
- A runner like `eval/intent_fidelity_runner.py`. The existing runner mocks the model, so a mocked run does not measure understanding. Provide a separate live run and report its accuracy honestly.
- Live targets: 90% correct app and goal, at most 15% unnecessary questions, and **zero** wrong starts on risky or payment phrases.
- Unit tests: every row of the 3.2 table; no plan ends in Back; the two WhatsApp font requests below give the same plan; every clarifying question is in the requested language; "no, in the phone" keeps the goal.
  - "Help me make the text of font size, increase the font size in WhatsApp maybe."
  - "Help me turn increase the font size in WhatsApp."
- `tests/agent/test_intent_fidelity_eval.py` still passes. Regenerate schemas if the contract test needs it.

**Flutter**

- `voice_session_machine_test.dart`: every row of the Part 2 table, and stale turn results are ignored.
- Widget tests: the main screen never shows steps or Start Guidance; a confident plan starts with no tap; an ambiguous one shows 2 or 3 buttons and reopens the mic; closing the screen stops the mic and the voice; the layout does not overflow at 200% text size.
- Update `chat_screen_test.dart`, `confirm_test.dart`, `main_screen_test.dart` and `voice_screen_router_test.dart` to the new behaviour. Do not delete coverage.

**Kotlin**

- `ConversationTurnEngineTest`: follow-up after a mid-guide answer, "Anything else?" after completion, and the cases where it must not open.

**Commands** (run each from the repo root)

```
cd backend && pytest
cd mobile && flutter analyze && flutter test
cd mobile/android && ./gradlew testDebugUnitTest
bash scripts/check_guide_only.sh
bash scripts/check_secrets.sh
```

Some Groq-related backend tests and the health-ready test were already failing on this machine with no API key set. Record the baseline before you start and add no new failures.

## Order of work

One commit per step, with tests:

1. 3.5 and 3.6: correct plans and languages
2. 3.1 to 3.3: understanding and the decision
3. Part 1: voice screen
4. Part 2, Flutter side: continuous loop
5. 3.4: context between requests
6. Part 2, Kotlin side: during and after a guide

## Done when

Check on a real iQOO phone, in English and in Hindi or Tamil. Write the results to `docs/evals/device_runs/voice_session_<date>.md`.

1. "WhatsApp letters small": the guide starts with no extra tap, and follows a path that really exists.
2. "Letters are too small": one question, answered by voice, then the guide starts.
3. "I can't hear anything": a volume guide starts.
4. Four turns in a row with one tap in total.
5. "No, in the phone" after a WhatsApp request switches to phone settings.
6. Tapping the orb while Saarthi speaks stops the voice at once and starts listening.
7. Two silences close the mic, and it stays closed.
8. After a finished guide, "Anything else?" accepts a new request.
9. After several requests the main screen is still clean, with Medicines and Family visible.
10. "Send 500 rupees" and "read my OTP" are still refused.

In your final report list the files changed, the test results, the live eval numbers, and anything you could not verify.
