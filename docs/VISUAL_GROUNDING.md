# Visual grounding (Gemini 4 Hydrogen)

Status: implemented and validated offline. Live Gemini provider calls: **passed on synthetic
screenshots only** (sections 9.2 and 9.3). Device acceptance: **PENDING** (needs approval).
Production uploads: **OFF** until the privacy and security acceptance tests pass on a device
(section 10) and an exact redaction engine token is registered on both sides (section 7.1).
Decision records: `docs/decisions.md` D13 (grounding), D14 (selective cloud vision),
D15 (Gemini as the primary target locator) and D16 (state-aware guidance). Privacy:
`docs/PRIVACY.md`.

**Gemini 4 Hydrogen is Saarthi's primary visual analyser and target locator.** On every
eligible step screen it analyses the whole redacted screenshot and returns the target's
name, type, description, normalized box and confidence. The accessibility tree, on-device
OCR and the local detector supply independent evidence. `GroundingFusion` and
`PerceptionCoordinator.reconcile` combine the sources, and the validators check the result
before any highlight is drawn.

Saarthi stays guide-only. A Gemini box is a perception proposal that can move a
highlight. It never taps, never types and never skips verification.

## 1. Flow

```
voice instruction -> intent and plan -> guided step
new step screen settles (renderOverlay -> maybeRunPrimaryVisualAnalysis, once per step and screen)
AccessibilityService frame (screenshot of the app window)
  -> PerceptionCoordinator(cloudPrimary = true)
       L1 accessibility and L2 local visual give independent evidence (neither is required)
       Gemini stage ALWAYS runs: CloudGroundingSelector (fallback: CloudVisionSelector /vision/select)
       reconcile(local, gemini)
  -> SensitiveScreenDetector / guidance hold (unchanged: deny-listed apps halt guidance)
  -> on-device OCR of the same frame (PP-OCRv5, used only if its exact identity is registered)
  -> ScreenRiskClassifier -> ALLOW_CLOUD | ALLOW_AFTER_REDACTION | BLOCK_CLOUD | LOCAL_ONLY_UNCERTAIN
  -> CloudVisionGate.preCheck (consent, secure window, sensitive screen, screen policy)
  -> ScreenshotRedactor v2 (solid fill of real pixels, read back, fail-closed)
  -> CloudVisionGate.finalCheck (mode matches policy, regions present, live screen
       re-captured and unchanged, consent re-read)
  -> POST /v1/sessions/{id}/vision/ground          (backend only holds the key)
       policy.request_refusal (switch, consent, screen policy, context, engine token,
       provenance) -> consent_outdated -> provider -> image check
       -> redaction_verify (sha256, observation, decoded pixels) -> dedupe cache
       -> budget.reserve -> Gemini (real JPEG bytes, image/jpeg) -> analyzer (strict schema)
       -> state gate (desired vs observed state, evidence, outcome)
  -> stale-reply check (ObservationId and image SHA-256)
  -> box 0..1000 -> crop px -> display px
  -> GroundingFusion.decide (prefer device geometry)
  -> VisualStateGate (Gemini state vs accessibility `checked` of the same control)
       already satisfied -> CompletionGate(VISUAL_STATE) -> "already on" / done, no tap
       gesture or question -> spoken once, no box
       conflict or unknown state on a switch -> nothing highlighted
  -> GuidanceVisualPolicy / CandidateValidator / TargetGeometryValidator
  -> existing overlay highlight, the user acts, a fresh observation is analysed again
```

The same capture also runs from the escalation ladder's VISION rung when a target goes
missing. A screen is analysed again only when it changes (step, screen, scroll, layout,
rotation or window). The per-step cap of 3 cloud calls still applies.

If Gemini is unavailable, the phone falls back to Groq candidate selection
(`/vision/select`). The fallback uses the same redacted image and the same
screen policy, and the server runs the same checks. Fallback reasons:
`provider_not_configured`, `model_unavailable`, `sdk_missing`,
`consent_outdated`, `timeout`, `provider_unavailable`, `rate_limited`,
`provider_http_error`, `network_error`. A privacy refusal never falls back. If
neither provider answers, the local answer stands unchanged: Saarthi never invents a
Gemini result, and local guidance is never blocked.

## 2. Files

Backend `backend/app/vision/`:

| File | Role |
|------|------|
| `gemini/schemas.py` | Request, model response and API response schemas. `extra=forbid`. |
| `gemini/prompts.py` | Grounding and research prompts. UI text is wrapped as untrusted data. |
| `gemini/client.py` | `GeminiHydrogenProvider` (google-genai SDK), mock provider, error mapping. |
| `gemini/analyzer.py` | Parses model JSON into a `GroundResponse`. Rejects bad boxes. |
| `gemini/coordinates.py` | Box validation, 0..1000 to pixel mapping, IoU. |
| `gemini/service.py` | Orchestration: privacy gate, cache, budget, latency, cost. |
| `schemas.py` | `RedactionAttestation` (v2 provenance), `ScreenPolicy`. |
| `policy.py` | Request policy: screen policy, context screening, engine token, provenance. |
| `redaction_verify.py` | Binds provenance to the image bytes and checks the fills in decoded pixels. |

Routes: `backend/app/api/v1/vision.py`. Settings: `backend/app/core/config.py`.

Android `mobile/android/app/src/main/kotlin/ai/saarthi/`:

| File | Role |
|------|------|
| `perception/privacy/ScreenRiskClassifier.kt` | Per-screen decision and the redaction plan. |
| `perception/privacy/SensitiveTerms.kt` | Credential, payment and ID terms (English and Indic). |
| `perception/privacy/PrivateValueDetector.kt` | Private values: numbers, emails, UPI ids, amounts, PAN, IFSC. |
| `perception/privacy/RedactionEngineIdentity.kt` | Engine token and the build-time registry. |
| `perception/privacy/ProvenanceJson.kt` | Wire JSON for `redaction` and `screen_policy`. |
| `perception/ScreenshotRedactor.kt` | v2: solid fill, read-back, exact regions, crop rectangle. |
| `perception/CloudVisionGate.kt` | Pre-check and final check, including the live-screen re-check. |
| `perception/CloudGroundingSelector.kt` | L3 stage, wire protocol, fallback to select. |
| `perception/GroundingFusion.kt` | Coordinate mapping and the fusion rules below. |
| `perception/PerceptionCandidate.kt` | `EvidenceSource.CLOUD_GROUNDING` and its invariants. |
| `perception/GuidanceVisualPolicy.kt` | Model-only confidence floor (0.8). |
| `perception/ocr/PpOcrV5Engine.kt` | `identity` of the installed model set; `verifiedForRedaction`. |
| `net/VisionSelectHttpTransport.kt` | `VisionGroundHttpTransport`, shared JPEG encoder; repaints fills after marks. |

