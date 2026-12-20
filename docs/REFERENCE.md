# Saarthi AI: Technical Reference

Detailed tables behind the [README](../README.md): configuration, scripts, API, database and troubleshooting.

## Environment Variables

All backend settings are loaded from `.env` (checked at repo root, `backend/.env`, and CWD) via `backend/app/core/config.py`. Blank lines (`KEY=`) preserve defaults. **Never commit `.env` or real secrets.**

### Core Runtime, Database & Auth

| Variable | Required | Default / Example | Purpose |
|---|---|---|---|
| `DATABASE_URL` | Yes | `postgresql+asyncpg://saarthi:saarthi_dev@localhost:5432/saarthi` | Async PostgreSQL connection string (`sqlite+aiosqlite:///./test.db` used when `APP_ENV=test`). |
| `JWT_SECRET` | Yes | `change-me-32-char-random-secret` | HMAC signing secret for Device and Admin JWTs. |
| `JWT_ALGORITHM` | No | `HS256` | JWT signing algorithm. |
| `JWT_EXPIRE_DAYS` | No | `30` | Device JWT lifetime in days. |
| `APP_ENV` | No | `development` | Environment mode (`development`, `test`, `production`). Swagger `/docs` is exposed only in `development`. |
| `LOG_LEVEL` | No | `INFO` | `structlog` verbosity level. |
| `SAARTHI_MOCK` | No | `false` | Set `true` / `1` to enable deterministic keyless stub LLM & demos. |
| `SAARTHI_MAGA_MODE` | No | `false` | Isolated Tier-C experimental mode flag (off by default). |
| `REDIS_ENABLED` | No | `false` | Enable Redis-backed `SessionState` persistence across restarts/instances. |
| `REDIS_URL` | No | `redis://localhost:6379/0` | Redis connection URL when `REDIS_ENABLED=true`. |
| `SESSION_STATE_TTL_SECONDS` | No | `3600` | Sliding TTL for session state in Redis/memory. |
| `CONTEXT_DIR` | No | `data/context` | Root directory for per-household Context Engine SQLite files. |
| `LATENCY_LOG_PATH` | No | `logs/latency.jsonl` | Path for text-free stage latency telemetry JSONL (alias: `LATENCY_LOG`). |
| `SLOW_TURN_FILLER_MS` | No | `800` | Threshold (ms) before emitting a spoken waiting acknowledgement over WebSocket. |

### LLM & Embedding Configuration

| Variable | Required | Default / Example | Purpose |
|---|---|---|---|
| `LLM_PROVIDER` | No | `groq` | Active text reasoning provider: `groq` or `gemini` (never silently falls back between them). |
| `GROQ_API_KEY` | Conditional | `gsk_...` (leave blank for mock) | Groq API key for fast/reasoning/vision/scam-tier2 calls. |
| `LLM_FAST_MODEL` | No | `openai/gpt-oss-20b` | Fast-tier LLM for intent classification, quick resolution, and scam Tier 2. |
| `LLM_REASONING_MODEL` | No | `openai/gpt-oss-120b` | Reasoning-tier LLM for complex planning and live-screen guidance. |
| `LLM_VISION_MODEL` | No | `qwen/qwen3.8-27b` | Groq multimodal model used by `/v1/sessions/{id}/vision/select` and vision fallback. |
| `LLM_FAST_FALLBACKS` | No | `openai/gpt-oss-120b,allam-2-7b` | Comma-separated fallback models on Groq 429 cooldown. |
| `LLM_REASONING_FALLBACKS` | No | `openai/gpt-oss-20b` | Comma-separated fallback models for reasoning tier. |
| `GROQ_TEMPERATURE` | No | `0.1` | Sampling temperature for Groq calls. |
| `LLM_INTENT_TIMEOUT_SECONDS` | No | `4.5` (`.env.example`: `2.5`) | Timeout budget for intent classification calls. |
| `LLM_RESOLVE_TIMEOUT_SECONDS` | No | `3.0` | Timeout budget for element resolution calls. |
| `LLM_PLAN_TIMEOUT_SECONDS` | No | `5.0` | Timeout budget for task planning calls. |
| `EMBEDDING_MODEL` | No | `embeddinggemma-300m` | Active embedding model identifier stored alongside vectors. |
| `EMBEDDING_DIM` | No | `768` | Vector dimension for `pgvector` `VECTOR(768)` columns. |
| `EMBEDDING_VERSION` | No | `2` | Embedding schema version for zero-downtime re-embedding. |
| `HF_TOKEN` | No | *(empty)* | Optional Hugging Face token if downloading gated `google/embeddinggemma-300m` weights. |
| `AUTO_PLAN_THRESHOLD` | No | `0.65` | Retrieval score threshold for auto-selecting a KB plan. |
| `CONFIRM_THRESHOLD` | No | `0.40` | Retrieval score threshold for asking user confirmation. |
| `LIVE_AGENT_KB_THRESHOLD` | No | `0.40` | Threshold below which planning falls back to the live screen agent. |
| `LIVE_AGENT_CONFIDENCE_THRESHOLD` | No | `0.55` | Minimum confidence required for a live-agent step proposal. |
| `FUZZY_FINGERPRINT_THRESHOLD` | No | `0.8` | Similarity threshold for fuzzy screen fingerprint matching. |

