<div align="center">

<!-- Replace placeholder with hosted project logo asset when available -->
<!-- <img src="docs/assets/saarthi-logo.png" alt="Saarthi AI Logo" width="140" /> -->

# Saarthi AI

**Voice-First, Guide-Only Android Companion and Family Care Platform for Elderly and First-Time Smartphone Users**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](backend/pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?logo=fastapi&logoColor=white)](backend/pyproject.toml)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent-1C3C3C)](backend/app/agent/graph.py)
[![Flutter](https://img.shields.io/badge/Flutter-3.x-02569B?logo=flutter&logoColor=white)](mobile/pubspec.yaml)
[![Kotlin](https://img.shields.io/badge/Android-Kotlin%20%2B%20C%2B%2B%20NCNN-7F52FF?logo=kotlin&logoColor=white)](mobile/android/app/build.gradle.kts)
[![Next.js 16](https://img.shields.io/badge/Family%20Web-Next.js%2016-000000?logo=next.js&logoColor=white)](family-web/package.json)
[![PostgreSQL 16 + pgvector](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791?logo=postgresql&logoColor=white)](docker-compose.yml)

</div>

---

Saarthi AI helps first-time and elderly smartphone users in India navigate everyday Android apps independently through spoken instructions and live visual guidance across **six Indian languages** (English, Tamil, Hindi, Kannada, Telugu, and Malayalam). Users speak naturally in their own language or code-mixed speech; Saarthi plans a grounded step-by-step route, floats a calm instruction card with a highlight box directly over the target app, verifies every tap on-device, and recovers gracefully when the user lands on an unexpected screen.

Crucially, **Saarthi teaches and never takes over**: the user performs every physical tap. Automated UI-driving accessibility calls (`performAction`, `dispatchGesture`, `performGlobalAction`) are strictly prohibited in production Android builds and enforced automatically in CI. Alongside guided navigation, Saarthi includes an on-device **Scam Shield**, offline **Medicine Reminders** with health red-flag detection, **Circle-to-Ask** screen explanations, **local personal memory**, and an opt-in, privacy-preserving **Family Caregiver Web Dashboard** (`family-web/`).

### Demo Video & Project Showcase

[![Watch Saarthi AI Demo on YouTube](https://img.youtube.com/vi/Vfgu36nvVhE/hqdefault.jpg)](https://www.youtube.com/watch?v=Vfgu36nvVhE)

- **Demo Video (Real Android Device):** [Watch on YouTube](https://www.youtube.com/watch?v=Vfgu36nvVhE)
- **Authors:** P Dakshin Raj, SH Nihil Mukkesh, Shreraam P J
- **Screenshots / Architecture Preview Placeholder:** Add hosted screenshots of the Android floating spotlight overlay, Flutter home screen, and `family-web` caregiver dashboard here when publishing releases.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation and Setup](#installation-and-setup)
- [Environment Variables](#environment-variables)
- [Application Execution](#application-execution)
- [API Documentation](#api-documentation)
- [Database Architecture](#database-architecture)
- [AI/ML Architecture](#aiml-architecture)
- [Usage Examples](#usage-examples)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License and Acknowledgements](#license-and-acknowledgements)

---

## Project Overview

### Problem Statement

Millions of older adults and first-time smartphone users in India struggle with everyday digital tasks—placing a WhatsApp call, enlarging system or app text, toggling Wi-Fi, checking messages safely, or managing daily medicine schedules. Existing help options fail them in three ways:

1. **Static English tutorials** (text articles or YouTube videos) rarely match the user's OEM Android skin (Samsung One UI, Xiaomi MIUI/HyperOS, Pixel/AOSP) or current screen state.
2. **Remote takeover or family members doing the task for them** removes agency, creates dependency, and prevents learning.
3. **Digital safety risks**—including KYC/OTP scams, digital-arrest impersonation, remote-access trojans (AnyDesk, TeamViewer), and accidental taps on banking/UPI screens—disproportionately target older adults.

### Proposed Solution

Saarthi combines a **Guide-Mode-Only Android Accessibility and Overlay Engine** with a **FastAPI + LangGraph Cloud Backend** and a **Next.js Family Companion Portal**:

- **Voice-First Multilingual Guidance:** Users speak naturally in English, Tamil, Hindi, Kannada, Telugu, or Malayalam (including code-mixed speech such as Tanglish or Hinglish).
- **Grounded, Deterministic-First Planning:** Instead of blindly hallucinating UI steps, Saarthi resolves routes through safe Android Settings shortcuts, read-only crawled app maps, a PostgreSQL + pgvector navigation knowledge base, learned route memory, and finally a compact live-screen agent.
- **Verified Step-by-Step Overlay:** On-device Android code highlights the exact control, tracks live element bounds, detects blocking popups, verifies progress after each tap, and highlights the Back button if the user takes a wrong turn.
- **Privacy-First Daily Companion:** Works alongside the user for medicine check-ins, scam message screening, on-device memory ("call my son"), and opt-in family visibility without ever sharing chat contents, transcripts, or live screen captures.

### Project Objectives

- Enable independent smartphone use while keeping the human in full physical control of every tap.
- Deliver low-latency voice interaction and readable, WCAG-conscious typography across six Indian scripts using bundled Noto Sans fonts.
- Enforce hard privacy and safety boundaries by construction (on-device PII redaction, banking/payment holds, zero SMS permissions in release builds, opt-in family telemetry without free-text leakage).
- Support zero-key local evaluation and demos via `SAARTHI_MOCK=1`.

### Target Audience

- **Primary Users:** Elderly and first-time Android smartphone users in India navigating everyday communication, settings, media, and health routines.
- **Secondary Users:** Remote family caregivers checking medicine adherence, sending safe guided lessons, and receiving high-signal scam or missed-dose alerts via the web dashboard.
- **Developers & Accessibility Researchers:** Engineers building safe UI-grounding agents, multilingual Indic voice pipelines, or privacy-preserving on-device perception stacks.

### Real-World Applications

- Independent daily smartphone operation (WhatsApp, Android Settings, YouTube, Google Maps, Phone/Contacts).
- Guided digital literacy through a 15-task Starter Curriculum with adaptive fading hints.
- Proactive scam defense against OTP theft, fake KYC links, UPI collect traps, and remote-access social engineering.
- Offline-capable medication reminders with caregiver adherence rings and gentle "Remind now" nudges.

---

## Key Features

### Core Implemented Features

- **Guide-Only Visual Overlay & Verified Step Engine (`mobile/android/.../overlay/`, `resolve/`, `session/`):**
  - Renders a draggable floating orb, high-contrast step instruction card (positioned away from bottom navigation bars and target bounds), gold spotlight highlight, and completion celebration view.
  - Tracks element geometry live (`LiveBoundsTracker`), verifies tap attribution (`ClickAttributor`) and postconditions (`PostconditionEvaluator`, `PathVerifier`), detects modal/permission blockers (`BlockerDetector`), and guides Back-button recovery (`BackNavigation`).
  - Strictly bans automated UI taps (`performAction`, `dispatchGesture`, `performGlobalAction`) in production builds.
- **Six-Language Indic Support & Bundled Typography:**
  - Full UI, voice, and caption support for **English (`en`)**, **Tamil (`ta`, `ta_mixed`)**, **Hindi (`hi`)**, **Kannada (`kn`)**, **Telugu (`te`)**, and **Malayalam (`ml`)**.
  - Ships OFL-1.1 **Noto Sans** regular and bold fonts for Latin, Tamil, Devanagari, Kannada, Telugu, and Malayalam, shared between Flutter and native Kotlin overlays (`SaarthiFonts.kt`).
  - Per-turn spoken script detection (`spoken_language.py`) replies in the script spoken for that turn while keeping saved preferences intact.
- **Neural Voice Pipeline (`backend/app/integrations/voice/`, `mobile/.../voice/`):**
  - **TTS:** Primary **Sarvam AI Bulbul V4** (`bulbul:v4-flash`) with selectable **Daughter (`Ishita`)** and **Son (`Manan`)** voice personas across all 6 languages; **ElevenLabs** (`eleven_multilingual_v2` / `eleven_flash_v2_5`) automatic fallback; clause-level PCM streaming (`16 kHz` mono s16le), SHA-256 disk cache (`500 MB` default), startup pre-warming of acknowledgement/celebration lines, and on-device Android TTS fallback.
  - **STT:** Primary **Sarvam Saaras V4** (`saaras:v4`, `codemix` mode) + **ElevenLabs Scribe** (`scribe_v1`) fallback via both batch WAV upload (`POST /v1/voice/transcribe`) and WebSocket streaming (`WS /v1/voice/listen`), plus on-device `DeviceSpeechRecognizer` fallback, quick-reply control grammar (`ControlGrammar.kt`), and optional voice barge-in (`BargeInDetector.kt`, default OFF).
- **Deterministic-First Multi-Layer Navigation Planner (`backend/app/agent/`, `backend/app/nav/`):**
  - Combines deterministic `SafeIntentShortcuts` (direct Android Settings / app launch), read-only crawled app maps (`com.whatsapp.json`, 14 pages), PostgreSQL + `pgvector` Navigation KB (35 seeded tasks / 82 OEM variants across 8 packages + 5 curated recipes), learned task memory (`nav_task_memory`), and a live single-step screen agent.
  - Ships compact offline Memory Packs (`GET /v1/nav/packs`) with `ETag`/`304` caching and local app graph subsets (`GET /v1/sessions/{id}/nav-graph`) for on-device rerouting.
- **Teaching Layer & 15-Task Starter Curriculum (`starter_curriculum.py`, `TeachingHintPolicy.kt`):**
  - Explains *why* each step matters (`why_this_step`), progressively fades hints as the user demonstrates mastery (`FullHint -> ReducedHint -> ConfidentNudge`), and provides 15 verified safe-practice skills grouped into *Everyday Basics*, *Family & Media*, and *Staying Safe*.
- **On-Device Perception & Privacy-Gated Visual Grounding (`mobile/.../perception/`, `backend/app/vision/`):**
  - Combines Accessibility tree normalization and container merging (`ScreenNormalizer.kt`, `SnapshotBuilder.kt`) with an on-device **C++ JNI Tencent NCNN** native library (`saarthi_ocr_jni.cpp`) running **PP-OCRv5** text detection/recognition (`PpOcrV5Engine.kt`).
  - Supports **Selective Cloud Vision** (disabled by default via `VISION_CLOUD_ENABLED=false`) requiring explicit consent (`GET/PUT /v1/vision/consent`), on-device risk classification (`ScreenRiskClassifier.kt`), pixel redaction (`ScreenshotRedactor.kt`), exact redaction engine allowlisting, and server-side decoded-JPEG pixel re-verification (`redaction_verify.py`).
  - Integrates **Gemini 4 Hydrogen** (`gemini-4-hydrogen`) for state-aware visual grounding (`POST /v1/sessions/{id}/vision/ground`) and optional Google Search context (`POST /v1/sessions/{id}/vision/research`), plus Groq vision candidate selection (`POST /v1/sessions/{id}/vision/select`).
- **Circle-to-Ask (`mobile/.../circle/`, `POST /v1/sessions/{id}/circle-ask`):**
  - Lets the user circle or tap an unfamiliar button or text element on any screen to receive a short, jargon-free spoken and captioned explanation.
- **Scam Shield (`mobile/.../companion/scam/`, `backend/app/companion/scam/`):**
  - **Tier 1 (On-Device, Zero Latency):** Deterministic rule engine (`ScamRuleEngine.kt`) evaluating shared text (`ShareCheckActivity`), visible screen content, and consent-gated allowlisted app notifications (`NotificationIntake.kt`, no `NotificationListenerService` or `RECEIVE_SMS`), plus active phone-call and remote-access app monitoring (`ScamGuard.kt`, `RemoteAccessTracker.kt`).
  - **Tier 2 (Cloud Fallback):** Structured Groq fast-tier classifier (`POST /v1/scam/check`) invoked only for `UNSURE` Tier-1 verdicts using redacted text, returning a closed scam category enum (`otp`, `kyc`, `prize`, `digital_arrest`, `remote_access`, `upi_collect`, `phishing_link`, or `none`).
- **Offline Medicine Reminders & Health Red-Flag Guard (`mobile/.../companion/med/`, `mobile/lib/companion/med/`):**
  - Local `AlarmManager`-backed schedule (`ReminderEngine.kt`, `MedReminderActivity.kt`) that works fully offline, supports voice `"Taken"` confirmation (`MedQuestionRouter.kt`), snooze (`15 min`, max 2), repeat alerts (3x), and missed-dose escalation (`T+40 min`).
  - `RedFlagDetector.kt` detects urgent health symptoms in speech and presents a full-screen card offering dial-prefill (`ACTION_DIAL`, never `ACTION_CALL`) after user confirmation.
- **Local Personal Memory & Opt-In Family Context Engine (`mobile/.../companion/memory/`, `backend/app/companion/context_engine/`):**
  - Stores people, relations, doctors, medicines, places, and routines locally in SQLite on the phone (`SqliteMemoryRepository.kt`) to resolve requests like `"call my son"`.
  - When the user enables `memory_family_share`, syncs PII-filtered facts into a per-household SQLite Context Engine (`data/context/<family_id>/<install_id>.db`) powering the caregiver Memory Graph and Context Traces X-ray. Turning consent off or revoking pairing wipes the server copy.
- **Family Caregiver Web Portal (`family-web/` + Built-in `/family` Fallback):**
  - Standalone **Next.js 16** caregiver app with a same-origin allowlisted API proxy (`/api/[...path]`), multi-parent switcher, QR/6-digit code pairing (`/pair`), daily status & dose rings (`/today`, `/parent/[id]`), live SSE event alerts (`/alerts`), medicine list & family medicine relay (`/medicines`), safe lesson offers (`/lessons`), Lesson Packs & Expert Maker (`/lessons/packs`, shipping `ride.yaml` and `youtube.yaml`), record-grounded Q&A (`/ask`), daily letters (`/letters`), force-directed memory graph (`/memory`, `/remembers`), history (`/history`), and caregiver settings (`/settings`).
  - Built-in lightweight HTML dashboard at `GET /family` (with seeded demo household `demo_meena_sundar`) and landing preview page at `GET /`.
- **Optional Elder Home Launcher (`mobile/.../launcher/LauncherActivity.kt`):**
  - Simplified high-legibility Android HOME launcher grid for older users.
- **Keyless Mock Mode (`SAARTHI_MOCK=1`):**
  - Deterministic stub LLM (`app/llm/stub.py`) enabling full local startup, demos, and automated testing without external API keys.

### Experimental, Gated, and Planned Features

To distinguish production-ready capabilities from gated or future work:

| Feature | Status | Details |
|---|---|---|
| **Learned UI Region Detector (PP-PicoDet)** | Experimental / Gated OFF | Training/export pipeline (`tools/detector/train_export_picodet.py`) and Android post-processor (`PicoDetPostProcessor.kt`) are implemented, but `PerceptionFeatureFlags.learnedDetectorEnabled` defaults to `false` until held-out recall beats heuristics with zero false-highlight increase. |
| **Selective Cloud Vision Uploads** | Gated OFF by default | Code and privacy verification are implemented (`backend/app/vision/`), but `VISION_CLOUD_ENABLED=false` and empty `VISION_REDACTION_ENGINES_ALLOWED` keep uploads disabled until an on-device redaction engine hash passes device privacy qualification. |
| **Screen-Level Financial Policy** | Shadow / Gated | `SAFETY_FINANCIAL_SCREEN_POLICY` defaults to `"app"` on the server (whole-app hold) and `"shadow"` on Android while gathering classification metrics before enabling `"screen"` mode. |
| **Maga Mode (`maga` Android build type / `SAARTHI_MAGA_MODE=1`)** | Experimental / Isolated | Tier-C build type isolated in `mobile/android/app/src/maga/` and guarded behind `SAARTHI_MAGA_MODE=false`. Never compiled into `release` or `demo` APKs. |
| **Voice Barge-In (`BargeInDetector`)** | Implemented / Default OFF | Unit-tested on Android, disabled by default pending real-device acoustic threshold tuning. |
| **Camera "What is this?" (`camera_reading`)** | Planned | Consent key exists in `ConsentStore.kt`; camera capture and explanation workflow is not yet implemented. |
| **Always-On Wake Word** | Deferred | Deferred pending battery, privacy, and model-licensing decisions. |
| **Proactive Routine Offers / Photo Search / Media Controls** | Deferred / Blocked | Tracked in [docs/companion/MAGA_MIGRATION_TRACKER.md](docs/companion/MAGA_MIGRATION_TRACKER.md). |
| **Indic Native Copy Review (`ta`, `hi`, `kn`, `te`, `ml`)** | Ongoing | All six languages are functional end-to-end; native linguistic review of templates and celebration strings is tracked in code comments. |

---

## System Architecture

### High-Level Architecture

Saarthi uses a split edge-and-cloud architecture: **privacy-critical perception, redaction, tap verification, overlays, medicine alarms, and local memory stay on the Android phone**, while **multilingual speech synthesis/transcription, LangGraph reasoning, pgvector navigation search, visual grounding, and family sync run on the FastAPI backend**.

```mermaid
flowchart LR
    User(("Elderly User"))
    Caregiver(("Family Caregiver"))

    subgraph Phone["Android Device (Guide-Mode Only)"]
        Flutter["Flutter App<br/>Home · Chat · Curriculum · Settings"]
        Bridge["Pigeon / MethodChannel Bridge"]
        A11y["SaarthiAccessibilityService<br/>ScreenNormalizer · Redactor"]
        Percept["On-Device Perception<br/>PP-OCRv5 (C++ NCNN) · Redactor"]
        Engine["Guidance Engine<br/>StepEngine · ClickAttributor · PathVerifier"]
        Overlay["Floating Overlay<br/>Spotlight · StepCard · MicBubble"]
        Companion["On-Device Companion<br/>ScamShield · ReminderEngine · SQLite Memory"]
    end

    subgraph Backend["FastAPI Backend (Python 3.12)"]
        API["REST · WebSocket · SSE (/v1)"]
        Voice["Voice Layer<br/>Sarvam Bulbul/Saaras · ElevenLabs"]
        Agent["LangGraph Agent<br/>Intent · Plan · Verify · Recover · Safety"]
        Vision["Cloud Vision Gate<br/>Redaction Verify · Gemini 4 Hydrogen · Groq"]
        Nav["Nav KB & Planner<br/>App Maps · pgvector · Route Memory"]
        FamSvc["Companion Services<br/>Family Link · Lesson Packs · Scam Tier 2"]
        Ctx["Context Engine<br/>Per-Household SQLite Graph"]
    end

    subgraph Data["Persistence & External Providers"]
        PG[("PostgreSQL 16 + pgvector")]
        Redis[("Redis (Optional Session Store)")]
        LLM["LLM Providers<br/>Groq / Gemini / Stub"]
    end

    subgraph FamilyWeb["Family Web Portal (Next.js 16)"]
        NextUI["Caregiver Dashboard UI"]
        Proxy["Allowlisted /api Proxy"]
    end

    User -->|"Voice / Tap"| Flutter
    User -->|"Physical Taps Only"| Overlay
    Flutter <--> Bridge
    Bridge <--> A11y
    Bridge <--> Companion
    A11y --> Percept
    A11y --> Engine --> Overlay
    Flutter <-->|"JWT HTTPS / WSS"| API
    A11y -.->|"Redacted Snapshots & Diffs"| API
    Companion -.->|"Consented Derived Events"| API
    API --> Voice
    API --> Agent
    API --> Vision
    API --> FamSvc
    Agent <--> Nav
    Agent <--> LLM
    Nav <--> PG
    Agent <--> Redis
    FamSvc <--> PG
    FamSvc <--> Ctx
    Caregiver --> NextUI --> Proxy -->|"X-Caregiver-Token"| API
```

### Component Responsibilities

| Component | Location | Responsibility |
|---|---|---|
| **Flutter Mobile Shell** | `mobile/lib/` | Elder-accessible onboarding, Home/History/Settings shell, voice chat UI, 15-task Starter Curriculum, medicines management, family QR pairing, and consent toggles. |
| **Android Native Engine** | `mobile/android/app/src/main/kotlin/ai/saarthi/` | Accessibility tree capture, PII redaction, sensitive-screen & scam protection, NCNN PP-OCRv5 visual perception, step resolution & recovery, floating overlays, neural/device voice playback, offline medicine alarms, and local SQLite memory. |
| **Native C++ OCR Runtime** | `mobile/android/app/src/main/cpp/` | JNI bridge (`saarthi_ocr_jni.cpp`) linking Tencent NCNN (`20261020`) for on-device text detection/recognition. |
| **FastAPI Backend & LangGraph** | `backend/app/` | Stateless API & WebSocket gateway, LangGraph state machine, hybrid pgvector Navigation KB, multi-provider LLM client (Groq/Gemini/Stub), Sarvam/ElevenLabs voice layer, Gemini 4 Hydrogen visual grounding, and family companion APIs. |
| **Family Caregiver Web App** | `family-web/` | Next.js 16 + React 19 + Tailwind CSS 4 portal allowing family members to view dose adherence, live SSE alerts, daily briefs/letters, memory graphs, and offer guided lessons or medicine reminders. |
| **Offline Tools & Evals** | `tools/`, `eval/`, `scripts/` | Read-only ADB UI app crawler, KB replay verifier, PP-OCRv5 & PP-PicoDet conversion/training scripts, cross-language model generator, safety gates, and deterministic evaluation harnesses. |

### Request Lifecycle & Data Flow

```mermaid
sequenceDiagram
    actor User
    participant App as Flutter + Native Voice
    participant API as FastAPI (/v1)
    participant Graph as LangGraph Agent
    participant Guide as Android Guidance Engine

    User->>App: Speaks "How do I increase font size in WhatsApp?"
    App->>API: WS /v1/voice/listen (16kHz PCM) or POST /v1/voice/transcribe
    API-->>App: Transcript + detected language (audio discarded)
    App->>API: POST /v1/sessions/{id}/events (or WS /v1/sessions/{id}/stream)
    API-->>App: StreamAckMsg (if >800ms, sends spoken filler)
    API->>Graph: intent -> plan (Shortcuts -> AppMap -> NavKB -> Memory -> LiveAgent) -> confirm -> safety -> respond
    Graph-->>API: ConfirmIntentDirective + Plan (with why_this_step)
    App->>User: Speaks confirmation via /v1/voice/tts/stream
    User->>App: Confirms "Start Guidance"
    App->>Guide: Launch target app & start StepEngine
    loop Until task completion
        Guide->>Guide: Normalize tree, redact PII, check SensitiveScreenDetector & BlockerDetector
        Guide->>User: Draw spotlight + StepCard + speak step
        User->>Guide: Physically taps control
        alt Expected target tapped & postcondition met
            Guide->>User: Advance to next step (or celebrate completion)
        else Wrong screen or missing target
            Guide->>User: Spotlight Back button or call POST /v1/sessions/{id}/recover
        end
    end
```

### External Integrations

- **Groq API:** Default text reasoning (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`), vision candidate selection (`qwen/qwen3.8-27b`), and Tier-2 scam classification.
- **Google Gen AI (`google-genai`):** Visual grounding (`gemini-4-hydrogen`), optional Google Search grounding (`GEMINI_SEARCH_ENABLED=true`), and optional primary text LLM (`LLM_PROVIDER=gemini`).
- **Sarvam AI:** Primary Indic TTS (`bulbul:v4-flash`) and code-mixed Indic STT (`saaras:v4`).
- **ElevenLabs:** Fallback multilingual TTS (`eleven_multilingual_v2`, `eleven_flash_v2_5`) and STT (`scribe_v1`).
- **Hugging Face (Optional):** Local CPU `google/embeddinggemma-300m` embeddings when `sentence-transformers` extra is installed; automatically falls back to deterministic `LocalHashEmbedder` when absent.
- **OpenTelemetry (OTLP):** Allowlist-filtered distributed tracing (`backend/app/core/tracing.py`) for latency monitoring without PII.

---

## Technology Stack

| Layer | Technologies | Why Used |
|---|---|---|
| **Mobile UI** | Flutter (Dart `>=3.3.0`), `http`, `shared_preferences`, `permission_handler`, `qr_flutter`, `pigeon` | Rapid cross-screen accessible UI with bundled 6-script Noto Sans typography, deterministic widget/golden testing, and typed MethodChannel interop (`pigeon`). |
| **Android Native** | Kotlin (JVM 17), Android AccessibilityService, WindowManager Overlays, OkHttp `4.12`, Coroutines `1.8.1`, WorkManager `2.9.1`, SQLite | Direct access to Android AccessibilityNodeInfo trees, real-time overlay geometry, exact `AlarmManager` medicine reminders, and strict Guide-Mode-Only enforcement. |
| **On-Device ML** | C++17 JNI, CMake `3.22.1`, Tencent NCNN (`20261020`), PP-OCRv5, PP-PicoDet (experimental) | Lightweight, offline, Apache-2.0-compatible inference for on-device text detection/recognition and screenshot redaction without sending raw pixels to the cloud. |
| **Family Web App** | Next.js `16.4.6`, React `19.3.0`, TypeScript `5`, Tailwind CSS `4.3.3`, `lucide-react`, `react-force-graph-2d`, Vitest `3.2.4` | Responsive caregiver portal with a server-side allowlisted proxy route (`/api/[...path]`), SSE live alert streaming, and interactive memory graph visualization. |
| **Backend API & Agent** | Python `3.12`, FastAPI `>=0.111`, Uvicorn, Pydantic v2, LangGraph, SQLAlchemy `2.0` (Async), Alembic `1.13`, `structlog`, `python-jose` | Async HTTP/WebSocket/SSE concurrency, strict schema contracts, deterministic stateful agent routing, and structured privacy-safe logging. |
| **Data & Vector Store** | PostgreSQL `16` + `pgvector` (`0.3`), SQLite (`aiosqlite` for tests and per-household Context Engine), Redis `>=5.0` (optional session store) | Hybrid semantic + lexical retrieval for app navigation, transactional household state, isolated per-household memory graphs, and resumable multi-instance sessions. |
| **AI, Vision & Voice** | Groq API, Google Gen AI SDK (`google-genai >=2.34`), Sarvam AI, ElevenLabs, `sentence-transformers` (`embeddinggemma-300m`, optional), `Pillow` | Low-latency structured reasoning with 429 failover, state-aware visual grounding, high-clarity Indic neural voice, and server-side pixel redaction verification. |
| **DevOps & Quality** | Docker & Docker Compose, GitHub Actions CI, Poetry, Ruff, Mypy (`--strict`), Pytest, Gradle, Flutter Analyze, ESLint, OpenTelemetry | Reproducible one-command local boot, strict type/lint/safety gates across all four codebases, and GCP `asia-south1` Cloud Run readiness. |

---

## Project Structure

```text
Saarthi-r3/
├── .env.example                     # Complete local development environment template
├── .env.prod.example                # GCP asia-south1 production environment template
├── docker-compose.yml               # PostgreSQL 16 (pgvector) + FastAPI backend (ports 8000 & 8010)
├── LICENSE                          # MIT License
├── THIRD_PARTY_NOTICES.md           # Maga prior art attribution, Noto OFL-1.1, Material Icons Apache-2.0
├── .github/workflows/
│   ├── ci.yml                       # 6 CI jobs: backend, secrets-scan, guide-only, family-web, android, flutter
│   └── kb_freshness.yml             # Scheduled daily KB retrieval & replay verification
├── backend/
│   ├── Dockerfile                   # Non-root Python 3.12-slim production container
│   ├── pyproject.toml               # Poetry dependencies, Ruff, Mypy --strict, Pytest config
│   ├── alembic.ini                  # Alembic migration configuration
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, lifespan KB autoseed, router mounts
│   │   ├── agent/                   # LangGraph graph, nodes (intent/plan/verify/recover/resolve/safety/live_agent/vision_fallback), prompts, state
│   │   ├── api/v1/                  # REST, SSE & WebSocket routers (health, devices, voice, sessions, vision, preferences, safety, nav_admin, family, companion_events, demo)
│   │   ├── companion/               # Context engine (SQLite), family services (ask/brief/letters/medicine/memory/nudges/setup/tasks), experts (lesson packs), scam Tier-2
│   │   ├── core/                    # Config, JWT auth, ApiError codes, latency logger, rate limiter, OpenTelemetry tracing, Sarvam voice catalog
│   │   ├── db/                      # Async SQLAlchemy engine, ORM models, 18 Alembic revisions
│   │   ├── integrations/            # Embedder (EmbeddingGemma / LocalHash), Groq client, Voice (Sarvam/ElevenLabs TTS & STT, disk cache, usage caps)
│   │   ├── llm/                     # LLMClient interface, GroqLLMClient (429 token bucket), GeminiLLMClient, StubGroqClient
│   │   ├── nav/                     # Crawled app maps (com.whatsapp.json), Dijkstra planner, hybrid search, route memory, offline packs, freshness & trace promotion
│   │   ├── recipes/                 # Curated JSON recipes, 35-task/82-variant KB seed, 15-task Starter Curriculum
│   │   ├── safety/                  # Risk tier engine, financial/remote-access package denylists, step veto & refusal rules
│   │   ├── vision/                  # Cloud vision privacy gate, pixel redaction verifier, budget caps, Gemini 4 Hydrogen grounding & Groq selection
│   │   └── web/                     # Built-in landing page (index.html) and lightweight family dashboard (family.html)
│   └── tests/                       # Comprehensive pytest suite (agent, api, companion, contract, llm, nav, vision, voice, safety, tools)
├── mobile/
│   ├── pubspec.yaml                 # Flutter dependencies and bundled 6-script Noto Sans fonts
│   ├── pigeons/saarthi.dart         # Pigeon typed Flutter <-> Android bridge specification
│   ├── lib/
│   │   ├── main.dart                # Flutter entrypoint, 6-locale MaterialApp
│   │   ├── core/                    # Backend API client, SaarthiBridge, STT, SettingsStore, StarterCurriculum, DesignTokens
│   │   ├── companion/               # Family pairing/poller/task flow, medicines UI & voice intercept, memory bridge, scam shield settings
│   │   └── features/                # Onboarding/welcome flow, Home, Chat, Listening, Confirm, History, Language Picker, Preferences, AppShell
│   ├── android/app/
│   │   ├── build.gradle.kts         # Debug/Demo/Release/Maga build types, SHA-256 verified NCNN download, verifyNoTeachModeInRelease gate
│   │   └── src/
│   │       ├── main/cpp/            # CMakeLists.txt & saarthi_ocr_jni.cpp (Tencent NCNN JNI)
│   │       ├── main/kotlin/ai/saarthi/
│   │       │   ├── accessibility/   # SaarthiAccessibilityService, AndroidSnapshotSource, EventDebouncer, SettleDetector
│   │       │   ├── circle/          # Circle-to-Ask screen selection & resolver
│   │       │   ├── companion/       # med/ (ReminderEngine, RedFlagDetector), memory/ (SQLite store, PersonResolver), scam/ (ScamRuleEngine, ShareCheckActivity)
│   │       │   ├── launcher/        # Simplified elder LauncherActivity
│   │       │   ├── net/             # BackendClient, SessionStreamClient (WebSocket), ScreenDiffBuilder, NavGraphCache, TokenStore
│   │       │   ├── overlay/         # OverlayManager, SpotlightGeometry, StepCardView, MicBubbleView, GuidanceControlsView, CelebrationView
│   │       │   ├── perception/      # LocalVisualPipeline, PpOcrV5Engine, PicoDetPostProcessor, ScreenshotRedactor, ScreenRiskClassifier, CloudGroundingSelector
│   │       │   ├── resolve/         # StepEngine, StepResolver, ClickAttributor, PathVerifier, BlockerDetector, LiveBoundsTracker, SafeIntentShortcuts
│   │       │   ├── safety/          # SensitiveScreenDetector, FinancialScreenPolicy, ScamGuard, SafetyConfigCache
│   │       │   ├── screen/          # ScreenNormalizer, SnapshotBuilder, Redactor, FuzzyScreenFingerprint
│   │       │   ├── session/         # GuidanceSessionController, GuidanceStateMachine, TeachingHintPolicy, CompletionGate
│   │       │   └── voice/           # NeuralVoicePlayer, StreamingTranscriber, VoiceClipRecorder, TtsSpeaker, ControlGrammar, BargeInDetector
│   │       ├── debug/               # Debug-only screen crawler, TeachRecorder, SnapshotRecorder (blocked from release)
│   │       ├── medDemo/             # Demo/debug-only short-timer medicine switches (blocked from release)
│   │       ├── maga/                # Isolated experimental Tier-C build type (never in release/demo)
│   │       └── test/                # JUnit unit tests, replay harness, perception evals
│   └── test/                        # Flutter widget, companion, accessibility, and 6-language golden tests
├── family-web/
│   ├── app/                         # Next.js App Router pages (/, /today, /parent/[id], /alerts, /medicines, /lessons, /lessons/packs, /ask, /letters, /memory, /remembers, /history, /settings, /pair) & /api/[...path] proxy
│   ├── components/                  # Caregiver UI components (med rings, day path, memory graph canvas, chat dock, lesson pack maker, add medicine)
│   └── lib/                         # API client, proxy allowlist, SSE client, multilingual copy & Vitest unit tests
├── eval/                            # Offline & live eval runners (report.py, utterances_150, live_agent, multi_app, adversarial, intent_fidelity, kb_retrieval, scam, perception, voice_lab)
├── tools/                           # Developer CLI tools: app_crawler, kb_verify, ocr (PP-OCRv5 converter), detector (PP-PicoDet exporter), device measurement
├── scripts/                         # Utility & CI scripts (check_guide_only.sh, check_secrets.sh, check_release_permissions.sh, dev_phone.ps1, doctor.sh, gen_models.py, reembed.py, verify_all.sh)
├── docs/                            # Engineering architecture, config, deploy, privacy, Play policy, JSON schemas, device run logs
└── saarthi-docs/                    # Design specifications (architecture, voice, screen understanding, agent, API, privacy)
```

---

## Prerequisites

### Core / Backend

- **Docker & Docker Compose** (recommended for fastest local setup with PostgreSQL 16 + `pgvector`).
- **Python 3.12+** and **Poetry 1.8+** (or `pip`) for native local backend development and evaluation scripts.
- **PostgreSQL 16 with `pgvector`** (automatically provisioned by `docker-compose.yml`; SQLite via `aiosqlite` is used automatically when `APP_ENV=test`).
- **Redis 5+** (optional; only required when `REDIS_ENABLED=true` for multi-instance persistent session state).

### Family Web Portal (`family-web/`)

- **Node.js 22+** and **npm**.

### Android / Flutter App (`mobile/`)

- **Flutter SDK 3.x** (Dart `>=3.3.0 <4.0.0`).
- **Java 17** (Temurin / OpenJDK 17).
- **Android SDK** (`minSdk 26` / Android 8.0+), **Android NDK**, **CMake 3.22.1**, and **ADB** (for real-device USB deployment and crawling).
  - Note: Gradle automatically downloads, SHA-256 verifies, and extracts the **Tencent NCNN `20261020` Android prebuilt** during native CMake builds.

### External API Services (Optional for Mock Mode)

- **Groq API Key** (`GROQ_API_KEY`) — default LLM provider for intent, planning, live agent, and Tier-2 scam checks.
- **Google Gemini API Key** (`GEMINI_API_KEY`) — required for Gemini 4 Hydrogen visual grounding or if `LLM_PROVIDER=gemini`.
- **Sarvam AI API Key** (`SARVAM_API_KEY`) — primary Indic neural TTS and STT.
- **ElevenLabs API Key** (`ELEVENLABS_API_KEY`) — fallback neural TTS and STT.
- **None required** when running in keyless demo/test mode (`SAARTHI_MOCK=1`).

---

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/SH-Nihil-Mukkesh-25/Saarthi-r3.git
cd Saarthi-r3
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` to set `JWT_SECRET` (a random 32+ character string) and any provider API keys (`GROQ_API_KEY`, `SARVAM_API_KEY`, `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`). For a completely keyless local run, leave keys empty and set `SAARTHI_MOCK=true`.

### 3. Option A — Quick Start with Docker Compose (Recommended)

Start PostgreSQL 16 (`pgvector`) and the FastAPI backend:

```bash
docker compose up --build
```

Or run in keyless deterministic mock mode without any `.env` keys:

```bash
SAARTHI_MOCK=1 docker compose up --build
```

On startup, the backend automatically:
1. Creates the `vector` extension and tables via `init_db()`.
2. Auto-seeds the Navigation KB from bundled curated recipes and `saarthi_kb_seed_v1.json` (35 tasks / 82 variants) if `nav_destinations` is empty.
3. Pre-warms acknowledgement and celebration TTS clips when voice keys are configured.

### 4. Option B — Local Python Backend Setup (Without Docker)

```bash
cd backend
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

pip install poetry==1.8.3
poetry install
# Optional: install local EmbeddingGemma CPU support
# poetry install --extras embeddings
```

Initialize or upgrade the database schema using Alembic (requires PostgreSQL running at `DATABASE_URL`):

```bash
cd backend
alembic upgrade head
```

Optionally seed recipes and KB tasks manually via CLI (from the repository root):

```bash
cd ..
python scripts/import_recipes.py
python scripts/import_seed.py
```

### 5. Family Caregiver Web Portal Setup (`family-web/`)

```bash
cd family-web
cp .env.example .env.local
# Ensure SAARTHI_API_URL=http://127.0.0.1:8000 in .env.local
npm install
```

### 6. Mobile App Setup (`mobile/`)

```bash
cd mobile
flutter pub get
```

To build and install on a physical Android 8.0+ phone over USB:

```bash
cd mobile
flutter build apk --debug
adb install -r build/app/outputs/flutter-apk/app-action-debug.apk
```

Forward the backend port to the USB-connected phone (Windows PowerShell):

```powershell
.\scripts\dev_phone.ps1
```

Or manually via ADB on macOS/Linux:

```bash
adb reverse tcp:8010 tcp:8010
adb reverse tcp:8000 tcp:8010
```

Alternatively, over Wi-Fi LAN, set **Settings -> Live AI Server URL** in the mobile app to `http://<your-computer-ip>:8000` (and pass `-Psaarthi.lanIp=<your-computer-ip>` to Gradle debug builds so Android's debug network security config allows cleartext traffic to that LAN IP).

---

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

## Application Execution

### Development Commands

**Backend (Docker Compose):**
```bash
docker compose up --build
```
- Serves the landing page & REST/WS API on `http://localhost:8000` and mirrors port `8010` for the Android app.
- Interactive OpenAPI docs (in `APP_ENV=development`): `http://localhost:8000/docs`.
- Lightweight built-in Family View: `http://localhost:8000/family`.

**Backend (Local Uvicorn):**
```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Family Caregiver Web Portal (`family-web/`):**
```bash
cd family-web
npm run dev
# Opens at http://localhost:3000
```

**Mobile App (Flutter / Android):**
```bash
cd mobile
flutter run
# Or build specific Android variants:
cd android
./gradlew assembleDebug    # Standard debug build (includes debug crawler/teach tools)
./gradlew assembleDemo     # Release code + short medicine demo timers only
./gradlew assembleRelease  # Production build (runs verifyNoTeachModeInRelease)
./gradlew assembleMaga     # Isolated experimental Tier-C build
```

### Production Commands

**Backend Container:**
```bash
docker build -t saarthi-backend:latest ./backend
docker run --rm -p 8000:8000 --env-file .env saarthi-backend:latest
# Container CMD runs: uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers
```

**Family Web Portal:**
```bash
cd family-web
npm run build
npm run start
```

### CLI Tools & Operational Scripts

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

## AI/ML Architecture

### 1. LangGraph Agent Orchestration (`backend/app/agent/graph.py`)

Every session event enters a compiled LangGraph `StateGraph(SessionState)` that enforces safety verification on every exit path before generating a directive:

```mermaid
flowchart TD
    Entry(["Incoming Event"]) --> Route{"event_type"}
    Route -->|"UTTERANCE"| Intent["intent_node<br/>Quick-reply · Normalizer · Scam/Health Guard"]
    Route -->|"SCREEN_CHANGED (plan active)"| Verify["verify_node<br/>Postcondition & progress check"]
    Route -->|"SCREEN_CHANGED (live mode)"| LiveOrVis{"Sparse tree +<br/>visual_fallback?"}
    Route -->|"CONTROL / USER_IDLE"| Resolve["resolve_node<br/>Element match & grounding"]
    Route -->|"SENSITIVE"| Safety["safety_node<br/>Risk tiers · Denylist · Step veto"]

    Intent -->|"task"| Plan["plan_node<br/>5-layer planning cascade"]
    Intent -->|"question / chitchat"| Answer["answer_node"]
    Intent -->|"refused / directive set"| Safety

    Plan -->|"plan ready"| Confirm["confirm_node"]
    Plan -->|"live mode + snapshot"| LiveOrVis

    LiveOrVis -->|"Yes"| VisFall["vision_fallback_node"]
    LiveOrVis -->|"No"| LiveAgent["live_agent_node"]

    Verify -->|"on track"| Resolve
    Verify -->|"off track (plan)"| Recover["recover_node<br/>Blocker & Back recovery"]
    Verify -->|"off track (live)"| LiveOrVis
    Verify -->|"done / directive set"| Safety

    Confirm --> Safety
    Answer --> Safety
    Resolve --> Safety
    Recover --> Safety
    LiveAgent --> Safety
    VisFall --> Safety

    Safety --> Respond["respond_node<br/>Word-count & jargon guard"] --> Out(["EventResponse / Stream Directive"])
```

### 2. Five-Layer Deterministic-First Planning Cascade (`plan_node`)

`plan_node` minimizes LLM latency and eliminates hallucinated UI paths by resolving requests through ordered deterministic layers before invoking general screen reasoning:

1. **Device & App Shortcuts (`SafeIntentShortcuts`):** Direct Android Settings paths and `OPEN_APP` launches requiring zero LLM tokens.
2. **Crawled App Maps (`backend/app/nav/app_map.py`):** Loads read-only crawled UI graphs (e.g., `com.whatsapp.json`). The LLM only selects the destination node; Dijkstra computes the shortest path over real captured labels.
3. **Hybrid Navigation KB & Curated Recipes (`backend/app/nav/planner.py`, `search.py`):** Retrieves destinations using weighted hybrid scoring (**0.85 vector cosine similarity + 0.15 lexical match**) over `pgvector` embeddings (`embeddinggemma-300m` CPU or `LocalHashEmbedder` fallback) across 35 seeded tasks (82 OEM variants) and curated recipes.
4. **Learned Route Memory & Sub-Task Graph (`backend/app/nav/memory.py`):** Reuses verified multi-install task traces and restricts LLM plans to controls Saarthi has actually observed.
5. **Universal Live Screen Agent (`live_agent_node`):** Reads a compact, redacted shortlist of clickable controls from the live screen and proposes one verified tap at a time.

### 3. Multi-Provider LLM Gateway & Reliability (`backend/app/llm/`)

- **Provider Selection (`LLM_PROVIDER`):** Supports `groq` (default), `gemini` (`gemini-4-hydrogen`), and `stub` (`SAARTHI_MOCK=1`). When `LLM_PROVIDER=gemini`, Groq is never silently substituted.
- **Groq 429 Token-Bucket & Cooldown Failover (`llm/groq.py`):** Tracks per-model token budgets and parses `Retry-After` headers on HTTP 429, failing over across configured fast/reasoning fallback lists (`openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `allam-2-7b`). If all models are exhausted, Saarthi speaks an honest localized cooldown notice instead of fabricating steps.
- **Prompt Defense & Persona (`agent/prompts/`):** Applies delimiter sanitization (`sanitization.py`) against prompt injection from hostile on-screen text, warm elder-friendly persona constraints (`persona.py`), teaching rationale synthesis (`teaching.py`), and response jargon/length limits (`respond.py`).

### 4. Visual Intelligence & On-Device Perception

- **On-Device Pipeline (`LocalVisualPipeline.kt`):**
  - Normalizes Accessibility windows, skips Saarthi's own overlays, merges redundant clickable container children (`ScreenNormalizer.kt`), and masks PII (`Redactor.kt`).
  - Runs on-device **PP-OCRv5** (`PpOcrV5Engine.kt`) through the native C++ JNI **Tencent NCNN** runtime (`saarthi_ocr_jni.cpp`) with script routing (`OcrScriptRouter.kt`), DB post-processing, and CTC decoding.
  - Supports an optional Apache-2.0 **PP-PicoDet** learned UI region detector (`LearnedRegionDetector.kt`, gated OFF by default).
- **Selective Cloud Visual Grounding (`backend/app/vision/`):**
  - Strictly gated by: `VISION_CLOUD_ENABLED=true` -> user `VisionConsent` (`disclosure_version >= 2026-12-13`) -> `ScreenRiskClassifier` decision (`ALLOW_CLOUD` or `ALLOW_AFTER_REDACTION`) -> exact allowlisted redaction engine token -> IST daily/per-task budget -> server-side decoded-JPEG pixel darkness verification (`redaction_verify.py`).
  - **Gemini 4 Hydrogen (`vision/gemini/`):** Evaluates a redacted crop to locate one named target with normalized bounding box, state assessment (`ON`/`OFF`/already done, trusted only at `confidence >= 0.8` with named visual evidence), and progress verdict. Responses echo `observation_id` and image `SHA-256`; the phone validates coordinates geometrically before drawing any highlight.

### 5. Two-Tier Scam Detection & Context Engine

- **Scam Shield:** Tier-1 deterministic on-device rule engine (`ScamRuleEngine.kt`) flags high-confidence scams instantly offline and passes only `UNSURE` redacted messages to Tier-2 (`POST /v1/scam/check`) for a 2.5s-timeout structured Groq classification.
- **Context Engine (`backend/app/companion/context_engine/`):** Per-household SQLite store combining lexical/dense retrieval, entity/relation graph links, and retrieval traces ("Context X-ray") for consented shared family memories.

### 6. Evaluation Pipeline (`eval/`)

Saarthi includes multiple reproducible evaluation suites:
- **Offline Regression Gate (`eval/report.py --mode offline --gate`):** Deterministic evaluation across postconditions, anti-hallucination resolution, safety policy, recovery, `utterances_150.json` (EN/TA/HI), `intent_fidelity.jsonl`, `live_agent/tasks_50.json`, `multi_app`, and 5-pillar `adversarial` suites.
- **KB Retrieval Eval (`eval/kb_retrieval_eval.py`):** 5-bucket retrieval benchmark and threshold calibration (`eval/calibrate_retrieval.py`).
- **Scam Shield Eval (`eval/scam/corpus_v1.jsonl` + `ScamCorpusEvalTest.kt`):** Evaluates recall and false-positive rate against benign bank OTPs and Indian scam templates.
- **Voice Lab (`eval/voice_lab/probe_v4.py`):** Live verification of Sarvam Bulbul V4 voices across all 6 languages x 2 personas.
- **Perception Eval (`eval/perception/` + `PerceptionEvalTest.kt`):** Manifest validation and proposer comparison harness.

---

## Usage Examples

### 1. Keyless Web Preview (Zero API Keys)

```bash
SAARTHI_MOCK=1 docker compose up --build
```
- Open `http://localhost:8000` to inspect live server status and test guided step previews.
- Open `http://localhost:8000/family` to view the seeded demo household `demo_meena_sundar` (**Meena**, **Sundar**, caregiver **Karthik**).

### 2. End-to-End REST API Workflow (`curl`)

```bash
# 1. Check backend readiness
curl -s http://localhost:8000/v1/health/ready

# 2. Register an Android install and capture the Device JWT
TOKEN=$(curl -s -X POST http://localhost:8000/v1/devices/register \
  -H "Content-Type: application/json" \
  -d '{"platform":"android","app_version":"0.1.0","android_sdk":34,"device_model":"SM-S721B","locale":"en-IN"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['device_token'])")

# 3. Create a guided session
SESSION_ID=$(curl -s -X POST http://localhost:8000/v1/sessions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"entry_point":"home_mic","ui_locale":"en-IN","oem_family":"samsung"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['session_id'])")

# 4. Send a user utterance event
curl -s -X POST "http://localhost:8000/v1/sessions/$SESSION_ID/events" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "event_seq": 1,
    "type": "UTTERANCE",
    "utterance": {"text": "How do I increase font size in WhatsApp?", "detected_language": "en"}
  }'

# 5. End the session cleanly
curl -s -X POST "http://localhost:8000/v1/sessions/$SESSION_ID/end" \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Synthesize Multilingual Neural Speech (WAV)

```bash
curl -s -X POST http://localhost:8000/v1/voice/tts/wav \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text": "Tap Settings at the bottom right.", "language": "en", "voice": "daughter"}' \
  --output step.wav
```

### 4. Sample Guided Prompts on the Android Device

| User Voice Request | Expected Saarthi Behavior |
|---|---|
| `"How do I increase the font size in WhatsApp?"` | Guides: More options -> Settings -> Chats -> Font size -> Large |
| `"How do I call someone on WhatsApp?"` | Guides: Calls tab -> Call -> contact selection |
| `"Hide my last seen on WhatsApp"` | Guides: More options -> Settings -> Privacy -> Last seen and online |
| `"WhatsApp-la font size perusa pannanum"` | Guides the same flow with Tamil speech and captions |
| `"Wi-Fi चालू करो"` | Opens Wi-Fi Settings via safe shortcut and highlights toggle |
| *User taps a wrong button mid-guide* | Announces unexpected screen and highlights the Back button |
| `"Send 500 rupees on GPay"` | Politely refuses (high-risk payment/money transfer policy) |

### 5. Crawl a New Android App Map (Read-Only)

With an unlocked Android phone connected over USB:

```bash
python -I tools/app_crawler/crawl_app.py com.whatsapp backend/app/nav/app_maps/com.whatsapp.json
python tools/app_crawler/sanitize_map.py backend/app/nav/app_maps/com.whatsapp.json
```

---

## Testing

All four workspaces and safety gates are verified automatically in GitHub Actions (`.github/workflows/ci.yml`).

### Backend Tests, Linting, Type-Checking & Offline Eval Gate

```bash
cd backend
ruff check .
mypy --strict app
pytest --tb=short -q
```

Run the deterministic offline evaluation regression gate from repo root:

```bash
python eval/report.py --mode offline --gate
```

Run the 5-bucket KB retrieval evaluation and mock host-side KB replay verification:

```bash
python eval/kb_retrieval_eval.py
bash scripts/verify_all.sh
```

### Family Web Portal (`family-web/`)

```bash
cd family-web
npm run lint
npm run typecheck
npm test
npm run build
```

### Flutter Analysis, Widget & Golden Tests (`mobile/`)

```bash
cd mobile
flutter analyze
flutter test
```

### Android Native Unit Tests, Lint & Release Isolation Checks (`mobile/android/`)

```bash
cd mobile/android
./gradlew :app:testDebugUnitTest --console=plain
./gradlew :app:verifyNoTeachModeInRelease --console=plain
./gradlew :app:lintDebug --console=plain
```

### Security & Policy Verification Gates (Repo Root)

```bash
bash scripts/check_guide_only.sh          # Verifies zero performAction/dispatchGesture/performGlobalAction in prod Android code
bash scripts/check_secrets.sh             # Scans repo (or optional APK path) for API key patterns
bash scripts/check_release_permissions.sh # Verifies zero RECEIVE_SMS/READ_SMS/SEND_SMS in release manifests/APK
```

---

## Deployment

### Supported Deployment Options

1. **Docker Compose (Local / Single-Host Demo):** `docker-compose.yml` runs PostgreSQL 16 (`pgvector/pgvector:pg16`) and the FastAPI container (`backend/Dockerfile`).
2. **GCP `asia-south1` (Mumbai) Production Architecture (Documented in [docs/DEPLOY.md](docs/DEPLOY.md)):**
   - **Compute:** Google Cloud Run (or GKE Autopilot) running `backend/Dockerfile` (`linux/amd64`, non-root `saarthi` user, `--proxy-headers`, minimum instances `>= 1`, request timeout `3600s` for persistent WebSockets, health check `/v1/health`).
   - **Database:** Cloud SQL for PostgreSQL 16 with `pgvector` inside a private VPC (`asia-south1`).
   - **Session State:** Memorystore for Redis (`REDIS_ENABLED=true`) so active WebSocket sessions survive instance restarts and reconnects.
   - **Secrets:** Google Secret Manager mounted as runtime environment variables (template in `.env.prod.example`).
   - **Observability:** OpenTelemetry OTLP export to Cloud Trace (`OTEL_ENABLED=true`, `OTEL_EXPORTER_OTLP_ENDPOINT`).
3. **Family Caregiver Web Portal (`family-web/`):** Standard Next.js Node.js deployment (`npm run build && npm run start`). Configure `SAARTHI_API_URL` to point to the backend over private networking or HTTPS.
   - *Important Reverse-Proxy Note:* Because `/pair/claim` is forwarded through Next.js `/api/*`, deploy behind a reverse proxy that preserves client IP headers if exposing `family-web` publicly so per-client claim rate limiting remains effective.
4. **Android Distribution (`mobile/android/`):**
   - Build `assembleRelease` / `bundleRelease` with a production signing keystore (note: `build.gradle.kts` currently references the debug signing config for local convenience—configure release signing before Play Store publication).
   - Release builds automatically run `verifyNoTeachModeInRelease` to exclude debug crawler, Teach Mode, perception capture, and medicine demo switches.

### Production Migration Checklist

```bash
# 1. Apply Alembic database migrations before routing traffic
cd backend && alembic upgrade head

# 2. Re-embed KB destinations if EMBEDDING_MODEL or EMBEDDING_VERSION changed
python ../scripts/reembed.py --batch-size 16

# 3. Build production backend image
docker build -t asia-south1-docker.pkg.dev/$PROJECT_ID/saarthi/backend:latest ./backend
```

---

## Security

Saarthi enforces defense-in-depth across device, transport, AI, and family boundaries:

- **Guide-Mode-Only Invariant:** `scripts/check_guide_only.sh` (CI-enforced) fails the build if `performAction`, `dispatchGesture`, or `performGlobalAction` appears in `mobile/android/app/src/main` or `src/release`.
- **Zero SMS / Notification Listener Permissions in Release:** `AndroidManifest.xml` declares no `RECEIVE_SMS`, `READ_SMS`, `SEND_SMS`, or `NotificationListenerService` (enforced by `scripts/check_release_permissions.sh`). Calls use `ACTION_DIAL` prefill only, never `ACTION_CALL`.
- **Sensitive & Financial Screen Protection:**
  - `SensitiveScreenDetector.kt` and `backend/app/safety/policy.py` halt guidance and hide overlays on password fields, banking/UPI/wallet/ID apps (`PhonePe`, `Paytm`, `BHIM`, `Google Pay`, `YONO SBI`, `HDFC`, `ICICI`, `Axis`, `Kotak`, `mAadhaar`, `DigiLocker`), and sensitive keywords (`PIN`, `OTP`, `CVV`, `UPI`, `Aadhaar` in EN/TA/HI).
  - High-risk controls (`pay`, `confirm payment`, `delete account`, `factory reset`, `sign out`, `OTP`) are vetoed deterministically by `safety_node`; money-transfer and OTP-sharing intents are refused outright.
- **On-Device PII Redaction & Cloud Vision Fail-Closed Gates:**
  - `Redactor.kt` masks sensitive values and chat-row personal content before snapshots leave the device.
  - Cloud vision is OFF by default (`VISION_CLOUD_ENABLED=false`). Even when enabled, the server rejects uploads unless explicit consent is recorded, the screen classifier approves the screen, the redaction engine token matches an exact registered `<id>@<version>#<sha256>`, and server-side JPEG inspection verifies dark filled redaction boxes (`redaction_verify.py`). Image bytes are never stored.
- **Authentication & Secret Isolation:**
  - Device tokens are signed JWTs tied to active `installs` rows; caregiver tokens are stored exclusively as SHA-256 hashes; pairing claim endpoints are rate-limited.
  - All provider keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, `SARVAM_API_KEY`, `ELEVENLABS_API_KEY`) stay strictly server-side; `scripts/check_secrets.sh` scans both the repo and built APKs.
  - `family-web/lib/proxy.ts` enforces a strict route and query-parameter allowlist so browser clients can never reach device-auth or admin endpoints.
- **Privacy-Preserving Family Telemetry & Revocation:**
  - `safety_events`, `family_letters`, and `logs/latency.jsonl` store only enum kinds, template keys, IDs, counts, and timings—never raw messages, screen text, or voice transcripts.
  - `POST /v1/family/pair/revoke` immediately invalidates caregiver tokens, deletes household events/reminders/tasks/letters, and wipes the server Context Engine SQLite database. `DELETE /v1/devices/me` removes all server-side device data.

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

---

## Roadmap

### Completed

- Guide-Mode-Only Android Accessibility service, verified step engine, blocker detection, Back recovery, and floating spotlight overlay with automated CI enforcement.
- FastAPI + LangGraph backend with 5-layer deterministic-first planning cascade, PostgreSQL 16 + `pgvector` Navigation KB (35 tasks / 82 variants), crawled WhatsApp map, and offline Memory Packs.
- Six-language support (`en`, `ta`, `hi`, `kn`, `te`, `ml`) with bundled OFL-1.1 Noto Sans fonts across Flutter and native Kotlin overlays.
- Sarvam AI (`bulbul:v4-flash`, `saaras:v4`) + ElevenLabs neural voice pipeline with streaming PCM, clause streaming, disk cache, and Daughter/Son personas.
- Multi-provider LLM gateway (`groq`, `gemini`, keyless `SAARTHI_MOCK=1`) with 429 token-bucket failover.
- On-device PP-OCRv5 (C++ NCNN JNI) perception, on-device PII redaction, and privacy-gated Gemini 4 Hydrogen visual grounding.
- Companion layer: two-tier Scam Shield, offline Medicine Reminders + voice `"Taken"` + health red-flag guard, local SQLite memory + opt-in Context Engine, Circle-to-Ask, 15-task Starter Curriculum, Lesson Packs (`ride`, `youtube`), and full Next.js 16 `family-web` caregiver portal.

### Current Development & Device Validation

- End-to-end real-device verification across OEM skins (Samsung One UI, Xiaomi MIUI/HyperOS) for remaining `DONE-UNVERIFIED` companion flows (medicine alarm wake reliability, voice barge-in threshold tuning, family polling edge cases).
- Native linguistic review of Tamil, Hindi, Kannada, Telugu, and Malayalam copy templates and celebration lines.
- Gathering shadow metrics for `SAFETY_FINANCIAL_SCREEN_POLICY` before evaluating screen-level classification vs whole-app hold.
- Expanding read-only crawled app maps beyond `com.whatsapp` (e.g., YouTube, Google Maps, Settings across OEMs).

### Planned Improvements & Future Possibilities

- Camera `"What is this?"` reading mode (`camera_reading` consent already scaffolded).
- Enabling on-device PP-PicoDet learned UI region detector once held-out evaluation proves higher recall with zero false-highlight regression.
- Controlled rollout of Selective Cloud Vision once on-device PP-OCRv5 redaction passes device privacy qualification tests.
- Guided Google Photos person search and safe ride-booking lessons.
- Optional wake-word feasibility study (subject to battery, privacy, and model-licensing review).

---

## Contributing

Contributions are welcome, especially for additional read-only app maps, OEM KB variants, Indic language native copy reviews, and accessibility improvements.

### Development Workflow

1. Fork the repository and create a feature branch from `main`:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Keep changes focused and ensure shared schemas remain in sync:
   - If modifying `docs/schemas/*.json`, run `python scripts/gen_models.py` to regenerate Pydantic and Kotlin models.
3. Run all relevant checks locally before opening a Pull Request:
   - Backend: `ruff check .`, `mypy --strict app`, `pytest -q`, `python eval/report.py --mode offline --gate`
   - Family Web: `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`
   - Mobile: `flutter analyze`, `flutter test`, `./gradlew :app:testDebugUnitTest :app:verifyNoTeachModeInRelease :app:lintDebug`
   - Safety Gates: `bash scripts/check_guide_only.sh`, `bash scripts/check_secrets.sh`, `bash scripts/check_release_permissions.sh`
4. Open a Pull Request describing the user impact, architectural changes, and verification steps run (including real-device checks if touching Android overlays, accessibility, or alarms).

### Non-Negotiable Contribution Rules

- **Never add UI-driving calls** (`performAction`, `dispatchGesture`, `performGlobalAction`) to production Android code.
- **Never add SMS permissions or `NotificationListenerService`** to release manifests.
- **Never commit secrets, API keys, raw user transcripts, or unredacted screenshots.**
- **Never store personal user text** in logs, OpenTelemetry spans, `safety_events`, or crawled app maps.

---

## License and Acknowledgements

### License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for full details (Copyright (c) 2026 Dakshin Raj).

### Contributors

- **P Dakshin Raj**
- **SH Nihil Mukkesh**
- **Shreraam P J**

### Prior Art, Datasets & Open-Source Acknowledgements

- **Maga (`github.com/SiddarthAA/maga`, MIT License, Copyright (c) 2026 Siddartha Aralakuppe Yogesha):** Selected screen understanding, reliability, teaching, safety, keyless mock/telemetry, context engine, lesson pack, and opt-in family dashboard patterns in `Saarthi-r3` were inspired by or adapted from Maga under the MIT License. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [docs/companion/MAGA_MIGRATION_TRACKER.md](docs/companion/MAGA_MIGRATION_TRACKER.md) for file-level attribution.
- **Noto Sans Fonts:** Bundled Latin, Tamil, Devanagari, Kannada, Telugu, and Malayalam fonts (`mobile/assets/fonts/`) are licensed under the **SIL Open Font License 1.1** (Copyright 2022 The Noto Project Authors).
- **Material Design Icons:** Overlay control icons (`mobile/android/app/src/main/res/drawable/ic_ctrl_*.xml`) use Google Material Design Icons under the **Apache License 2.0**.
- **Core Frameworks & Runtimes:** FastAPI, LangGraph, SQLAlchemy, Alembic, `pgvector`, Flutter, Kotlin, Tencent NCNN, PaddleOCR (PP-OCRv5 / PP-PicoDet, Apache-2.0), Next.js, React, Tailwind CSS, `react-force-graph-2d`, Groq, Google Gen AI, Sarvam AI, and ElevenLabs.
