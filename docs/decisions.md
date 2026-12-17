# Decision Record

Decisions are recorded here when a spike or check forces a choice that affects the architecture, protocol, or implementation.

## Template

**Date:** YYYY-MM-DD  
**Context:** Why was this decision needed?  
**Decision:** What was decided?  
**Consequence:** What does this change, enable, or risk?

---

## Decisions

### D1 — Reconcile P2 contract schema inconsistencies (03, 04, 06)

**Date:** 2026-11-28  
**Context:** Phase P2 identified four small mismatches between `03`, `04`, and `06`:
1. `StepSpec` in `04 §3` lacked `assist`, while `06 §2.4` included `assist: {type: OPEN_APP, package: ...}`.
2. `04 §1` stated `GUIDE_STEP` includes the remaining plan, while `06 §2.4` put `plan` on the response envelope of `CONFIRM_INTENT`.
3. `activity_hint` appeared in `03 §3.2` but not in `06 §2.4`.
4. `step_index` / `step_total` semantics were unspecified when `open_app` is step 1.

**Decision:**
1. Add optional `assist` (`{type: "OPEN_APP", package: string} | null`) to `StepSpec.json`.
2. Carry `plan` on the `EventResponse` envelope (`{event_seq, directive, plan}`) whenever the plan is created or updated, and include `plan_version` on `GUIDE_STEP` so the device detects version drift without resending the full plan every step.
3. Add optional `activity_hint: string | null` to `ScreenSnapshot.json`.
4. `step_index` is 1-based (`1..step_total`), and `step_total = len(plan.steps)` (so `open_app` counts as step 1 if included in `plan.steps`).

**Consequence:** Both Pydantic models (`backend/app/agent/schemas.py`) and Kotlin models (`ai.saarthi.net.model`) are generated from `docs/schemas/` with zero drift.

### D2 — Gemini model ID and prompt versioning (P6)

**Date:** 2026-11-28  
**Context:** Phase P6 requires locking the Flash-tier model ID and versioning the system prompt.  
**Decision:** Use `gemini-3.5-flash-lite` as the default configurable `GEMINI_MODEL` in `backend/app/core/config.py` for lowest cost and fastest slow-path latency (`< 2.0 s` p50 target), with `gemini-3.8-flash` available as a drop-in env override if complex planning needs higher reasoning capacity (temperature `0.1`, structured JSON output, `5.0 s` plan timeout, `3.0 s` resolve timeout, 1 retry on invalid JSON). System prompt is versioned in `backend/app/agent/prompts/system_v1.py` (`PROMPT_VERSION = "v1"`).  
**Consequence:** Easy to switch between `gemini-3.5-flash-lite` and `gemini-3.8-flash` via `GEMINI_MODEL` env var without code changes.

### D3 — Navigation Knowledge Base Phase 1 schema, pgvector dual-dialect storage, and path costing

**Date:** 2026-11-28  
**Context:** Guided Mode needs an extensible per-app navigation graph (screens as nodes, taps as edges, multilingual labelled destinations) keyed cleanly across app package, version range, OEM, and system language, while keeping `pytest` fast on SQLite in CI and using `pgvector` in Docker/Postgres.  
**Decision:**
1. Model `NavApp`, `NavElement` (`TargetSelector` with an ordered fallback list of `resource_id`, multilingual `text`, `content_desc`, `class_name`, `region_hint`, `index_among_siblings`), `NavScreen`, `NavEdge`, and `NavDestination` in `docs/schemas/Nav*.json`, regenerating both Pydantic v2 models (`backend/app/agent/schemas.py`) and Kotlin DTOs (`Models.kt`) from `scripts/gen_models.py`.
2. Enforce `(package, version_range, oem, system_lang)` uniqueness on `nav_apps` and propagate it across `nav_screens`, `nav_elements`, `nav_edges`, and `nav_destinations` in `backend/app/db/migrations/0002_nav_kb.sql` with `pgvector/pgvector:pg16` (`VECTOR(768)` + HNSW index) in `docker-compose.yml` and an `EmbeddingVector` SQLAlchemy `TypeDecorator` that stores `VECTOR(768)` on PostgreSQL and JSON float arrays on SQLite.
3. Preserve final terminal actions such as `Select Large` on `NavDestination.target_control` so graph edges handle navigation (`s1..s5`) and `dijkstra_path` appends `target_control` (`s6`) to reproduce `font_size_v2.json` 1:1.
4. Compute edge traversal cost as `1.0 + 1.0 / max(verified_count, 1) + 2.0 * fail_count`, skip `status="stale"` edges, and wrap Gemini embeddings (`models/text-embedding-004`) so 429s raise `GeminiRateLimitedError` with optional lexical fallback in `app/nav/search.py`.