### Voice (TTS & STT) Configuration

| Variable | Required | Default / Example | Purpose |
|---|---|---|---|
| `SARVAM_API_KEY` | Conditional | *(empty)* | Primary Indic neural TTS (`bulbul:v4-flash`) and STT (`saaras:v4`) key. |
| `ELEVENLABS_API_KEY` | Conditional | *(empty)* | Fallback multilingual TTS and STT (`scribe_v1`) key. |
| `TTS_PROVIDER_ORDER` | No | `sarvam,elevenlabs` | Ordered TTS provider failover chain. |
| `STT_PROVIDER_ORDER` | No | `sarvam,elevenlabs` | Ordered STT provider failover chain. |
| `SARVAM_TTS_MODEL` | No | `bulbul:v4-flash` | Sarvam TTS model ID (`ishita_enhi_companion` / `manan_hi_conversational`). |
| `SARVAM_STT_MODEL` | No | `saaras:v4` | Sarvam speech-to-text model ID. |
| `SARVAM_STT_MODE` | No | `codemix` | Sarvam STT transcription mode for Indian code-mixed speech. |
| `ELEVENLABS_TTS_MODEL` | No | `eleven_multilingual_v2` | Primary ElevenLabs TTS model. |
| `ELEVENLABS_TTS_FALLBACK_MODEL` | No | `eleven_flash_v2_5` | Fast fallback ElevenLabs TTS model. |
| `ELEVENLABS_STT_MODEL` | No | `scribe_v1` | ElevenLabs STT model ID. |
| `TTS_CDN_BASE_URL` | No | `http://localhost:8000/v1/voice/tts` | Public base URL returned for cached PCM audio clips. |
| `TTS_CACHE_DIR` | No | `.tts_cache` | Disk directory for cached 16 kHz PCM clips. |
| `TTS_CACHE_MAX_MB` | No | `500` | Maximum disk cache size for synthesized audio. |
| `TTS_SPEECH_RATE` | No | `0.85` | Default slower, elder-friendly speech rate. |
| `STT_MAX_AUDIO_BYTES` | No | `4000000` | Maximum accepted WAV payload size (~4 MB). |
| `VOICE_DAILY_STT_SECONDS_CAP` | No | `1200` | Per-install daily STT quota (20 minutes). |
| `VOICE_DAILY_TTS_CHARS_CAP` | No | `20000` | Per-install daily uncached TTS character quota. |

### Visual Grounding, Safety & Observability

| Variable | Required | Default / Example | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | Conditional | *(empty)* | Server-side key for Gemini 4 Hydrogen visual grounding (or text LLM when `LLM_PROVIDER=gemini`). |
| `GEMINI_MODEL` | No | `gemini-4-hydrogen` | Gemini model ID for visual grounding and optional text reasoning. |
| `GEMINI_USE_ENTERPRISE` | No | `false` | Use Vertex / Gemini Enterprise client (`GEMINI_PROJECT`, `GEMINI_LOCATION=global`). |
| `GEMINI_THINKING_LEVEL` | No | `LOW` | Thinking level for visual grounding (`LOW`, `MEDIUM`, `HIGH`, `XHIGH`). |
| `GEMINI_TIMEOUT_SECONDS` | No | `12.0` | End-to-end deadline (including transient retry) for Gemini grounding calls. |
| `GEMINI_SEARCH_ENABLED` | No | `false` | Enable opt-in Google Search grounding at `/v1/sessions/{id}/vision/research`. |
| `VISION_CLOUD_ENABLED` | No | `false` | Master switch for cloud vision endpoints (fails closed when `false`). |
| `VISION_REDACTION_ENGINES_ALLOWED` | No | *(empty)* | Comma-separated exact `<engine_id>@<engine_version>#<model_sha256>` tokens permitted to upload redacted crops. |
| `VISION_REDACTOR_VERSIONS_ALLOWED` | No | `2` | Accepted on-device redactor versions. |
| `VISION_SCREEN_POLICY_VERSIONS_ALLOWED` | No | `2026-12-13` | Accepted on-device screen risk policy versions. |
| `VISION_GROQ_FALLBACK_ENABLED` | No | `true` | Allow `/vision/select` fallback when Gemini grounding cannot answer (`false` = Gemini-only). |
| `VISION_STATE_MIN_CONFIDENCE` | No | `0.8` | Minimum confidence + named evidence required to trust an ON/OFF or already-done visual reading. |
| `VISION_DAILY_PER_INSTALL` / `VISION_PER_TASK` / `VISION_DAILY_GLOBAL` | No | `20` / `3` / `2000` | Cloud vision escalation rate budgets (IST day). |
| `VISION_MAX_IMAGE_LONG_EDGE_PX` / `VISION_MAX_IMAGE_BYTES` | No | `768` / `300000` | Maximum uploaded crop dimensions and payload size. |
| `SAFETY_FINANCIAL_SCREEN_POLICY` | No | `app` | Financial app policy: `app` (whole-app hold) or `screen` (screen-level classification). |
| `SCAM_TIER2_DAILY_PER_INSTALL` | No | `30` | Daily per-install cap on Tier-2 LLM scam classification calls. |
| `OTEL_ENABLED` | No | `true` | Enable OpenTelemetry tracing (PII-allowlisted spans only). |
| `OTEL_SERVICE_NAME` | No | `saarthi-backend` | OpenTelemetry service name. |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | No | *(empty)* | OTLP collector endpoint (e.g., GCP Cloud Trace / OTLP). |