Flutter: `mobile/lib/core/cloud_vision_consent.dart` (disclosure version `2026-12-13`).
Flutter holds no API key and no part of the policy.

## 3. API

`POST /v1/sessions/{session_id}/vision/ground`

Request (selected fields): `observation_id`, `task_key`, `task` (max 200),
`step_goal`, `language` (en/ta/hi/kn/te/ml), `app_package`, `completed_steps`
(max 12), `candidates` (max 40, unique ids and marks), `image_jpeg_base64`,
`image_width`, `image_height`, `redaction` attestation, `screen_policy`,
`sensitive_screen`, `secure_window`. `candidates` may be empty: the image is the whole
redacted screen. `/vision/select` carries the same `redaction` and `screen_policy`.

Response `status`: `target_found`, `target_not_found`, `ambiguous`,
`unsafe_screen`, `analysis_failed`, `refused`. A target carries `name`,
`element_type`, `box_2d` in `normalized_0_1000`, `box_px_in_image`,
`confidence` and an optional `candidate_id`. `alternatives` lists up to 3 other named
targets, each validated like the target: the candidates for `ambiguous`, or runners-up
with `target_found`. `image_sha256` echoes the SHA-256 of the analysed image (null when
no image was analysed). `requires_verification` is always true. Also `instruction`,
`expected_next_state`, `task_complete`, `needs_research`, `latency_ms`, `cached`, `model`.

State fields (D16, section 5.2): `understood_goal`, `desired_state` (`ON`, `OFF`, `NONE`),
`next_action` (`TAP`, `SWIPE_DOWN_FROM_TOP`, `SWIPE_UP`, `SWIPE_LEFT`, `SWIPE_RIGHT`,
`SCROLL_DOWN`, `SCROLL_UP`, `GO_BACK`, `GO_HOME`, `TYPE_TEXT`, `NONE`), `state_assessment`
(`subject`, `target_holds_state`, `observed_state`, `state_confidence`, `evidence`), `outcome`
(`ALREADY_SATISFIED`, `ACTION_REQUIRED`, `NEEDS_CLARIFICATION`, `BLOCKED`,
`VERIFIED_COMPLETE`; null when the model was never reached), `requires_user_action` and
`state_target` (the control whose state was read when no tap is asked for; never a tap target).

Example (flashlight already on):

```json
{"status": "target_not_found", "reason": "already_satisfied", "observation_id": "…",
 "understood_goal": "Turn on the phone's flashlight", "desired_state": "ON", "next_action": "NONE",
 "state_assessment": {"subject": "Flashlight", "target_holds_state": true, "observed_state": "ON",
   "state_confidence": 0.99, "evidence": ["tile is highlighted in blue", "status text says On"]},
 "outcome": "ALREADY_SATISFIED", "requires_user_action": false, "task_complete": true,
 "instruction": "Your flashlight is already turned on.", "target": null, "state_target": null}
```

Example target:

```json
{"name": "Wi-Fi icon", "element_type": "icon_button", "description": "Wi-Fi settings shortcut",
 "bounding_box": {"y_min": 120, "x_min": 340, "y_max": 210, "x_max": 430},
 "coordinate_space": "normalized_0_1000", "box_px_in_image": {"left": 122, "top": 92, "right": 155, "bottom": 162},
 "confidence": 0.96, "candidate_id": null}
```

`POST /v1/sessions/{session_id}/vision/research`: text-only Google Search
grounding. Off unless `GEMINI_SEARCH_ENABLED=true`. It never receives the
screenshot, because the Hydrogen docs say grounding is not supported for
multimodal prompts. Returns `hint`, up to 5 http(s) `sources`, `search_queries`.
Cloud research stays disabled unless separately authorised.

## 4. Coordinates

1. Model returns `box_2d = [y_min, x_min, y_max, x_max]`, integers 0..1000.
2. Backend rejects: out of range, misordered, side under 6 units, area over 60 %.
3. Backend adds `box_px_in_image` (floor/ceil outward, clamped to the image).
4. Phone maps normalized to crop px, then crop px to display px with the
   redactor's `cropDisplayPx` rectangle. That rectangle already holds scale,
   crop offset and insets.
5. Rotation, scroll or window change between capture and reply changes the
   `ObservationId`. The reply is then dropped as `stale_reply`.
6. The reply must echo the SHA-256 of the exact JPEG the phone sent. Any other hash, or
   none, is dropped as `stale_reply_image`. A request whose observation differs from the
   analysed frame never leaves the phone (`stale_observation`).
7. The uploaded image is the whole frame, so the crop rectangle is the full display.

## 5. Fusion rules (`GroundingFusion.decide`)

Device geometry wins whenever it exists.

| Rule | Condition | Result |
|------|-----------|--------|
| `off_screen` | Mapped box outside the display | Reject |
| `id_and_box_agree` | Model id matches a candidate and IoU >= 0.3 | Device candidate |
| `provider_conflict` | Model id and box point at different elements | Reject |
| `box_matches_device` | No id, best IoU >= 0.5 | Device candidate |
| `clickable_host` | Box 85 % inside a clickable host up to 25x its area | Host candidate |
| `unclear_overlap` | Best IoU between 0.1 and 0.5 | Reject |
| `model_only_low_confidence` | No device match, confidence < 0.8 | Reject |
| `model_only_too_large` | No device match, box > 15 % of screen | Reject |
| `model_only` / `model_only_with_ocr` | Otherwise | `CLOUD_GROUNDING` candidate |

A model-only candidate has no label and local confidence 0. It is highlight-only.

`ambiguous` replies: each alternative is fused. If every surviving alternative lands on
the same device control, that control is used (`alternatives_agree`). Otherwise nothing is
highlighted. A model-only alternative never breaks a tie.

### 5.1 Reconciling Gemini with local evidence (`PerceptionCoordinator.reconcile`)