**Consequence:** Both recipe-imported graphs and future Phase 2 crawled graphs share one schema/query layer, testable identically on SQLite and Postgres+pgvector without touching `plan.py` until Phase 3.

### D4 — Debug-only BFS Crawler, Signature Stability, Content-List Collapsing, and Double PII Guard (Phase 2)

**Date:** 2026-11-28  
**Context:** Crawling live Android Settings and WhatsApp requires strict build isolation, dynamic-text immunity in `ScreenSignature`, avoiding unsafe clicks/mutations, and separating repeated user-content lists from distinct Settings menu rows.  
**Decision:**
1. Keep all crawler classes and `CrawlBroadcastReceiver` strictly inside `mobile/android/app/src/debug/`; expose only a generic `FLAG_DEBUGGABLE`-gated event observer hook in `SaarthiAccessibilityService.kt` (`src/main`) so release builds strip all crawl logic cleanly.
2. Harden `ScreenSignature.compute` with `canonicalLabel(...)` to ignore dynamic view IDs (chat previews, unread counters, dates, battery/clock) and strip timestamps, percentages, relative times, and storage counts before SHA-256 hashing while keeping `Redactor.kt` output intact.
3. Collapse repeated user-content `RecyclerView`/`ListView` siblings (`conversations_list`, `contact_row`, `apps_list`, etc., or repeated rows with timestamps/PII) to index `0` (`structural_only=true`, scrubbed text), while preserving distinct Settings menu rows (`Display`, `Notifications`, `Chats`, `Wallpaper`) so BFS reaches every target setting screen without entering chat threads.
4. Apply a server-side PII guard in `backend/app/nav/ingest.py` (`detect_pii_reason`) rejecting phone numbers, emails, UPI IDs, cards, chat messages, and non-UI Title Case personal names on ingestion before Gemini breadcrumb/description labelling (`lint_speech_text` <= 15 words, `needs_review=True`).

**Consequence:** Safe debug-only graph collection on emulators/test accounts with double client+server PII filtering and verified release exclusion.

### D5 — Navigation KB Phase 3 LangGraph planner integration, OEM fallback, and Flutter client routing

**Date:** 2026-11-29  
**Context:** Phase 3 connects the Navigation KB (`search_destinations` + Dijkstra `load_app_graph`/`dijkstra_path`) directly into the LangGraph runtime (`plan_node`) so planned tasks resolve deterministically from stored graphs before invoking Gemini, while supporting device OEM preferences, live mid-screen replanning, and expanded offline WhatsApp recipes.  
**Decision:**
1. Extend `SessionState` with `oem`, `device_model`, and `nav_destination_id`, populated before graph execution in `backend/app/api/v1/sessions.py` from `Install.device_model` (`infer_oem_from_device_model`) and `Preference.language` (with optional `ui_locale` mapping on `POST /v1/sessions`).
2. Run `plan_from_nav_kb` first inside `plan_node` (`backend/app/agent/nodes/plan.py`), skipping Gemini (`gemini_calls` unchanged) when a destination scores `>= 0.45` and Dijkstra yields a valid path from either the live `screen_signature` or the app entry screen; gracefully fall back to the existing recipe + Gemini path on unseeded DBs or low-confidence matches so existing H3 timeout/clarity guarantees remain intact.
3. Expand WhatsApp offline/KB coverage with `whatsapp.notifications.v1` (`wa.settings.notifications`) and `whatsapp.wallpaper.v1` (`wa.settings.chats.wallpaper`), update `nav_path_to_plan` to generate strict single-language (`en`/`ta`/`hi`/`ta_mixed`) `<= 15`-word steps via `lint_speech_text`, and update `SaarthiBackendApi` (`mobile/lib/core/backend_api.dart`) to forward locale and sync both KB plans and notifications/wallpaper fallback plans.