### Action Mode

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `ACTION_MODE_ENABLED` | No | `true` | Server switch. `false` turns Action Mode off. |
| `ACTION_PLANNER_MODEL` | No | *(empty)* | Reserved planner model name. Empty means `GEMINI_MODEL`. |
| `ACTION_STEP_MODEL` | No | *(empty)* | Gemini model for step decisions. Empty means `GEMINI_MODEL`. Used when `LLM_PROVIDER=gemini`. |
| `ACTION_VISION_MODEL` | No | *(empty)* | Reserved vision model name. Empty means `GEMINI_MODEL`. |
| `ACTION_STEP_BUDGET` | No | `12` | Most steps in one run. |
| `ACTION_LOOP_REPEAT_LIMIT` | No | `3` | Repeats of the same screen before a run stops. |
| `ACTION_STEP_TIMEOUT_SECONDS` | No | `15.0` | Time allowed for one step decision. |
| `ACTION_UNDERSTAND_TIMEOUT_SECONDS` | No | `6.0` | Time allowed to restate a request. |
| `ACTION_RUN_WALL_CLOCK_SECONDS` | No | `240.0` | Longest run. |

### Family Web (`family-web/.env.local`)

| Variable | Required | Default / Example | Purpose |
|---|---|---|---|
| `SAARTHI_API_URL` | Yes | `http://127.0.0.1:8000` | Backend FastAPI base URL used exclusively by the Next.js server-side proxy (`/api/[...path]`). |

### Android Gradle Build Properties (`mobile/android`)

Passed via `-P<property>=<value>` when building APKs:

- `saarthi.lanIp` — Adds a LAN IP to debug `network_security_config.xml` for Wi-Fi testing.
- `saarthi.ocrModelBaseUrl` — Optional download base URL for on-device PP-OCRv5 NCNN model packs.
- `saarthi.redactionEnginesAccepted` — Comma-separated accepted redaction engine tokens (empty by default).
- `saarthi.financialScreenPolicy` — `app`, `shadow` (default), or `screen`.

---

## CLI Tools & Operational Scripts

| Command | Purpose |
|---|---|
| `bash scripts/doctor.sh` (or `.\scripts\doctor.ps1`) | Checks Docker containers, `GROQ_API_KEY`, `/v1/health/live` & `/v1/health/ready`, and ADB reverse tunnels. |
| `.\scripts\dev_phone.ps1` | Continuously maintains `adb reverse tcp:8010` and `tcp:8000 -> tcp:8010` for USB-connected Android phones. |
| `python scripts/gen_models.py` | Regenerates Pydantic v2 (`backend/app/agent/schemas.py`) and Kotlin (`Models.kt`) contracts from `docs/schemas/*.json`. |
| `python scripts/import_recipes.py` | Imports curated JSON recipes into PostgreSQL `nav_*` tables. |
| `python scripts/import_seed.py` | Imports `saarthi_kb_seed_v1.json` (35 tasks / 82 OEM variants) into the Navigation KB. |
| `python scripts/reembed.py --batch-size 16` | Idempotently re-embeds `nav_destinations` after changing `EMBEDDING_MODEL` or `EMBEDDING_VERSION`. |
| `python scripts/promote_traces.py` | Promotes consented multi-install field traces into reviewable KB candidates. |
| `python scripts/latency_report.py` | Summarizes p50/p95 stage latencies from `logs/latency.jsonl`. |
| `python -I tools/app_crawler/crawl_app.py com.whatsapp backend/app/nav/app_maps/com.whatsapp.json` | Read-only BFS crawl of an unlocked USB-connected Android app via `adb` + `uiautomator`. |
| `python tools/app_crawler/sanitize_map.py` | Strips any potential personal names, phone numbers, or links from crawled maps. |
| `PYTHONPATH=. python -m tools.kb_verify.cli --mock --out-matrix eval/kb_coverage.md` | Runs host-side mock KB replay verification and generates coverage matrix. |
| `python tools/ocr/convert_ppocrv5.py` | Developer script to convert PP-OCRv5 models to NCNN format. |
| `python tools/detector/train_export_picodet.py` | Developer script to train/export Apache-2.0 PP-PicoDet UI detector models. |

---

## API Documentation

All API endpoints are versioned under `/v1` (except web pages `/`, `/family`, and `/family/pair`).

### Authentication Schemes