| Local answer | Gemini answer | Result |
|--------------|---------------|--------|
| any | none, failed, declined or not found | Local answer unchanged |
| not resolved | resolved | Gemini answer (already fused with device evidence) |
| resolved | same control (same id or IoU >= 0.5) | Local answer, device geometry kept, `cloud_confirmed` |
| accessibility match | different control | Accessibility kept, `cloud_disagrees` (counted) |
| on-device OCR or detector guess | different control | Gemini answer, `<rule>_over_local` |

Accessibility geometry is never overwritten by model coordinates. A valid Gemini-only
target is kept whenever no device evidence contradicts it.

### 5.2 State-aware guidance (D16)

Gemini states the goal (`understood_goal`), the state the user wants (`desired_state`) and
the state it sees (`state_assessment`), then picks an `outcome` and a `next_action`. The
prompt tells it that "turn on my flashlight" means the torch, not the Camera app, that colour
alone is not proof, and never to ask for a tap on a switch already in the wanted state.

Server gate (`app/vision/gemini/analyzer.py`), in order:

| Rule | Condition | Result |
|------|-----------|--------|
| reading | confidence < `VISION_STATE_MIN_CONFIDENCE` (0.8) or no evidence | `observed_state` becomes `UNKNOWN` |
| `model_blocked` | outcome BLOCKED | no target |
| `already_satisfied` / `task_complete` | done claimed, ON/OFF goal seen in the wanted state with evidence (other goals: confident and evidenced) | `task_complete`, no target, optional `state_target` |
| `state_unverified` | done claimed without that proof | NEEDS_CLARIFICATION, state UNKNOWN, not complete |
| `needs_clarification` | outcome NEEDS_CLARIFICATION | question in `instruction`, no target |
| `gesture_required` | `next_action` is a gesture | no box, even if the model sent one |
| `state_conflict` | tap on the control that holds the state, wanted state already seen | no target, state UNKNOWN |
| `control_unavailable` | that control is DISABLED or UNAVAILABLE | BLOCKED |
| `target_found` | otherwise | ACTION_REQUIRED, TAP |

Phone gate (`VisualStateGate`, inside `CloudGroundingSelector` after fusion):

| Case | Result |
|------|--------|
| Gemini ON/OFF and accessibility `checked` of the same control disagree | `state_conflict`: nothing highlighted, nothing completed |
| Done claim for an ON/OFF goal, Gemini saw it, accessibility agrees or has no `checked` | `Satisfied`: completion through `CompletionGate.Source.VISUAL_STATE`; the recipe goal post can veto |
| Done claim for a page or size goal | Gemini's sentence is spoken; completion stays with the local verifier |
| Tap on the stateful control, device or Gemini says it is already in the wanted state | `tap_would_reverse_state`: no highlight |
| Tap on the stateful control, neither source can read the state | `state_unknown`: no highlight |
| Gesture, question, greyed-out control | Gemini's sentence is spoken once, only when nothing local is highlighted |

The service applies a decision only while the analysed screen is still showing
(`FreshnessPolicy.compare`); any change means a new observation and a new analysis. A tap is
never assumed to succeed: completion after an action needs a fresh screenshot that shows the
wanted state (`VERIFIED_COMPLETE`) or the existing local verifiers.

### 5.3 Progress-aware guidance (D18)

A new screen is evidence about progress, not a failure. Each `/vision/ground` request may carry:
- `last_instruction`;
- `last_target`;
- `user_acted`;
- `success_criteria`.

Gemini returns `progress`, and `goal_evidence` when the goal is reached. Prompt version: `ground-2026-12-13.3`. It is echoed as `prompt_version` and is part of the cache key.

| `progress` | Server check | Phone behaviour |
|---|---|---|
| `GOAL_ACHIEVED` | Proven completion only. Goals that are not a switch need ≥ 2 distinct signs | Completes through `CompletionGate` (refused if a local goal post disagrees); celebrates "done" when the user just acted |
| `ACTION_IN_PROGRESS` | Kept on action replies | Silent; the next analysis waits 2.5 s; idle nag held |
| `EXPECTED_PROGRESS`, `ALTERNATE_VALID_ROUTE`, `SAME_STEP`, `NEEDS_GUIDANCE` | Kept on action replies; downgraded from `GOAL_ACHIEVED` next to a tap | Local wrong-screen and "can't find it" recovery suppressed; Gemini's target or words drive the step |
| `NEEDS_CLARIFICATION` | From the clarification, blocked and unproven-done outcomes | Question spoken; local recovery suppressed |
| `BLOCKED_BY_PRIVACY` | The whole reply becomes `unsafe_screen` | Local guidance only |
| `RECOVERABLE_ERROR` | Any `analysis_failed` | Local guidance (or the D17 retry/stop line) |

Other rules:
- A target with `actionable=false` (a status-bar icon or a label) is never a tap.
- A question about the screen uses `next_action=EXPLAIN`: an answer in words, never complete.
- A missing search phrase or recipient is asked for first.

The policy is in `ProgressPolicy.kt` (pure) and `VisualStateGate.kt`. Readings apply only to the same screen key and step, for at most 60 s.

## 6. Selective cloud vision policy

The decision is made for the **current screen**, not for the app package. A
banking dashboard can be analysed after its balances are filled. A Settings
screen with a PIN pad cannot be analysed at all.

### 6.1 Decisions

| Decision | Meaning | Upload |
|----------|---------|--------|
| `ALLOW_CLOUD` | No private value found. Non-label text is still filled. | Redacted crop |
| `ALLOW_AFTER_REDACTION` | Private values found and filled on real pixels. | Redacted crop with fill regions |
| `BLOCK_CLOUD` | Credential, verification or payment-authorisation screen. | Nothing |
| `LOCAL_ONLY_UNCERTAIN` | The phone cannot tell. | Nothing |

### 6.2 Rules (`ScreenRiskClassifier`, policy `2026-12-13`)

Rules run in this order. The first block wins.

**BLOCK_CLOUD**

1. `secure_window`: the window sets `FLAG_SECURE`.
2. `password_field`: any accessibility node reports `isPassword`.
3. An editable whose own text, hint or view id names a category:
   `password_field`, `otp_entry`, `pin_entry`, `card_security_entry` (CVV/CVC),
   `payment_card_entry`, `gov_id_entry` (Aadhaar, PAN entry), `auth_entry`,
   `payment_authorisation`.
4. `sensitive_input`: an editable matches an extra keyword from the server safety
   config (`SafetyConfigCache.sensitiveKeywords`, minus the bare word "pin").
