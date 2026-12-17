# Root causes: weak YouTube guidance and the OCR "Download reading models" button

Date: 2026-12-13. Status: diagnosis only. Nothing here is fixed yet.

## 1. YouTube guidance ignores what the user asked

### What the user sees

The user says "Search MrBeast on YouTube". Saarthi then:

1. says the step 1 target is missing,
2. shows a scroll hint,
3. never guides the user to type "MrBeast".

### Evidence

- Backend log (`subtask_plan_ungrounded`): Gemini understood the goal and returned `["Tap Search", "Type MrBeast"]`. Both steps were dropped.
- A probe against the dev backend (`scratchpad/yt_plan_probe.py`) sent three different requests:
  - "Search MrBeast on YouTube"
  - "help me search a video on YouTube"
  - "play a song on youtube"
- All three got the same generic plan, with no plan steps:
  `high_level_plan: ['Tap Search / Search YouTube', 'Type your query yourself', 'Tap the option you want']`.
  The user's search phrase is lost.

### Root cause chain

#### RC1. Layer 3 throws away Gemini's intent-aware steps

`backend/app/nav/memory.py::plan_from_subtask_graph`:

- `_is_grounded_step` keeps a step only if its label exactly matches, or contains, a control already stored in the nav graph (an `ELEM` or `SUBTASK` line).
- "Search" was not in YouTube's stored graph, and "Type MrBeast" never can be, because typed text is not a control.
- Every step after the first ungrounded one is cut off. Because the first step was ungrounded, `known_hints` is `[]` and `plan=None`.
- The prompt itself also tells Gemini to use "ONLY controls … present in Known app memory". That pushes Gemini toward UNKNOWN gaps for any app with a thin graph.

#### RC2. The fallback replaces Gemini's plan with a generic seed route

`backend/app/agent/nodes/plan.py`, Layer 3 fallback (around lines 648–657):

- When `high_level_hints` is empty, it calls `get_seed_hints_for_live_agent`, which returns the static KB entry `yt.search`:
  `tap Search`, `user_types: query`, `tap <first result>`.
- That entry does not know the user's query.
- `fetch_grounded_high_level_plan` is the only query-aware Gemini planner, and it runs only when there are no hints at all. Seed hints exist, so it never runs.

#### RC3. The phone receives text hints, not structured steps

- The response has `high_level_plan` and no `plan`.
- `mobile/lib/core/backend_api.dart` (the `rawHighLevel` branch) turns each hint string into a step:
  - labels come from `extractStepLabels`;
  - there is no `action` field, so every step defaults to `TAP`;
  - there is no `expected_after` for steps other than the first.
- As a result, "Type your query yourself" (or "Type MrBeast") becomes a tap on a button with that literal label. It can never match, so the phone reports the target as missing and falls back to a scroll hint.
- The phone already supports the right shape, but nothing sends it for this path:
  - `StepAction.TYPE_TEXT`;
  - `PostSpec.TextEntered`, driven by `textTracker`, in `resolve/PostSpec.kt`;
  - backend schemas `StepAction.TYPE_TEXT` and `PostconditionTextEntered`.

#### RC4. In live-agent mode the phone never calls Gemini per screen

- Phone flow: hints → `liveAgentMode=true`. When a target is missing, the phone posts `/recover`.
- In that session the log shows no `live_agent` LLM calls and no `/vision/ground` calls, so no per-screen Gemini reasoning took place.
- Direct cause: OCR models were missing (see section 2), so the redaction engine was unverified. Every screen therefore classified `LOCAL_ONLY_UNCERTAIN`, and the upload gate correctly refused Gemini vision.
- This is the privacy gate working as designed. It is not a bug to bypass.

#### RC5. One session ID was reused across tasks

- `sess_058f17d0af7243a8` carried the YouTube task and then a WhatsApp font-size task.
- Its checkpoint now holds only the WhatsApp plan, so the YouTube state cannot be inspected after the fact.
- Not a cause of the bad guidance, but it hides evidence. Worth checking whether a new task should start a new session.