1. **Device JWT (`Authorization: Bearer <device_token>`):** Minted by `POST /v1/devices/register` (`HS256`, 30-day expiry, subject = `install_id`). Validated against active rows in `installs`. WebSocket endpoints accept `Authorization: Bearer <token>` header or `?token=<token>` query parameter.
2. **Caregiver Token (`X-Caregiver-Token: <token>`):** Issued once on `POST /v1/family/pair/claim` and stored only as a SHA-256 hash in `family_households`. Scopes access strictly to one `family_id`.
3. **Admin JWT (`Authorization: Bearer <admin_token>`):** Signed with `scope: "admin"` (`mint_admin_jwt`), required for KB curation, teach uploads, and verification results.

### Error Handling & Status Codes

Structured API errors follow `ErrorBody`:

```json
{
  "error": {
    "code": "SESSION_NOT_FOUND",
    "message": "Session not found",
    "retryable": false
  }
}
```

| HTTP Status | Error Code / Meaning |
|---|---|
| `400` | `INVALID_EVENT`, `INVALID_TEXT`, malformed WAV audio |
| `401` | `TOKEN_EXPIRED` (missing/expired/inactive Device JWT, invalid Caregiver/Admin token) |
| `403` | Forbidden (household mismatch, consent off, missing admin scope) |
| `404` | `SESSION_NOT_FOUND`, unknown pack/candidate/household |
| `409` | `STALE_EVENT` (`event_seq < last_event_seq`), promotion gate conflict, lesson pack disabled |
| `413` | Uploaded WAV clip exceeds `STT_MAX_AUDIO_BYTES` |
| `422` | Schema validation / PII detected in redacted payload / missing `disclosure_version` |
| `429` | `RATE_LIMITED` (daily STT/TTS/scam/vision cap, pairing claim limit, or upstream voice busy) |
| `503` | `UPSTREAM_UNAVAILABLE` (DB down on `/v1/health/ready` or all voice providers failed) |

### Health, Landing & Demo Preview

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/` | Public | Built-in HTML landing page and interactive WhatsApp demo preview. |
| `GET` | `/family` | Public | Built-in lightweight HTML Family View (includes demo household `demo_meena_sundar`). |
| `GET` | `/family/pair` | Public | QR pairing target page (`?code=<6-digit>`). |
| `GET` | `/v1/health/live` | Public | Fast process liveness probe (zero DB/network calls). |
| `GET` | `/v1/health/ready` | Public | Concurrent 1s readiness probes for `db`, `llm`, `stt`, `tts`, `embedder`, plus LLM metrics (`503` only if DB is down). |
| `GET` | `/v1/health` | Public | Alias for `/v1/health/ready`. |
| `GET` | `/v1/demo/status` | Public | Reports whether LLM/STT keys are configured and which app maps are loaded. |
| `POST` | `/v1/demo/plan` | Public | Previews guided steps for a WhatsApp text request (`{"text": "..."}`). |

### Devices, Preferences & Safety Config

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v1/devices/register` | Public | Registers an Android install (`platform`, `app_version`, `android_sdk`, `device_model`, `oem_family`, `locale`) and returns `install_id` + `device_token`. |
| `DELETE` | `/v1/devices/me` | Device JWT | Deletes the install, cascades sessions/preferences/consents, and purges trace logs and vision counters. |
| `DELETE` | `/v1/devices/me/data` | Device JWT | Alias for `DELETE /v1/devices/me`. |
| `GET` | `/v1/preferences` | Device JWT | Fetches user language, caption script, speech rate, guidance mode, and consent flags. |
| `PUT` | `/v1/preferences` | Device JWT | Updates user preferences (`language`, `caption_script`, `speech_rate`, `guidance_mode`, `echo_enabled`, `visual_fallback`, `share_contact_names`, `consent_trace`). |
| `GET` | `/v1/safety/config` | Public | Returns sorted `sensitive_packages`, `remote_access_packages`, and `sensitive_keywords` for local caching. |

### Voice (TTS & STT)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v1/voice/tts` | Device JWT | Synthesizes or retrieves cached TTS clip metadata (`text`, `language`, `speech_rate`, `voice: "daughter"\|"son"`), returning `audio_url`. |
| `POST` | `/v1/voice/tts/stream` | Device JWT | Streams raw `16 kHz` mono PCM16 (`audio/L16;rate=16000;channels=1`) clause-by-clause for low time-to-first-audio. |
| `POST` | `/v1/voice/tts/wav` | Device JWT | Returns a complete WAV clip (`audio/wav`, up to `2500` chars) in any of the 6 languages with `daughter` or `son` persona. |
| `POST` | `/v1/voice/ack` | Device JWT | Streams a pre-warmed short acknowledgement clip in the user's language (`{"language": "ta"}`). |
| `GET` | `/v1/voice/tts/{cache_key}.pcm` | Public | Serves a cached PCM clip with immutable `Cache-Control` headers. |
| `POST` | `/v1/voice/transcribe` | Device JWT | Batch WAV speech-to-text (`?language=ta`). Accepts raw `RIFF` WAV body (16 kHz mono PCM16); audio is never persisted. |
| `WS` | `/v1/voice/listen` | Device JWT (header or `?token=`) | Streaming STT for one turn. Client sends binary PCM16 frames and `{"type": "end"}`; server emits `partial` and `final` JSON messages echoing `turn_id`. |