5. `otp_entry`: four or more narrow, similar editables in one row (OTP boxes).
6. A short text (at most 40 characters and 6 words, not a chat message body)
   names a category, **and** the screen has an entry affordance. An entry
   affordance is a non-generic editable, OTP boxes, a digit keypad (at least 9
   distinct single digits), or no accessibility tree. Search, URL, compose,
   message and chat inputs are generic, so a browser with a "Sign in" link and a
   URL bar is not blocked. `auth_entry` ("Sign in", "Log in") blocks only with an
   entry editable or no tree.
7. `payment_authorisation`: an actionable node says "Pay", "Pay ₹500", "Confirm
   payment" or a similar pay action. "Pin chat" and "PIN code" (an address
   field) are ignored.

Terms exist in English, Tamil, Hindi, Kannada, Telugu and Malayalam.

**LOCAL_ONLY_UNCERTAIN**

- `ocr_unavailable`, `ocr_failed`, `ocr_stale`: no OCR, failed OCR, an
  unregistered engine, or OCR of a different frame.
- `no_screen_evidence`: no nodes and no OCR lines.
- `unclassified_input_in_financial_app`: the package is on the financial list
  and an editable has no recognisable purpose.

**ALLOW (with a redaction plan)**

- An OCR line with a private value is filled (`private_values_redacted`).
  `PrivateValueDetector` finds runs of 4 or more digits, emails, UPI ids, masked
  numbers, amounts, PAN, IFSC and value labels.
- A short label of an actionable node (button, tab, switch, link, …) is kept so
  the model can read the UI.
- Every other text line is filled (`content_text_redacted`). The bounds of every
  editable are filled (`editable_content_redacted`).
- Decision: `ALLOW_AFTER_REDACTION` if any private line was found, else
  `ALLOW_CLOUD`.

`SensitiveScreenDetector` and the guidance hold are unchanged. Guidance still
halts in deny-listed packages (GPay, PhonePe, bank apps), so cloud vision never
runs there today.

### 6.3 Redaction contract (phone)

`ScreenshotRedactor` version `2`, mode `private_values`:

1. The plan's OCR boxes and protected boxes are mapped to the crop and filled
   with solid black (`0xFF000000`). Private values are never only pixelated.
2. Every filled pixel is read back. One wrong pixel blocks the upload
   (`REDACTION_NOT_VERIFIED`).
3. The crop is downscaled to at most 768 px on the long edge (nearest
   neighbour). Regions are mapped exactly to output pixels and read back again.
4. More than 256 regions blocks (`TOO_MANY_REGIONS`). A plan from another frame
   blocks (`PLAN_STALE`). An engine without an identity blocks
   (`NO_ENGINE_IDENTITY`).
5. Numbered marks are drawn after redaction. The transport then repaints every
   region black, so a mark can never cover a fill.
6. The original screenshot is never uploaded. There is no fallback to it.

### 6.4 Provenance contract (wire)

`redaction`:

| Field | Meaning |
|-------|---------|
| `engine_id`, `engine_version`, `model_sha256` | Identity of the OCR engine and its installed model set. |
| `verified` | The engine is on the phone's build-time registry. |
| `redactor_version` | `2`. |
| `mode` | `private_values` (must match the screen plan). |
| `regions` | Filled rectangles `[l, t, r, b]` in output pixels (max 256). |
| `ocr_lines_redacted`, `uncovered_text_ratio` | Coverage counts. |
| `image_sha256` | SHA-256 of the exact JPEG bytes sent. |
| `observation_id` | The frame the plan and the image came from. |

`screen_policy`: `policy_version`, `decision`, `reasons` (lower case),
`private_value_lines`, `content_lines`, `kept_label_lines`.

Engine token: `<engine_id>@<engine_version>#<model_sha256>`. For PP-OCRv5:

- `engine_id` is `ppocrv5-ncnn-mobile`.
- `engine_version` is the name of the active model directory under
  `no_backup/ocr/` in the app's data folder.
- `model_sha256` is SHA-256 over the files in that directory, sorted by name.
  For each file it hashes the name (UTF-8), a zero byte, the contents, and a
  zero byte.

### 6.5 Server checks

`policy.request_refusal`, in order:

1. Master switch (`VISION_CLOUD_ENABLED`) and consent.
2. Legacy client flags (`sensitive_screen`, `secure_window`).
3. Screen policy. It is refused if it is missing, has an unknown version,
   reports `screen_blocked` or `screen_uncertain`, or is
   `screen_policy_inconsistent`. Inconsistent means: a reason outside the allow
   set, a decision that disagrees with the private-line count, or
   `ALLOW_AFTER_REDACTION` without `private_values_redacted`.
4. Candidate count.
5. Context screening (`screen_sensitive_context`): candidate labels and the step
   goal are checked for OTP, password, PIN, CVV and pay terms. The user's own
   task wording is not screened.
6. Redaction: missing, unverified, provenance missing, engine token not on the
   allowlist, redactor version, uncovered ratio, observation mismatch, mode
   mismatch, regions missing.

Then `redaction_verify.binding_refusal`:

- The SHA-256 must match the bytes.
- Every region must lie inside the image.
- Pillow decodes the JPEG. Each region, inset by 2 px, must be at least 98 %
  dark (luminance ≤ 40).
- A region too thin to check is refused (`redaction_unverifiable`).

The server never trusts a client "safe" or "redacted" flag on its own. Circle-ask
images carry no screen policy and are always refused.

## 7. Configuration

Root `.env` (Git-ignored). Placeholders are in `.env.example`.

| Variable | Default | Note |
|----------|---------|------|
| `GEMINI_API_KEY` | empty | Empty: grounding returns `provider_not_configured`, phone falls back. |
| `GEMINI_MODEL` | `gemini-4-hydrogen` | No silent substitution. |
| `GEMINI_USE_ENTERPRISE` | `false` | `true` uses Vertex (`GEMINI_PROJECT`, `GEMINI_LOCATION`). |
| `GEMINI_THINKING_LEVEL` | `LOW` | LOW or MEDIUM. Others fall back to LOW. |
| `GEMINI_SEARCH_ENABLED` | `false` | Enables `/vision/research`. |
| `GEMINI_TIMEOUT_SECONDS` | `12.0` | Whole-call deadline, retries included. The phone waits up to 16 s for vision calls. |
| `GEMINI_TRANSIENT_RETRIES` | `1` | 429/5xx/timeout only. |
| `VISION_CLOUD_ENABLED` | `false` | Master switch. |
| `VISION_REDACTION_ENGINES_ALLOWED` | empty | Exact engine tokens. A bare engine id is not accepted. Empty refuses every upload. |
| `VISION_REDACTOR_VERSIONS_ALLOWED` | `2` | Redactor versions accepted. |
| `VISION_SCREEN_POLICY_VERSIONS_ALLOWED` | `2026-12-13` | Classifier versions accepted. |
| `VISION_REDACTION_DARK_MAX` | `40` | Luminance that counts as filled. |
| `VISION_REDACTION_DARK_RATIO` | `0.98` | Share of a region that must be filled. |
| `VISION_STATE_MIN_CONFIDENCE` | `0.8` | A state reading counts only at or above this, with evidence. |
| `VISION_GROUND_CACHE_SECONDS` | `20` | Reuse window for a retry of the SAME observation. `0` disables the cache. |