**Consequence:** Known WhatsApp and Android Settings tasks resolve in single-digit milliseconds with zero LLM planning calls, adapt to mid-task screen context and OEM differences with `"generic"` fallback, and work seamlessly offline in English, Tamil, and Hindi.

---

### D6 — Groq Stack Reliability, Token Buckets, and Honest `429` Handling (`B0`)

**Date:** 2026-12-07  
**Context:** Our `A2` live probe (`scripts/multi_app_probe.py --live`) showed Groq `429` rate limits (`9` `429`s across `48` calls) causing `intent_node` to silently return HTTP `200` `fast_path_only`, falsely dropping multi-app tasks into WhatsApp/Settings recipes.  
**Decision:**
1. Keep the low-cost Groq stack (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen3.8-27b`, and `groq:whisper-large-v3-turbo`) with zero paid OpenAI, ElevenLabs, or AWS adoption.
2. Add `_ModelBucket` per-model TPM/RPM tracking, `_parse_retry_after`, cooldown management, and `_run_with_model_failover` in `backend/app/llm/groq.py` plus per-turn usage counters on `/v1/health` (`metrics_snapshot`).
3. Never drop a rate-limited request into unrelated hardcoded recipes: emit an honest EN/TA/HI `SpeakDirective` (`backend/app/agent/nodes/plan.py`, `prompts/messages.py`) verified across `10/10` injected `429` drills.  
**Consequence:** Transient bursts degrade gracefully across Groq tiers and speak candid wait guidance when all tiers hit cooldown, eliminating silent WhatsApp hallucinations.

### D7 — Universal Screen Understanding, Container Merging & Blocker Recovery (`B1: P-1..P-6`)

**Date:** 2026-12-07  
**Context:** Raw Android Accessibility dumps waste tokens on nested chrome, unmerged clickable cards, status/IME noise, and prompt-injection text inside arbitrary apps, while missing transient dialogs and scroll stalls.  
**Decision:**
1. On device (`ScreenNormalizer.kt`, `SnapshotBuilder.kt`, `Redactor.kt`), tag windows and collapse the soft keyboard into an `imeVisible` flag while skipping Saarthi's own overlay (`P-2`), and merge child labels into clickable/editable containers before `Redactor` (`P-1`, reducing probe nodes `19 -> 12`, `-36.8%`).
2. Serialize compact one-line nodes with element-id grounding (no model pixel coordinates) and delimit untrusted screen text in `prompts/sanitization.py` (`P-3`, `P-4`, shrinking prompt size `724.4 -> 406.4` chars `-43.9%` on `tasks_50`).
3. Add `BlockerDetector.kt` + `recover.py` (`P-5`) and `LiveBoundsTracker.kt` scroll/content hashing (`P-6`), plus `nav/memory.py` route memory and `SafeIntentShortcuts.kt` `m5` safe app-opening intents.  
**Consequence:** Arbitrary apps serialize cleanly under tight token budgets and recover from permission/dialog blockers without ever auto-tapping.

### D8 — Guide-Mode Teaching Layer (`B2: T1..T5`)

**Date:** 2026-12-07  
**Context:** Elderly learners retain smartphone skills better when Saarthi explains *why* a step matters and fades scaffolding on repeat practice rather than acting like a generic command assistant.  
**Decision:**
1. Attach short `why_this_step` rationales (`prompts/teaching.py`, `StepCardView.kt`) (`T1`), fade repetition scaffolding via `TeachingHintPolicy.kt` (`T2`), add safe non-actuating try-it-yourself replay (`T3`) and completion recap with `Show again` / `Slower` controls (`T4`), and ship a verified `15`-task EN/TA/HI Starter Curriculum (`starter_curriculum.py`, `starter_curriculum.dart`, `starter_curriculum_screen.dart`) (`T5`).  
**Consequence:** Every guided session builds learner confidence across WhatsApp, Clock, Settings, Camera, Phone, Maps, and UPI/safety awareness while keeping `100%` of physical taps with the user.

### D9 — Keyless Mock Mode, Text-Free Latency Logs & Elder UI Audit (`B3–B4`)

**Date:** 2026-12-07  
**Context:** Local demos and CI cannot depend on live Groq keys, slow turns over `800 ms` leave elderly users wondering if the app froze, and audit checks found sub-`48dp` targets and `< 4.5:1` orb contrast.  
**Decision:**
1. Add `SAARTHI_MOCK=1` (`StubGroqClient` in `app/llm/stub.py`), text-free `core/latency.py` + `scripts/latency_report.py`, and an `800 ms` WebSocket slow-turn filler ack in `sessions.py` after `StreamAckMsg`.
2. Enforce `>= 48dp` secondary controls, `>= 56dp` primary CTAs (`2.0x` `textScaler` safe), `18sp` / `4`-line overlay captions, WCAG `>= 4.5:1` `ORB_GRADIENT_START/END` tokens (`SaarthiOverlayTheme.kt`), TalkBack `home_ready_badge`, and non-transcript `Continue:` goal shortcut (`home_screen.dart`).  
**Consequence:** Deterministic zero-key demos/evals run in milliseconds and meet elder accessibility and contrast baselines.

### D10 — Non-SMS Scam Guard, Warm AI Persona & Indic TTS Loanwords (`B5–B6`)

**Date:** 2026-12-07  
**Context:** Elderly users face digital-arrest, fake-KYC, `.apk`, and QR/OTP scams on visible chat/web screens and ask medical questions that a phone guide must decline safely without requesting intrusive SMS permissions.  
**Decision:**
1. Add EN/TA/HI `ScamGuard.kt` and `scam_guard.py` operating strictly on spoken, shared, or currently visible screen nodes (zero `RECEIVE_SMS`, `READ_SMS`, or `NotificationListenerService` permissions), escalating ambiguous weak signals only to `fast` (`20B`) `scam_check`.
2. Add AI-transparent `prompts/persona.py` + medical warm-decline rules offering phone-teaching chips (*Set medicine alarm in Clock*, *Call a family member*) and add phonetic Tamil/Devanagari UI loanword mapping (`IndianLanguageScript.formatForTts`) right before `TtsSpeaker` playback.  
**Consequence:** Clear scams and medical queries resolve safely without WhatsApp misrouting, while Play-sensitive background permissions stay completely absent.

### D11 — Passwordless `/family` Dashboard & Consented Local Medicine Reminders (`B8`)

**Date:** 2026-12-07  
**Context:** Families want reassurance on medication check-ins and task completions without invading the elder user's privacy with transcripts, screen text, or caregiver passwords.  
**Decision:**
1. Store medicine reminders locally in `MedRemindersStore` (`mobile/lib/core/med_reminders.dart`) with `family_consent_switch` defaulted `OFF` (`PreferencesScreen`).
2. Serve passwordless 6-digit / `saarthi://pair` pairing, SHA-256 caregiver token auth, aggregate-only `/v1/family/{id}/day` + `GET /family` (`family.html`), caregiver `remind-now` pokes, seeded fictional demo `demo_meena_sundar`, and instant `/revoke` purge.  
**Consequence:** Privacy holds strictly by default (`docs/PRIVACY.md`), and opted-in families see only dose rings, task counts, and safety hold counts.





### D12 — Owner approval of voice providers (closes roadmap D14 `APPROVAL NOT RECORDED`)

**Date:** 2026-12-09  
**Context:** The architecture audit and `docs/SAARTHI_VISUAL_INTELLIGENCE_MASTER_ROADMAP.md` row D14 recorded `APPROVAL NOT RECORDED` for the Groq→Sarvam STT and ElevenLabs changes on `voice-upgrade`.  
**Decision:**
1. The owner's request of 2026-12-09 reads: "Set up and activate Sarvam STT, Sarvam TTS and ElevenLabs TTS". This records owner approval of exactly three providers: **Sarvam STT**, **Sarvam TTS**, **ElevenLabs TTS**.
2. On 2026-12-09 the owner, asked "Approve ElevenLabs Scribe as an STT fallback, or restrict ElevenLabs to TTS only?", answered **"Approve Scribe fallback"**. ElevenLabs Scribe STT therefore stays second in the default `STT_PROVIDER_ORDER=sarvam,elevenlabs`.
3. No other provider is approved by this entry. Wispr is not approved and is not integrated.  
**Consequence:** Roadmap D14 is closed for these four uses only. DPDP / cross-border review (roadmap D15) is still open and is not affected.

### D13 — Gemini 4 Hydrogen visual grounding; model-proposed highlight boxes

**Date:** 2026-12-13  
**Context:** The owner's request of 2026-12-13 asks for `gemini-4-hydrogen` to understand unfamiliar app screens (unlabelled icons, image buttons, custom-rendered UI) and return a bounding box for the next target, with the explicit clarification: "Gemini may propose normalized visual bounding boxes for highlighting. These are perception outputs only. They must pass Saarthi's independent target validation before being used by the overlay. They must never be treated as permission to perform an automated tap." Until now no model could supply geometry (`PerceptionCandidate`, `TargetGeometryValidator`).  
**Decision:**
1. New server routes `POST /v1/sessions/{id}/vision/ground` (visual_analyze) and `/vision/research` (visual_research, Google Search grounding, text only, off by default). Both reuse the Cloud Vision master switch, consent, redaction allowlist and budgets. The Gemini key stays on the server.
2. New `EvidenceSource.CLOUD_GROUNDING`. `GroundingFusion` maps the model's 0–1000 box to display px on the phone and prefers device geometry: a box that matches an accessibility node or on-device detector region keeps the device box. A model-only box is allowed only when no device evidence overlaps, with confidence ≥ 0.8 and area ≤ 15 % of the screen. It still passes `GuidanceVisualPolicy` and `CandidateValidator` (freshness, insets, keyboard, clipping). `CLOUD_VISION` (candidate selection) still cannot supply geometry.
3. The Cloud Vision disclosure now names Google (Gemini 4 Hydrogen) and the task text, version `2026-12-13`. The server refuses grounding/research for consents to older text (`consent_outdated`); those consents still cover `/vision/select` (Groq), which the phone falls back to.
4. Guide-only is unchanged: no route, stage or box can trigger a tap.  
**Consequence:** Saarthi can point at controls that have no accessibility label. Live transmission is still blocked until an on-device OCR/redaction engine is independently verified (`VISION_REDACTION_ENGINES_ALLOWED` empty; the service passes no OCR engine). Google is a new subprocessor and is added to the open DPDP / cross-border review (D15). Non-English disclosure text was written without native-speaker review.

### D14 — Selective cloud vision: per-screen risk policy and verified redaction provenance

**Date:** 2026-12-13  
**Context:** The owner's spec "Saarthi R3 — Selective Cloud Vision Policy for Gemini 4 Hydrogen" asks for Gemini to analyse screenshots during normal guidance. It also asks to classify the current screen, not the package. Credential, verification and payment-authorisation screens must never be uploaded. Other screens may be uploaded only after verified on-device redaction of private values. Under D13, live uploads were impossible: the service passed no OCR engine, and the allowlist held bare engine ids.  
**Decision:**
1. `ScreenRiskClassifier` (policy `2026-12-13`) returns `ALLOW_CLOUD`, `ALLOW_AFTER_REDACTION`, `BLOCK_CLOUD` or `LOCAL_ONLY_UNCERTAIN` for each frame. It also returns a redaction plan. `SensitiveScreenDetector`, `CloudVisionGate`, consent checks and the guidance hold stay in place.
2. `ScreenshotRedactor` v2 solid-fills private values and non-label text on the real pixels. It reads every fill back, and on any failure it blocks. The original screenshot is never a fallback.
3. The engine allowlist now holds exact tokens `<engine_id>@<engine_version>#<model_sha256>`. The phone (Gradle `saarthi.redactionEnginesAccepted`) and the server (`VISION_REDACTION_ENGINES_ALLOWED`) must list the same token. Both default to empty.
4. The server does not trust client flags. It re-checks the screen policy for consistency and screens labels and the step goal. It binds the redaction report to the frame and the SHA-256 of the image, and it checks the declared fills in the decoded JPEG.
5. A Gemini timeout, rate limit or network error falls back to Groq selection under the same checks.  
**Consequence:** Ordinary screens, including non-transactional screens of a bank app, can be analysed once an engine is registered. Production stays off until the device acceptance tests in `docs/VISUAL_GROUNDING.md` §10 pass. The server cannot prove that every private value was found. Circle-ask images are always refused. The guidance hold in deny-listed apps is unchanged and is a separate product decision.

### D15 — Gemini 4 Hydrogen is the primary visual analyser and target locator

**Date:** 2026-12-13  
**Context:** The owner's correction of 2026-12-13 says Gemini must not be only a fallback when accessibility or OCR fails: "We want Gemini 4 Hydrogen to be the PRIMARY VISUAL ANALYSIS AND TARGET LOCALIZATION ENGINE in Saarthi." Under D13 and D14, Gemini ran only on the escalation ladder's VISION rung, after the accessibility tree had failed. The coordinator skipped the cloud stage whenever Level 1 or 2 resolved. The upload was cropped around device candidates and refused when there were none. The reply carried a single box and was not bound to the image.  
**Decision:**
1. The accessibility service runs perception once for each new step screen when Cloud Vision consent, the server switch and Smart sight are on. `PerceptionCoordinator` runs in `cloudPrimary` mode: the Gemini stage runs whatever Levels 1 and 2 found.
2. The upload is the whole redacted frame. Device candidates are optional marks.
3. The server returns a named target and up to 3 validated alternatives, and echoes the image's SHA-256. The phone drops any reply that is about another observation or another image.
4. `reconcile`: on agreement, device geometry is kept. On disagreement, an accessibility match is kept and an on-device visual guess gives way to Gemini. When nothing is resolved locally, Gemini decides. When Gemini has no answer, the local answer stands.
5. Privacy is unchanged. Screen classification, both gates, redaction verification, consent and backend-only keys still apply. Any failed gate means no request.  
**Consequence:** Gemini now runs on ordinary step screens, not only on failures. Spend grows to about one call per step screen, bounded by the existing caps. Production stays off: no engine is registered and no live Gemini call has been made.

### D16 — State-aware Gemini guidance: desired state, observed state, outcome

**Date:** 2026-12-13  
**Context:** The owner's master spec "Saarthi R3 — Complete Gemini Hydrogen Intelligence Upgrade" (2026-12-13) requires Gemini to understand whether a target is already in the state the user asked for: "Never tell a user to tap an already-enabled toggle when they requested it to be enabled. That would reverse the state." Under D15 the grounding reply carried a target and a bare `task_complete` flag. Nothing compared the wanted state with the seen state, and completion needed no evidence. The grounding cache also reused a reply for a new observation when the image bytes matched.  
**Decision:**
1. The model reply adds `understood_goal`, `desired_state` (ON, OFF, NONE), `next_action` (TAP or a gesture such as `SWIPE_DOWN_FROM_TOP`), `state_assessment` (subject, `target_holds_state`, `observed_state`, `state_confidence`, `evidence`) and `outcome` (ALREADY_SATISFIED, ACTION_REQUIRED, NEEDS_CLARIFICATION, BLOCKED, VERIFIED_COMPLETE). The existing contract is extended; no second schema.
2. Server state gate (`analyzer.analyze`): a reading counts only with confidence ≥ `VISION_STATE_MIN_CONFIDENCE` (0.8) and at least one named piece of evidence, else it is UNKNOWN. A "done" claim without that proof becomes `state_unverified`. A tap on a control that holds the state when the wanted state is already seen becomes `state_conflict` (state withdrawn to UNKNOWN, no target). A gesture never carries a box. A greyed-out control is BLOCKED.
3. Phone state gate (`VisualStateGate`): Gemini's reading is compared with the accessibility `checked` state of the same device control. Disagreement means UNKNOWN: no highlight and no completion. A tap is suppressed when the device says the control is already in the wanted state, or when neither source can tell. An ON/OFF goal seen satisfied completes the task through `CompletionGate.Source.VISUAL_STATE`, with the recipe goal post as a local veto. Page and size goals are spoken, not auto-completed. Gestures and questions are spoken once, only when nothing local is highlighted.
4. The grounding cache key includes the observation id. A reply is reused only for a retry of the same observation.
5. Privacy, consent, both gates, redaction verification and guide-only are unchanged. No new data leaves the phone.  
**Consequence:** Saarthi can say "already on" instead of pointing at a switch that a tap would turn off, and it confirms completion from a fresh screenshot after the user acts. Wrong state readings fail toward UNKNOWN, which means fewer highlights on screens Gemini cannot read clearly. Live behaviour was checked on synthetic Quick Settings screenshots only (`docs/VISUAL_GROUNDING.md` §9.3). Device acceptance is still pending.

### D17 — Gemini-first demo path, financial-app screen classification, PP-OCRv5 qualification

**Date:** 2026-12-13  
**Context:** The owner's spec "Saarthi — Full Gemini-First Demo Readiness & End-to-End Implementation" (2026-12-13) requires Gemini for intent, planning, screen interpretation, grounding, state and verification, with no silent provider substitution. It also requires per-screen classification of financial apps instead of blocking the whole app, "but do not simply remove the existing application deny-list before proving the replacement screen-level classifier is reliable". Finally, it requires an objective qualification of PP-OCRv5 before any redaction engine is trusted ("Do not simply change `verifiedForRedaction=false` to `true`").  
**Decision:**
1. `LLM_PROVIDER=gemini` routes every text reasoning call (intent, planning, replanning, chat) to `GeminiLLMClient` (`GEMINI_MODEL`). With it, Groq is never called. A failed call returns nothing: no guessed JSON and no other model. The default stays `groq`.
2. `VISION_GROQ_FALLBACK_ENABLED=false` turns off the Groq `/vision/select` stand-in. The server refuses it with `fallback_disabled`. Every grounding reply carries `provider` and `fallback_allowed`. When Gemini cannot answer and fallback is off, the phone does not call another provider. It clears any vision ring and says once per step that it could not check the screen, with Repeat to retry and Stop to end (`VisualStateGate.Decision.Unavailable`). The default stays `true`.
3. Financial apps follow a three-stage migration (`FinancialScreenPolicy`; Gradle `saarthi.financialScreenPolicy`, server `SAFETY_FINANCIAL_SCREEN_POLICY`):
   - `app`: the legacy whole-app deny-list.
   - `shadow` (phone default): deny-list behaviour, plus counters of what screen mode would decide. The counters hold reason codes only, never text.
   - `screen`: each screen is classified. A screen is held when it has no readable tree, a password field, any classifier blocking reason, a credential term anywhere in short text, a configured keyword (bare "UPI" excepted) or an input of unknown purpose. Uncertain screens fail closed.
   The server default stays `app`. In `screen` mode a financial app is never below `medium` risk, so the user confirms each step.
4. PP-OCRv5 qualification is an instrumented suite run on the device (`OcrPrivacyQualificationTest`). It renders synthetic screens and runs the real OCR, `ScreenRiskClassifier` and `ScreenshotRedactor`, then measures leaked ink and OCR re-reads of the redacted image. Its pre-registered hard criterion is zero leaked sensitive values across in-scope and stress screens.
5. Defects found and fixed while qualifying:
   - The JNI handle check rejected every arm64 tagged pointer, so OCR never ran on the phone.
   - fp16 storage was about 4× slower; the engine now computes in fp32.
   - OCR fill boxes clipped glyphs (5.7% of one value's ink). Fill boxes now grow by 25% of line height, at least 4 px.

**Consequence:** On the Samsung S24 FE (Android 17), the fp16 PP-OCRv5 model set passed the hard criterion: 0 leaks across 216 sensitive values on two corpus seeds (one held out). Recall is not complete (detection recall 0.92). The redactor's uncovered-text check is what blocks screens with missed text, which costs availability (1 of 6 benign screens uploadable in the suite). The token is registered for the debug build and the development backend only. Production stays unregistered, with `VISION_CLOUD_ENABLED=false`. Financial apps keep the deny-list (`shadow`) until shadow data from real use agrees with screen mode. This qualification does not claim complete PII detection.

### D18 — Progress-aware guidance, draggable guidance panel, shade privacy

**Date:** 2026-12-13  
**Context:** The owner reported (master prompt §23) that Saarthi sometimes rejected valid screens, missed the user's progress, or repeated finished instructions in real apps, for example a YouTube search. The report also asked for:
- a draggable guidance panel;
- correct handling of icons in the notification shade and Quick Settings;
- privacy-safe diagnostics.

**Decision:**
1. **Goal versus screen.** The user's goal stays fixed across screen changes. Each grounding request now carries:
   - the last instruction;
   - the control it pointed at;
   - `user_acted` (the screen changed since that instruction);
   - an optional success criterion.

   Gemini labels each observation with one `progress` value: `SAME_STEP`, `ACTION_IN_PROGRESS`, `EXPECTED_PROGRESS`, `GOAL_ACHIEVED`, `ALTERNATE_VALID_ROUTE`, `NEEDS_GUIDANCE`, `NEEDS_CLARIFICATION`, `BLOCKED_BY_PRIVACY` or `RECOVERABLE_ERROR`. These are semantic labels. The step engine keeps its own state; no second state machine was added.
2. **Server checks.** The server makes each label consistent with the outcome:
   - `GOAL_ACHIEVED` requires proven completion. A goal that is not a switch needs at least two distinct signs of the goal seen on this screen (`goal_evidence`).
   - A label next to a tap is downgraded to `NEEDS_GUIDANCE`.
   - A `BLOCKED_BY_PRIVACY` label turns the reply into `unsafe_screen` (fail closed).
   - A target with `actionable=false` (a status icon or a label) is never offered as a tap.
   - A question about the screen is answered with `next_action=EXPLAIN` and never marked complete.
3. **Phone.** `ProgressPolicy` (pure) ties Gemini's label to the screen and step it was read on, for at most 60 s.
   - When the label says the user is progressing, the recipe navigator's local "this is a different screen, go back" line is not spoken, and the local "can't find it" recovery is skipped too.
   - While Gemini is analysing, that line waits.
   - It is spoken as before when Gemini did not judge the screen (no reading, an error, or a private screen).
   - `ACTION_IN_PROGRESS` (typing, keyboard, loading) keeps Saarthi quiet and delays the next analysis by 2.5 s, so the settled screen is still analysed.
4. **Completion.** A goal that is not a switch can now complete from vision through `VisualStateGate` and `CompletionGate`. A local goal post that disagrees still refuses it. A completion seen right after the user acted celebrates "done", not "already done".
5. **Notification shade privacy.** On `com.android.systemui`, every OCR line is filled except exact generic control words ("Wi-Fi", "Flashlight", ...). This holds even when the shade is reported as an app window. OTP notifications on the shade still block the upload.
6. **Draggable panel.** The callout and its controls move as one unit by a grip in the controls window.
   - The callout itself stays `NOT_TOUCHABLE`, so app touches pass through it.
   - The spot is stored relative to the safe area, so it survives rotation and the keyboard, and stays clamped to the screen.
   - The panel moves off the highlighted target only when it would cover it.
   - Move (TalkBack) returns the panel to automatic placement.
7. **Diagnostics.** The `vision_ground` log line adds:
   - observation and task ids;
   - the prompt version;
   - whether an image was attached, its size and a SHA-256 prefix;
   - progress, the target name and confidence, and the observed state.

   It never logs image bytes or evidence text.

**Consequence:**
- **Live Gemini:** six synthetic progress screens and four flashlight screens behaved as intended (`VISUAL_GROUNDING.md` §9.6).
- **Device:** a drag with real injected touches passed on the S24 FE.
- **Not tested on the device yet:** the YouTube flow, the shade and progress recovery. They need a user-driven session with consent on the phone.