### Guided Sessions, Streaming & Circle-to-Ask

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v1/sessions` | Device JWT | Starts a new guidance session (`entry_point`, `ui_locale`, `oem_family`, `os_skin`, `os_build`). Returns `session_id` and `prefs`. |
| `POST` | `/v1/sessions/{session_id}/events` | Device JWT | Processes a single sequenced event (`UTTERANCE`, `SCREEN_CHANGED`, `CONTROL`, `USER_IDLE`, `SENSITIVE`) through the LangGraph agent. Idempotent on duplicate `event_seq`. |
| `POST` | `/v1/sessions/{session_id}/recover` | Device JWT | Deterministic Guided Mode recovery when an expected target is missing on screen. |
| `GET` | `/v1/sessions/{session_id}/nav-graph` | Device JWT | Downloads a compact `NavGraphSubset` for `?package=...` to support on-device rerouting. |
| `POST` | `/v1/sessions/{session_id}/divergence` | Device JWT | Submits a zero-PII step divergence report for self-healing KB review. |
| `POST` | `/v1/sessions/{session_id}/action` | Device JWT | Action Mode messages (`action_start`, `action_result`, `action_control`). Returns the next step, a confirmation request or the result. |
| `POST` | `/v1/sessions/{session_id}/ask` | Device JWT | Answers a question during a guide. Never returns actions or coordinates. |
| `POST` | `/v1/sessions/{session_id}/circle-ask` | Device JWT | Explains a circled/selected on-screen element using accessibility context (and redacted image only if Cloud Vision consent + policy gates pass). |
| `POST` | `/v1/sessions/{session_id}/end` | Device JWT | Ends a session, removes checkpoints, and evicts session state from Redis/memory. |
| `WS` | `/v1/sessions/{session_id}/stream` | Device JWT (header or `?token=`) | Persistent bidirectional session stream supporting `utterance`, `screen_snapshot`, `screen_diff`, `tap_observed`, plan-ahead async verification, and 800 ms slow-turn fillers. |

### Selective Cloud Vision & Grounding

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/v1/vision/consent` | Device JWT | Reads Cloud Vision consent state and server `cloud_enabled` status. |
| `PUT` | `/v1/vision/consent` | Device JWT | Grants (requiring `disclosure_version`) or revokes Cloud Vision consent. |
| `POST` | `/v1/sessions/{session_id}/vision/ground` | Device JWT | Gemini 4 Hydrogen state-aware visual grounding: redacted crop -> validated target proposal or abstention. |
| `POST` | `/v1/sessions/{session_id}/vision/select` | Device JWT | Groq multimodal fallback selecting one device-supplied candidate ID (disabled when `VISION_GROQ_FALLBACK_ENABLED=false`). |
| `POST` | `/v1/sessions/{session_id}/vision/research` | Device JWT | Text-only Google Search grounding for external app-navigation context (`GEMINI_SEARCH_ENABLED=true`). |

### Scam Shield (Tier 2)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v1/scam/check` | Device JWT | Classifies an `UNSURE` Tier-1 redacted message (`redacted_text`, `source`, `tier1_score`, `lang`) into a closed scam enum (`otp`, `kyc`, `prize`, `digital_arrest`, `remote_access`, `upi_collect`, `phishing_link`, or `null`). |