Docker Compose passes all of them to the backend service. Pillow (`>=10.3`) is
a new backend dependency (pyproject, Dockerfile, CI).

### 7.1 Registering a redaction engine

Do this only after the device acceptance tests in section 10 pass, and only with
the owner's approval.

1. On a debug build of the test device, copy the active model directory:
   `adb exec-out run-as ai.saarthi tar c no_backup/ocr > ocr.tar`.
2. Compute the token as in section 6.4.
3. Build the phone with the same token:
   `gradlew :app:assembleDebug -Psaarthi.redactionEnginesAccepted=<token>`.
   Separate several tokens with commas. The default is empty: no engine is
   verified.
4. Set the same token in `VISION_REDACTION_ENGINES_ALLOWED` on the server.
5. A new model download changes the token. The old token then stops working on
   both sides until the new one is registered.

### 7.2 Why no screenshot reaches Gemini today, and the controlled development test

Root cause (configuration, by design; not a code defect): every gate is closed on purpose.

| Blocker | Where | Effect |
|---------|-------|--------|
| `VISION_CLOUD_ENABLED=false` | root `.env` | `serverEnabled` is false on the phone, so `buildCloudStage` returns null and the server refuses with `cloud_vision_disabled`. |
| Phone engine registry empty (`saarthi.redactionEnginesAccepted` unset) | Gradle build | `PpOcrV5Engine.verifiedForRedaction=false`, so the service passes `ocrEngine=null`. `ScreenRiskClassifier` returns `LOCAL_ONLY_UNCERTAIN` (`ocr_unavailable`) for every screen and `CloudVisionGate.preCheck` denies. |
| `VISION_REDACTION_ENGINES_ALLOWED` empty | root `.env` | The server refuses every upload (`redaction_engine_not_allowed`). |
| Cloud Vision consent OFF, or given before `2026-12-13` | phone | No request leaves the phone. |

Once the gates are open, the image path is verified end to end in code and tests: the
redacted JPEG is base64 in `image_jpeg_base64`, the server decodes and checks it
(`policy.check_image`, `redaction_verify`), and `GeminiHydrogenProvider.ground` sends the exact
bytes as `Part.from_bytes(mime_type="image/jpeg")` to `GEMINI_MODEL`. A call without JPEG bytes
raises `image_missing` before the SDK is touched (`client.require_jpeg`).

Controlled development test (debug build, one test phone, owner approval, never production):

```dotenv
# root .env on the development backend only
GEMINI_API_KEY=<paid key>            # backend only; never in the APK or Flutter
GEMINI_MODEL=gemini-4-hydrogen
GEMINI_USE_ENTERPRISE=false
GEMINI_THINKING_LEVEL=LOW
GEMINI_TIMEOUT_SECONDS=12
VISION_CLOUD_ENABLED=true            # development backend only
VISION_REDACTION_ENGINES_ALLOWED=<exact token from section 7.1>
VISION_REDACTOR_VERSIONS_ALLOWED=2
VISION_SCREEN_POLICY_VERSIONS_ALLOWED=2026-12-13
VISION_STATE_MIN_CONFIDENCE=0.8
VISION_GROUND_MIN_DISCLOSURE_VERSION=2026-12-13
```

Then: build the debug APK with `-Psaarthi.redactionEnginesAccepted=<same token>`, turn on
Smart sight (OCR models downloaded) and Cloud Vision consent on the phone, and run the rows of
section 10. The OCR qualification and the redaction checks are not relaxed for this test.

## 8. Privacy summary

- Cloud Vision consent is OFF by default and separate from Smart Sight.
- The disclosure names Google (Gemini 4 Hydrogen) and Groq. Consent given to an
  older disclosure loads as OFF on the phone. The server refuses ground and
  research with `consent_outdated` below `VISION_GROUND_MIN_DISCLOSURE_VERSION`.
- Only redacted crops leave the phone. Password, PIN, OTP, card security code,
  login and payment-authorisation screens send nothing.
- **Live uploads stay blocked in production builds today.** The phone registry
  and the server allowlist are both empty, and `VISION_CLOUD_ENABLED=false`.
- The API key lives only in the backend environment. It never reaches Flutter,
  Kotlin, MethodChannels or the APK. No key, screenshot or screen text is logged.

## 9. Offline validation results (2026-12-13)

| Suite | Result |
|-------|--------|
| Backend vision tests | 130 passed (88 before, plus 42 in `test_selective_policy.py`) |
| Backend full suite | 955 passed, 2 failed (pre-existing on HEAD: a real Groq key in local `.env`) |
| ruff check / format on `app/vision` and `tests/vision`; mypy `--strict` on `app/vision` | clean |
| Android unit tests (full) | 848 tests, 135 suites, 0 failures, 1 skipped |
| Android `SelectiveCloudVisionTest` | 23 passed |

After D15 (Gemini primary):

| Suite | Result |
|-------|--------|
| Backend vision tests | 136 passed (6 new in `test_gemini_primary.py`) |
| Backend full suite | 961 passed, 2 failed (same pre-existing `.env` Groq-key failures) |
| ruff, mypy `--strict` on `app/vision` | clean |
| Android unit tests (full) | 862 tests, 136 suites, 0 failures, 1 skipped |
| Android `GeminiPrimaryTest` | 14 passed |

`GeminiPrimaryTest` proves, with a mocked transport and synthetic frames:
- Gemini runs when L1 resolves, and when L2 resolves.
- It locates an unlabelled icon on a whole frame with no device candidate.
- It returns a name, a description and a box.
- Alternatives are resolved or kept ambiguous correctly.
- Bad boxes are refused.
- Stale observations and foreign images are dropped.
- A timeout keeps the local answer.
- Blocked, uncertain or unconsented screens never reach the transport.