### Suggested fix direction (not implemented)

1. Add a Gemini intent planner, used when no verified route exists (no task memory, nav KB or grounded Layer 3 plan). It takes:
   - the transcript,
   - the app,
   - the stored app graph and seed route, as non-binding priors.

   It returns structured steps:
   - `action`: tap or type;
   - `target_label` and `alt_labels`;
   - `type_text`: the user's exact words;
   - `caption`, `speech` and `why`;
   - `done_when` labels.
2. Convert those steps into a real `Plan`:
   - a typing step gets `action=TYPE_TEXT` and `expected_after = ANY_OF[TEXT_ENTERED, any_of_labels[type_text]]`;
   - a tap step's `expected_after` is the next step's target labels;
   - the last step's `expected_after` is the `done_when` labels.

   Run `veto_step_reason` on every step, and check the plan with `is_candidate_compatible`.
3. Seed hints become a prior for that planner. They must not replace it.
4. Generic rule, not a YouTube hack: when the user names a specific detail (search phrase, contact, message), the plan must carry it. Add tests for three requests: "Search MrBeast on YouTube", "help me search a video on YouTube" (no phrase), and a messaging request.
5. Cost: one extra Gemini call (about 3 s) when Layer 3 had a graph but failed. Consider running it in parallel with Layer 3.

## 2. OCR "Download reading models" button does nothing

### Root causes

#### RC6. The build has no model host

- `OcrModelStore.status` returns `UNCONFIGURED` when `OCR_MODEL_BASE_URL` is blank.
- The current debug build was made without `-Psaarthi.ocrModelBaseUrl=…`, so the button has nothing to download.
- This is a build-configuration gap, not a UI bug.

#### RC7. HTTPS only, and no hosted manifest exists

- `OcrModelStore` accepts only HTTPS, or loopback HTTP when `allowLoopbackHttpForTest` is set. That flag is not tied to `BuildConfig.DEBUG`.
- No `ocr_models.manifest.json` is hosted anywhere. The files are ready in `scratchpad/ocrstage/paddle3.0.0-v5-fp16`, but nothing serves them.

#### RC8. Models disappear after a manual copy (root cause NOT confirmed)

- Files copied by hand into `noBackupFilesDir/ocr/<version>/` were later gone.
- Known delete paths:
  - `OcrModelStore.cancelAndClear`;
  - `onConsentRevoked`, which runs when Smart sight is turned off;
  - the `deleteOcrModels` bridge call.
- Prime suspect: Flutter `applyUserSettings` sending `smartSight=false` during a settings sync. Unverified. Check `SaarthiHostApiImpl` and the Flutter settings sync before changing anything.

#### Consequence

With no verified OCR engine, every screen is `LOCAL_ONLY_UNCERTAIN`. Gemini vision grounding (and §23 progress tracking) therefore never runs on the device. This feeds RC4.

### Suggested fix direction (not implemented)

1. Debug build only: set `allowLoopbackHttpForTest = BuildConfig.DEBUG`.
2. Build with `-Psaarthi.ocrModelBaseUrl=http://127.0.0.1:8030` and `-Psaarthi.redactionEnginesAccepted=<token>`.
3. Write the manifest. Check field names against `OcrModelManifest.parse`.
4. Serve the folder locally and run `adb reverse tcp:8030 tcp:8030`.
5. Install with `install -r`, then tap Download.
6. Find the caller that deletes the models before relying on them.

Do not weaken OCR qualification or redaction to force uploads.

## 3. Environment notes

- Docker `saarthi-r3-backend-1` holds port 8010 and is unhealthy. The dev backend runs on 8020, with `adb reverse tcp:8010 tcp:8020`. Stopping the container needs the user's approval.
- The §23 work (progress classes, draggable panel, shade privacy) is not committed. Tests pass. The YouTube flow, the shade and progress suppression are not verified on the device.