### Family Link, Companion Events, Medicines, Memory & Lesson Packs

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/v1/family/pair/create` | Device JWT | Creates a household (or new 6-digit pairing code) when `consent_family_status=true`. |
| `POST` | `/v1/family/pair/claim` | Public (rate-limited) | Exchanges a 6-digit `pairing_code` for a `family_id` and `caregiver_token`. |
| `POST` | `/v1/family/pair/revoke` | Device JWT | Revokes all caregivers, deletes reminders/events/tasks/letters, and wipes the server Context Engine copy. |
| `GET` | `/v1/family/pair/members` | Device JWT | Lists linked family members for the phone's household. |
| `POST` | `/v1/family/pair/members/{member_id}/remove` | Device JWT | Removes a single linked family member from the phone. |
| `POST` | `/v1/family/reminders/outcome` | Device JWT | Syncs a local medicine reminder status (`due`, `taken`, `skipped`, `snoozed`). |
| `GET` | `/v1/family/poke/poll` | Device JWT | Polls pending caregiver "Remind now" pokes, offered tasks, family contact numbers, and queued family medicines. |
| `POST` | `/v1/family/{family_id}/events` | Device JWT | Ingests a structured, free-text-free `CompanionEvent` (doses, scam alerts, lessons, health red flags). |
| `POST` | `/v1/family/phone/tasks/{task_id}/answer` | Device JWT | Reports elder response (`accepted`, `declined`, `done`) to a family-offered guided lesson. |
| `POST` | `/v1/family/phone/setup` | Device JWT | Reports closed yes/no onboarding setup ticks from the phone. |
| `POST` | `/v1/family/phone/medicines` | Device JWT | Syncs the phone's saved medicine list (names, times, purpose; no notes) when sharing is enabled. |
| `POST` | `/v1/family/phone/memory/consent` | Device JWT | Toggles `memory_family_share`; turning OFF wipes the server Context Engine SQLite file. |
| `POST` | `/v1/family/phone/memory/sync` | Device JWT | Syncs allowed structured memory items (`person`, `doctor`, `medication`, `condition`, `place`, `routine`, `preference`, `fact`). |
| `GET` | `/v1/family/phone/experts` | Device JWT | Returns enabled Lesson Packs for the household. |
| `POST` | `/v1/family/phone/experts/{name}/used` | Device JWT | Increments usage counter for an enabled Lesson Pack. |
| `GET` | `/v1/family/{family_id}/day` | Caregiver Token | Daily summary: member stats, dose rings, aggregate task categories, safety alert counts. |
| `GET` | `/v1/family/{family_id}/brief` | Caregiver Token | Template-generated daily brief in `?lang=en\|ta\|hi\|kn\|te\|ml`. |
| `GET` | `/v1/family/{family_id}/events` | Caregiver Token | Paginated companion event history (`?since=...`, `?before=...`). |
| `GET` | `/v1/family/{family_id}/stream` | Caregiver Token | Live Server-Sent Events (`text/event-stream`) feed of family-visible events. |
| `POST` | `/v1/family/{family_id}/remind-now` | Caregiver Token | Queues a gentle medicine check-in poke for the elder's phone. |
| `POST` | `/v1/family/{family_id}/profile` | Caregiver Token | Updates caregiver display name, relation, and preferred language. |
| `POST` | `/v1/family/{family_id}/contact-number` | Caregiver Token | Sends caregiver's phone number once so the phone can save it for `"call my son/daughter"`. |
| `GET` | `/v1/family/{family_id}/members` | Caregiver Token | Lists caregivers following the household. |
| `POST` | `/v1/family/{family_id}/leave` | Caregiver Token | Removes the calling caregiver's own token from the household. |
| `GET` | `/v1/family/{family_id}/skills` | Caregiver Token | Lists localized Starter Curriculum skills available to offer as lessons. |
| `POST` / `GET` | `/v1/family/{family_id}/tasks` | Caregiver Token | Offers a guided skill lesson to the parent or lists recent offered tasks and outcomes. |
| `POST` | `/v1/family/{family_id}/ask` | Caregiver Token | Answers caregiver questions strictly from the household's structured day records, citing row IDs. |
| `GET` | `/v1/family/{family_id}/letters` | Caregiver Token | Returns stored daily letters rendered in the caregiver's language. |
| `GET` | `/v1/family/{family_id}/nudges` | Caregiver Token | Returns evidence-backed caregiver nudges (e.g., missed doses, repeated lessons). |
| `GET` | `/v1/family/{family_id}/setup` | Caregiver Token | Reads onboarding setup completion ticks reported by the phone. |
| `POST` | `/v1/family/{family_id}/medicine` | Caregiver Token | Relays a new/edited medicine reminder to the phone (collected on next poll). |
| `GET` | `/v1/family/{family_id}/medicines` | Caregiver Token | Lists medicines currently saved on the elder's phone. |
| `GET` | `/v1/family/{family_id}/memory` | Caregiver Token | Lists shared structured memory items (`?kind=...`). |
| `DELETE` | `/v1/family/{family_id}/memory/{fact_id}` | Caregiver Token | Hides a shared memory fact (`personal:<id>` or `household:<id>`). |
| `GET` | `/v1/family/{family_id}/memory/graph` | Caregiver Token | Returns nodes and edges for the caregiver force-directed Memory Graph. |
| `GET` | `/v1/family/{family_id}/context-traces` | Caregiver Token | Returns recent Context Engine retrieval traces ("Context X-ray"). |
| `GET` | `/v1/family/{family_id}/experts` | Caregiver Token | Lists available Lesson Packs (`ride`, `youtube`) and toggle/usage state. |
| `GET` / `PUT` | `/v1/family/{family_id}/experts/{name}` | Caregiver Token | Fetches pack details or enables/disables a Lesson Pack for the household. |
| `GET` | `/v1/family/{family_id}/experts/{name}/uses` | Caregiver Token | Returns usage count for a specific Lesson Pack. |
| `POST` | `/v1/family/{family_id}/experts/draft` | Caregiver Token | Validates and generates a draft YAML Lesson Pack via Expert Maker (never auto-published). |

### Navigation KB & Admin Curation

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/v1/nav/packs` | Public | Lists offline Memory Pack manifests or downloads a specific app pack (`?package=...`) with SHA-256 `ETag` and `304 Not Modified` support. |
| `GET` | `/v1/nav/graph-subset` | Device JWT | Deprecated alias for `GET /v1/sessions/{id}/nav-graph`. |
| `GET` | `/v1/nav/candidates` | Public | Lists KB destinations awaiting review (`needs_review=true`) with promotion gate blockers. |
| `POST` | `/v1/nav/candidates/{dest_id}/approve` | Admin JWT | Approves a candidate destination after verifying strict promotion gates. |
| `PATCH` | `/v1/nav/candidates/{dest_id}` | Admin JWT | Edits breadcrumb, multilingual descriptions, or `done_when` labels (PII-checked). |
| `POST` | `/v1/nav/candidates/{dest_id}/split` | Admin JWT | Clones a candidate for a specific OEM, version range, or system language. |
| `POST` | `/v1/nav/candidates/{dest_id}/reject` | Admin JWT | Marks a candidate destination as `rejected`. |
| `GET` | `/v1/nav/admin-ui` | Admin JWT | Lightweight HTML review queue (returns `404` in `production`). |
| `POST` | `/v1/nav/teach` | Admin JWT | Uploads and merges a Teach Mode recording into the Navigation KB. |
| `POST` | `/v1/nav/verify-results` | Admin JWT | Records host-side KB replay verification outcomes and updates pass/fail counters. |