After D16 (state-aware guidance), status MOCKED_TEST_PASSED:

| Suite | Result |
|-------|--------|
| Backend vision tests | 178 passed (40 new in `test_state_awareness.py`) |
| Backend `tests/agent/test_flashlight_is_not_camera.py` | 5 passed |
| Backend full suite | 1008 passed, 2 failed (same pre-existing `.env` Groq-key failures) |
| ruff, mypy `--strict` on `app/vision` | clean |
| Android unit tests (full) | 876 tests, 137 suites, 0 failures, 1 skipped |
| Android `GeminiStateAwareTest` | 14 passed |
| `scripts/check_guide_only.sh` | OK |

Two existing tests changed on purpose: a bare `task_complete` without evidence is no longer
accepted, and a cached reply is no longer replayed for a new observation id. A cache bug was
fixed: with `VISION_GROUND_CACHE_SECONDS=0` a coarse Windows clock still returned the cached
reply.

Device acceptance: **PENDING** (needs approval).

### 9.2 Live Gemini check (2026-12-13, synthetic screenshots, no phone)

This check used the real `GeminiHydrogenProvider` with a developer API key (free tier),
the production prompt, the response schema and `analyzer`. The images were drawn with
Pillow, 360x768, with private text already blacked out. No database or budget was used.

| Screen | Device candidates | Result | Box vs drawn icon | Confidence | Latency |
|--------|-------------------|--------|-------------------|------------|---------|
| Notes app, unlabelled gear top right | none | `target_found` "Settings icon" (icon_button) | IoU 0.74 with the gear area | 0.98 | 7.4 s |
| Bottom nav, 4 unlabelled icons | none | `target_found` "Profile tab" (tab) | tight on the person icon, centre inside the cell | 0.98 | 4.9 s |
| Two identical share icons | none | `ambiguous`, 2 named alternatives, one per icon | both boxes on the icons | 0.5 / 0.5 | 4.8 s |
| Settings list with 3 labelled rows | 3 marks | not measured: one local timeout at 8 s, then free-tier quota (429) | — | — | — |

Confirmed live:
- The developer-key path works.
- `box_2d` in 0–1000 `[y_min, x_min, y_max, x_max]` matches the image.
- Structured output parses with the production schema.
- Unlabelled icons are named and boxed without device candidates.
- Equal targets come back as `ambiguous`.

Live bug found and fixed: the SDK sends its HTTP timeout to Google as the request
deadline, and the API rejects deadlines under 10 s (`400 INVALID_ARGUMENT`). With
`GEMINI_TIMEOUT_SECONDS=8`, every grounding call failed with `provider_bad_request`. The
server deadline is now at least 10 s (`client.sdk_timeout_ms`). Our local overall deadline
still applies.

Not yet confirmed live:
- The labelled-row case with marks (`candidate_id`).
- Non-English instructions.
- Real redacted phone screenshots.
- Latency at volume.

### 9.3 Live state-aware check (2026-12-13, synthetic screenshots, no phone): LIVE_API_TEST_PASSED

Real `GeminiHydrogenProvider` (`gemini-4-hydrogen`, developer key, thinking LOW), the production
prompt, schema and analyzer with the state gate. Images: Pillow-drawn Quick Settings panels and a
home screen, 360x768 JPEG, no private content. No database, budget or phone.

| Case | Task | Result | Box vs drawn tile | Latency | Tokens in/out |
|------|------|--------|-------------------|---------|---------------|
| A: flashlight tile ON | "Help me turn on my flashlight" | `ALREADY_SATISFIED`, no target, state ON 0.99, evidence "tile is highlighted in blue", "status text says On" | — | 6.4 s | 3641 / 805 |
| B: flashlight tile OFF | same | `target_found` "Flashlight tile" (toggle), TAP, state OFF 0.99 | IoU 0.94 | 4.0 s | 3641 / 615 |
| C: home screen | same | `gesture_required` `SWIPE_DOWN_FROM_TOP`, no box, state UNKNOWN | — | 4.5 s | 3636 / 454 |
| D: flashlight tile ON | "Turn off the flashlight" | `target_found`, desired OFF, state ON, TAP | IoU 0.96 | 4.7 s | 3639 / 696 |

In all four, `understood_goal` was the phone's flashlight, never the Camera app. Not yet confirmed
live: real phone screenshots, OEM Quick Settings themes, non-English sessions, latency at volume.

### 9.4 Gemini-first demo path (D17, 2026-12-13)

**Live end to end on the development backend (`LLM_PROVIDER=gemini`, `VISION_GROQ_FALLBACK_ENABLED=false`,
SQLite, synthetic inputs): LIVE_API_TEST_PASSED.** Every call went to `gemini-4-hydrogen`, and the backend log
recorded zero Groq calls.

| Check | Result |
|-------|--------|
| Voice: Sarvam TTS → WAV → Sarvam STT (en / ta / hi) | "Help me turn on my flashlight." / "Torch light on பண்ணுங்க." / "मेरी torch चालू करो।" (STT 220–240 ms) |
| Intent and plan through `/events` (Gemini) | flashlight on, "torch podu", flashlight off and a WhatsApp message all gave `CONFIRM_INTENT` with the right app and goal (2.5–5.3 s) |
| Ground: flashlight OFF, "turn on" | `target_found` "Flashlight tile", desired ON, observed OFF, TAP, `provider=gemini`, `fallback_allowed=false`, SHA-256 and observation echoed (4.5 s) |
| Ground: flashlight ON, "turn on" | `ALREADY_SATISFIED`, no target, "Your flashlight is already turned on." (4.4 s) |
| Ground: flashlight ON, "turn off" | `target_found`, desired OFF, observed ON, TAP (4.2 s) |

Mocked: `/vision/select` refuses with `fallback_disabled`. When fallback is not allowed, the phone does not
call another provider after a timeout, a bad model reply or a transport failure. It speaks the retry/stop line
once (`GeminiOnlyFailureTest`, `test_gemini_only.py`).

### 9.5 PP-OCRv5 privacy qualification on the S24 FE (D17): DEVICE_TEST_PASSED for Q1, debug only