---

## Database Architecture

Saarthi uses **PostgreSQL 16 + `pgvector`** for relational and vector persistence (with transparent `SQLite + aiosqlite` compatibility for unit tests), optional **Redis** for hot session state, a **per-household SQLite Context Engine** for opt-in family memory graphs, and **on-device SQLite** on Android for local personal memory.

### PostgreSQL Schema (`backend/app/db/models.py`)

#### Core Device, Session & Quota Tables
- `installs`: Registered Android devices (`install_id` PK, `app_version`, `android_sdk`, `device_model`, `status`).
- `preferences`: Per-install UI/voice settings and consent flags (`language`, `caption_script`, `speech_rate`, `guidance_mode`, `echo_enabled`, `visual_fallback`, `share_contact_names`, `consent_trace`).
- `consents`: Versioned audit trail of granted/revoked consent records (`(install_id, consent_type, version)` composite PK).
- `sessions`: Active and historical guidance sessions (`session_id` PK, `entry_point`, `outcome`, `last_event_seq`, `last_response_json`).
- `task_runs` & `step_events`: Aggregate task telemetry (`intent`, `app_package`, `recipe_id`, `steps_total`, `steps_completed`, `recoveries`, `replans`, `duration_ms`, `outcome`) and step-level timing records.
- `langgraph_checkpoints`: Serialized LangGraph `SessionState` checkpoints keyed by `session_id` (deleted on session end).
- `usage_voice`: Daily per-install voice quota accounting (`(install_id, day)` PK, `stt_seconds`, `tts_chars`, `utterances`, `fallbacks`).
- `vision_consent` & `vision_usage`: Dedicated Cloud Vision consent record (`disclosure_version`, `granted_at`, `revoked_at`) and IST-daily escalation/token/cost counters (`scope`: `global` | `install` | `task`).

#### Navigation Knowledge Base & Self-Healing Memory Tables
- `nav_apps`: App version/OEM/locale partitions (`(package, version_range, oem, system_lang)` unique).
- `nav_screens`: Known UI screens with exact `signature`, `fuzzy_fingerprint`, `breadcrumb`, `page_key`, `is_sensitive`, and verification timestamps.
- `nav_elements`: Normalized UI controls per screen (`selector_key`, `resource_id`, `text_en`/`text_ta`/`text_hi`, `content_desc`, `selectors_json`, `control_kind`).
- `nav_edges`: Directed navigation transitions (`from_signature -> to_signature`) with `target_json`, `step_type`, `expected_after_json`, `label_variants_json`, and `verified_count`/`fail_count`.
- `nav_destinations`: Goal destinations with multilingual `descriptions_json`, `EmbeddingVector(768)` (`pgvector`), `embedding_model`/`embedding_version`, `evidence`, `replay_pass_count`/`fail_count`, and `needs_review` workflow state.
- `nav_subtasks` & `nav_element_knowledge`: Page-scoped subtasks and semantic control descriptions.
- `nav_task_memory`: Multi-install learned task routes with `EmbeddingVector(768)` and promotion status (`candidate` -> `active`).
- `trace_logs`, `nav_teach_recordings`, `nav_verify_runs`: Consented anonymized field traces, divergence reports, Teach Mode recordings, and automated replay verification audit logs.

#### Family Companion Tables
- `family_households`: Household link (`family_id` PK, unique `install_id`, `elder_name`, `elder_age`, 6-digit `pairing_code`, `caregiver_token_hash`, multi-member `caregivers` JSON list, `consent_family_status`, `consent_memory_share`, `pending_poke_label`, `pending_contact_number`, `pending_medicines`, `medicine_list`, `expert_settings`, `setup_steps`).
- `family_reminders`: Synced medicine dose ring statuses (`family_id`, `label`, `scheduled_hhmm`, `status`).
- `family_tasks`: Family-offered Starter Curriculum lessons (`task_id`, `household_id`, `skill_id`, `status`).
- `family_letters`: End-of-day IST template counts (`(family_id, day)` unique) rendered in each caregiver's language.
- `safety_events`: Structured derived events (`id`, `household_id`, `ts`, `kind`, `severity`, `summary_key`, `params` JSONB, `family_visible`). Never stores raw messages, transcripts, or phone numbers.

### Entity-Relationship Diagram

```mermaid
erDiagram
    installs ||--o| preferences : has
    installs ||--o{ consents : records
    installs ||--o{ sessions : starts
    installs ||--o{ usage_voice : tracks
    installs ||--o| vision_consent : grants
    installs ||--o| family_households : pairs

    sessions ||--o{ task_runs : executes
    sessions ||--o| langgraph_checkpoints : persists
    task_runs ||--o{ step_events : logs

    nav_apps ||--o{ nav_screens : contains
    nav_apps ||--o{ nav_elements : owns
    nav_apps ||--o{ nav_edges : connects
    nav_apps ||--o{ nav_destinations : indexes
    nav_screens ||--o{ nav_elements : displays
    nav_elements ||--o{ nav_edges : targets

    family_households ||--o{ family_reminders : tracks
    family_households ||--o{ family_tasks : offers
    family_households ||--o{ family_letters : summarizes
    family_households ||--o{ safety_events : emits
```

### Database Migrations

Schema evolution is managed with **Alembic** (`backend/alembic.ini`, `backend/app/db/alembic/versions/`), currently at **18 revisions** (`0001_baseline` through `0018_family_medicine_list`), covering pgvector embedding versioning, fuzzy fingerprints, trace logging, app memory, KB fill, safety events, and all Family Link companion extensions.

```bash
cd backend
alembic upgrade head      # Apply all migrations
alembic current           # Inspect active revision
```

For quick local development, `init_db()` in `backend/app/db/database.py` also ensures extensions, tables, and additive columns exist idempotently on startup.

---

## Production Migration Checklist

```bash
# 1. Apply Alembic database migrations before routing traffic
cd backend && alembic upgrade head

# 2. Re-embed KB destinations if EMBEDDING_MODEL or EMBEDDING_VERSION changed
python ../scripts/reembed.py --batch-size 16

# 3. Build production backend image
docker build -t asia-south1-docker.pkg.dev/$PROJECT_ID/saarthi/backend:latest ./backend
```

---

## Troubleshooting

### Backend & Docker Issues

- **Server shows `"Key not set"` on `http://localhost:8000`:**
  - Either set `GROQ_API_KEY` (or `GEMINI_API_KEY` with `LLM_PROVIDER=gemini`) in `.env`, or run keyless demo mode with `SAARTHI_MOCK=1 docker compose up --build`.
- **PostgreSQL connection fails on startup (`init_db_retry`):**
  - Ensure Docker Postgres is healthy (`docker compose ps`) and `DATABASE_URL` uses `postgresql+asyncpg://...`. Wait for the built-in exponential backoff retries to finish or run `bash scripts/doctor.sh`.
- **Alembic migration mismatch on an existing local DB:**
  - Run `cd backend && alembic upgrade head`. For a clean local Docker dev reset, run `docker compose down -v && docker compose up --build`.

### LLM, Voice & Vision Failures

- **HTTP 429 / "Helper is busy right now":**
  - `GroqLLMClient` automatically enters per-model cooldown and fails over to `LLM_FAST_FALLBACKS` / `LLM_REASONING_FALLBACKS`. Verify your Groq tier limits or switch text reasoning to Gemini (`LLM_PROVIDER=gemini` with `GEMINI_API_KEY`).
- **Tamil or regional Indic speech-to-text accuracy is low:**
  - Ensure `SARVAM_API_KEY` is configured (`STT_PROVIDER_ORDER=sarvam,elevenlabs`, `SARVAM_STT_MODEL=saaras:v4`, `SARVAM_STT_MODE=codemix`).
- **Cloud Vision endpoints return a refusal reason (`cloud_disabled`, `consent_missing`, `redaction_engine_not_allowed`):**
  - This is expected fail-closed behavior. Cloud vision requires `VISION_CLOUD_ENABLED=true`, `PUT /v1/vision/consent` with `disclosure_version >= 2026-12-13`, and a verified engine token in both `VISION_REDACTION_ENGINES_ALLOWED` and Gradle `-Psaarthi.redactionEnginesAccepted`.

### Android & USB Device Issues

- **Phone cannot reach the local backend over USB:**
  - Run `.\scripts\dev_phone.ps1` (Windows) or `adb reverse tcp:8010 tcp:8010 && adb reverse tcp:8000 tcp:8010`, then verify with `bash scripts/doctor.sh`.
- **Android native build fails downloading NCNN:**
  - Gradle downloads `ncnn-20261020-android.zip` from GitHub Releases and verifies its SHA-256 checksum into `~/.gradle/saarthi-cache/`. Ensure outbound internet access on first build and CMake `3.22.1` + Android NDK installed via Android Studio SDK Manager.
- **Overlay does not appear or Accessibility Service stops on Xiaomi/Samsung/OEM phones:**
  - Grant **Display over other apps** (`SYSTEM_ALERT_WINDOW`), enable **Saarthi Accessibility Service**, and disable OEM battery optimization for Saarthi. Apps protected by Android App Lock must be unlocked before Saarthi can read their UI tree.