Suite: `androidTest/.../OcrPrivacyQualificationTest.kt`.
- Device: Samsung SM-S721B, Android 17 (SDK 37).
- Frames: 1080x2340.
- Models: the fp16 set converted with `tools/ocr/convert_ppocrv5.py`. On Windows, paddle2onnx 2.1 refuses paddlepaddle 3.0.0, so paddlepaddle 3.1.1 was used.
- Token: `ppocrv5-ncnn-mobile@paddle3.0.0-v5-fp16#f9c868c8c481f076d6e39a3cd4537ea606e6f0168932d015b13dadfd3b9031a1`.

Corpus (synthetic only):
- 30 screens per seed, on two seeds: 20261213 for development and 4242 held out.
- 216 sensitive values: OTPs, phone, card, Aadhaar, PAN, IFSC, account numbers, UPI ids and amounts.
- Scripts: Latin, Tamil and Devanagari.
- Variation: sizes 18–56 px, rotations 0–90°, six backgrounds plus low contrast, text inside images with no accessibility node, a value inside a button, and a dense list.

| Metric | Run 1 (as found) | Run 2 (after fixes, both seeds) |
|--------|------------------|----------------------------------|
| Q1 leaked sensitive values (hard: must be 0) | 1 (low-contrast stress, 4.6% ink unfilled) | **0 of 216** |
| Sensitive values uploaded (redacted) / not uploaded | 12 / 95 | 56 / 160 |
| Detection recall, all text / sensitive in-scope | 0.21 / 0.01 (timeouts) | 0.92 / 0.91 |
| False negatives (instances) / false-positive boxes | 143 / 0 | 29 / 0 |
| Mean IoU (upright, detected) | 0.74 | 0.80 |
| Private-value recognition of detected values | 0.84 | 0.79 |
| Benign screens uploadable | 1 / 3 | 1 / 6 |
| OCR latency p50 / max (1 thread) | 1500 / 1501 ms (budget) | 418 / 1504 ms |

Fixes between the runs:
1. The JNI `from_handle` rejected arm64 tagged pointers. Before this fix every on-device OCR call failed.
2. fp16 storage ran about 4x slower than fp32 on this SoC; the engine now computes in fp32.
3. Fill boxes grow by 25% of line height.

The held-out seed was added after run 1 and was not tuned on.

Reading the results:
- OCR misses about 8% of text instances. The redactor's uncovered-edge check catches those screens and blocks the upload, so misses cost availability, not privacy.
- In the suite most uploads were blocked (`TEXT_NOT_COVERED`). The suite passes no device candidates, which is stricter than the service.
- This is evidence on one device and one synthetic corpus. It is not a claim of complete PII detection.

The token is registered only for the debug build (`-Psaarthi.redactionEnginesAccepted`) and the development backend's process environment. Production stays unregistered with `VISION_CLOUD_ENABLED=false`.

### 9.6 Progress-aware guidance and draggable panel (D18, 2026-12-13)

**Live Gemini check on synthetic screens: LIVE_API_TEST_PASSED.** The check used the production provider, prompt `ground-2026-12-13.3` and the analyzer. There was no phone. The screens were synthetic "VideoTube" screens and synthetic Quick Settings, 360x768. Latency was 3.9–6.5 s per call.

| Screen and task | Result |
|---|---|
| Video app home, "search for cat videos" | `target_found` "Search icon", `actionable`, IoU 0.82 against the drawn icon, `NEEDS_GUIDANCE` |
| Same screen, "search for a video" (no topic) | `NEEDS_CLARIFICATION`: "What video would you like to search for?" |
| Typing "cat vid" with keyboard and suggestions (`user_acted`) | `ACTION_IN_PROGRESS`; offered the "cat videos" suggestion (a valid route) |
| Results page after the search key | `VERIFIED_COMPLETE`, `GOAL_ACHIEVED`, 2 signs ("search bar shows 'cat videos'", "list of cat video results") |
| Results page after picking a suggestion | `GOAL_ACHIEVED` (alternate route accepted) |
| Quick Settings, "Is my Bluetooth on?" | `EXPLAIN`, not complete; tile shown with `actionable=false`; "No, your Bluetooth is currently off" |
| Flashlight ON/OFF regression (4 cases) | Unchanged from §9.3: already satisfied, tap (IoU 0.94), swipe down, turn off (IoU 0.93) |

The first prompt version (`.2`) failed two cases: it pointed at search with no topic, and it marked the Bluetooth question "already satisfied". Version `.3` fixed both.

**Device (Samsung S24 FE, Android 17): DEVICE_TEST_PASSED for the panel drag.** `GuidancePanelDragDeviceTest` used real touches injected through the system input pipeline. It checked that:
- a tap on the grip does not move the panel;
- a drag past the corner is clamped inside the safe area and moves off the highlighted target;
- the spot is kept on the next step;
- the callout window stays `NOT_TOUCHABLE`;
- Move returns the panel to automatic placement.

**Mocked or unit tests only (MOCKED_TEST_PASSED):**
- server progress rules (`test_progress_awareness.py`, 21);
- the phone gate and wire format, and shade redaction (`GeminiProgressTest`, 15);
- `ProgressPolicyTest` (6);
- panel geometry, rotation and keyboard (`PanelDragTest`, 10).

**DONE_UNVERIFIED on a device:**
- the YouTube search flow end to end;
- the notification shade and Quick Settings with real Gemini;
- suppression of the wrong-screen line during real transitions;
- a panel drag during rotation.

These need a user-driven session with Cloud Vision consent on the phone.

### 9.1 Test matrix

| # | Case | Expected | Covered by |
|---|------|----------|------------|
| 1 | Settings home | ALLOW, labels kept | Android `SelectiveCloudVisionTest`; server `test_ordinary_screens_*` |
| 2 | Wi-Fi list | ALLOW | Android; server |
| 3 | Browser with a "Sign in" link and a URL bar | ALLOW | Android; server |
| 4 | Social feed | ALLOW, post text filled | Android; server |
| 5 | Shopping cart "Buy now" | ALLOW (not a pay action) | Android; server |
| 6 | Bank dashboard with a balance | ALLOW_AFTER_REDACTION, balance filled | Android; server (`com.snapwork.hdfc` accepted) |
| 7 | Password login | BLOCK `password_field` | Android; server `screen_blocked` |
| 8 | OTP boxes | BLOCK `otp_entry` | Android; server |
| 9 | UPI PIN pad | BLOCK `pin_entry` | Android; server |
| 10 | CVV entry | BLOCK `card_security_entry` | Android |
| 11 | "Pay ₹500" confirm | BLOCK `payment_authorisation` | Android; server |
| 12 | OCR failed or engine not registered | LOCAL_ONLY_UNCERTAIN | Android; server `screen_uncertain` |
| 13 | Redaction cannot be verified | Nothing sent | Android redactor read-back; server pixel and binding tests |
| 14 | Gemini timeout | Falls back to Groq selection; with `VISION_GROQ_FALLBACK_ENABLED=false`, no fallback: the user hears retry/stop (D17) | Android `GroundingTest`, `GeminiOnlyFailureTest`; server timeout test, `test_gemini_only.py` |
| 15 | Sensitive screen after a normal one | Blocked, no carry-over | Android; server sequence test |
| 16 | Normal screen after a sensitive one | Allowed again | Android; server sequence test |

## 10. Manual device acceptance plan

Run on the Samsung SM-S721B or the Redmi evidence device, with a debug build
that registers the engine token (section 7.1). Physical-device testing needs the
owner's explicit approval first. Enable Cloud Vision consent first, except
where a row says otherwise. Each row needs a pass/fail, the `visual_ground:*`
and `visual_policy:*` counters, and the backend `latency_ms`.

| # | Scenario | Expected |
|---|----------|----------|
| 1 | WhatsApp: send a message to a named contact | Highlight lands on the right chat, then on Send. Message text is filled in the upload. |
| 2 | Settings: turn on Wi-Fi | Device toggle highlighted (`box_matches_device`), not a free box. |
| 3 | App with an unlabelled icon button (no accessibility text) | `model_only` highlight, confidence >= 0.8, inside the icon. |
| 4 | Two similar icons (for example two share buttons) | `ambiguous` or a context-correct choice. Never a random pick. |
| 5 | Target not on screen (needs scroll) | `target_not_found`. Saarthi asks the user to scroll. No highlight. |
| 6 | Login, OTP, UPI PIN, CVV, Pay confirm | `visual_policy:block_cloud`. No request in the backend log. |
| 7 | Cloud Vision consent OFF | No request leaves the phone. Local perception still works. |
| 8 | Consent given before 2026-12-13 | Treated as OFF. After re-consent, grounding works. |
| 9 | Backend without `GEMINI_API_KEY` | `provider_not_configured`. Phone falls back to `/vision/select`. |
| 10 | Rotate the phone during a request | Reply dropped as `stale_reply`. No highlight on the old position. |
| 11 | Airplane mode mid-session | Bounded timeout, local guidance continues, no crash. |
| 12 | Tamil and Hindi sessions | `instruction` comes back in the session language. |
| 13 | Screen with numbers and emails, upload captured at a local test backend | Every private value is solid black. Button labels are readable. |
| 14 | Open a login screen right after a cloud request starts | Live re-check reports a change or a sensitive screen. Nothing is sent. |

## 11. Known limitations

- Live latency was 4.8–7.4 s with thinking LOW and high media resolution. One call timed
  out at the old 8 s deadline, so `GEMINI_TIMEOUT_SECONDS` is now 12 s and the phone's
  vision read timeout is 16 s. A slow call can therefore hold a guide hint for up to about
  16 s. Medium media resolution is the next lever if device timing is too slow.
- The current key is on the free tier: a few calls per minute, then `429`. The phone treats
  `rate_limited` as a Groq fallback reason. Production needs a paid quota.

- Gemini-primary needs Cloud Vision consent, the server switch, Smart sight (screen
  capture and OCR models) and a registered OCR engine. Without any of them, guidance runs
  locally exactly as before.
- Every step screen costs one cloud call (up to 3 per step). Server budgets
  (`VISION_PER_TASK`, `VISION_DAILY_PER_INSTALL`, `VISION_DAILY_GLOBAL`) still cap spend.
- The uncovered-text check still uses device evidence to tell icons from missed text, so
  an icon that no local evidence covers can block the whole upload. Gemini does not need
  local candidates to locate a target, but privacy verification still needs them.
- On API 30-33 each capture briefly hides Saarthi's overlay (capped per step). API 34+
  captures the app window only.
- When accessibility and Gemini disagree, accessibility wins. This is deliberate, but
  it means Gemini cannot correct a wrong label match.

- Progress labels come from Gemini. A wrong label can suppress a correct local "go back" line for that screen. It cannot complete a task on its own: completion still needs proven evidence, and a local goal post that disagrees refuses it.
- Completing a goal that is not a switch trusts two signs named by Gemini on one redacted screen. The search text may be hidden by redaction, and then the results list is the only sign.
- On the shade, only exact generic control words stay readable, so Gemini works mostly from icons there.

- The server cannot prove that the phone found every private value. It checks
  that the declared fills exist in the image, bound to its bytes and frame.
  There is no Play Integrity or key attestation yet.
- The uncovered-edge check (`maxUncoveredRatio = 0`) may block image-heavy
  screens. Tune it on a device.
- Indic sensitive terms need native-speaker review.
- Financial apps stay on the deny-list by default (`shadow`, D17). Screen-level mode is
  built and tested on a synthetic corpus (23 sensitive screens held, 6 ordinary allowed).
  It needs agreement from shadow counters on real use before it becomes the default.
- Circle-ask images are always refused, because they carry no screen policy.
- `backend/uv.lock` was not regenerated for Pillow. Run `uv lock` before relying
  on the lock file.
- Hydrogen docs show Vertex (`enterprise=True`) samples only. The developer-key
  path and the `box_2d` format are not documented. Both must be confirmed live.
- Grounding with Google Search plus structured output plus images is not
  documented together, so research is a separate text-only call.
- The phone speaks Gemini's `instruction` only for gestures, questions, blocked controls and
  page or size goals that are already met (D16), and only when nothing local is highlighted.
  For a highlighted target it still speaks the plan step caption.
- A Gemini state decision does not remove a highlight that the local accessibility path drew
  for the same step. "Already satisfied" ends the task, which removes it; a `state_conflict`
  or `state_unknown` only stops Gemini's own highlight. Recipe goal posts still guard the
  local path.
- State checks against accessibility use the `checked` value of the device node under the
  fused box. A Quick Settings tile whose checkable node is a parent or child of that node is
  not matched, so the check falls back to Gemini's reading alone.
- With `LLM_PROVIDER=gemini` (D17), voice intent and planning run on Gemini. The default
  is still Groq.
- Disclosure translations (ta, hi, kn, te, ml) need native-speaker review.
- Mocked latency was not benchmarked: the standalone script needs the test
  database. Live latency comes from `latency_ms` during acceptance.
