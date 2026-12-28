# Saarthi AI

**Your phone, in your language, with a helping hand.**

Saarthi is a voice-first Android companion for elderly and first-time smartphone users. Ask in your
own words and it either **shows you the next tap** (Guide Mode) or, with your permission, **does the
steps for you** (Action Mode). It works in English, Tamil, Hindi, Telugu, Kannada and Malayalam.

Built by **Team Harrington** for the **iQOO Builders Cup (Round 2)**:
P Dakshin Raj · SH Nihil Mukkesh · Shreraam P J

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](backend/pyproject.toml)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent-1C3C3C)](backend/app/agent/graph.py)
[![Flutter](https://img.shields.io/badge/Flutter-3.x-02569B?logo=flutter&logoColor=white)](mobile/pubspec.yaml)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=next.js&logoColor=white)](family-web/package.json)

---

> **You are on the branch `feat/sico`.** It is an experiment in which
> [Sico-GUI-4B](https://huggingface.co/microsoft/Sico-GUI-4B), a small open model by Microsoft, looks at the
> phone's screen in place of a cloud model. See [Sico on this branch](#sico-on-this-branch).

## Watch and read

| Demo video | Team video |
|:---:|:---:|
| [![Saarthi demo video](https://img.youtube.com/vi/fAXtsPgGJRA/hqdefault.jpg)](https://youtu.be/fAXtsPgGJRA) | [![Saarthi team video](https://img.youtube.com/vi/7Zc91WEq16o/hqdefault.jpg)](https://youtu.be/7Zc91WEq16o) |
| [Voice-First Phone Guide for India's Elders](https://youtu.be/fAXtsPgGJRA) | [A Voice-First Guide for Every First Smartphone](https://youtu.be/7Zc91WEq16o) |

- **Pitch deck:** [Google Drive (PDF)](https://drive.google.com/file/d/1OxlJSGnVyzoJKBo71SEtyWcA5CkjGSxD/view?usp=sharing)
- **Source code:** [github.com/Dakshin10/Saarthi_harrington](https://github.com/Dakshin10/Saarthi_harrington)

## Contents

[Problem](#the-problem) ·
[Features](#what-saarthi-does) ·
[Architecture](#architecture) ·
[Sico on this branch](#sico-on-this-branch) ·
[Safety](#safety-and-privacy) ·
[Run it](#run-it) ·
[Try asking](#try-asking) ·
[Tech stack](#tech-stack) ·
[Tests](#tests) ·
[Deployment](#deployment) ·
[Documentation](#documentation)

---

## The problem

Millions of first-time and elderly smartphone users in India get stuck on everyday tasks: calling on
WhatsApp, making text bigger, turning on Wi-Fi. Tutorials do not match their screen, and family
members often take the phone and do it for them, so they never learn. Scammers target them too.

## What Saarthi does

| | Guide Mode (default) | Action Mode (opt-in) |
|---|---|---|
| Who taps | You | Saarthi |
| How it helps | Puts a spotlight on the exact button, speaks the step and checks each tap | Does the steps while you watch |
| Your control | Nothing happens unless you tap | Asks before it sends, saves, deletes or installs; you can stop it at any time |
| Example | "How do I make WhatsApp text bigger?" | "Tell my grandson that I have reached safely" |

**Companion features**

- **Scam Shield:** warns about fake KYC, OTP, prize, "digital arrest", remote-access, UPI collect and phishing messages.
- **Medicines:** reminders run on the phone without internet. Say "Taken" to mark a dose.
- **Memory:** "Call my son" opens the dialer with the right number. It never places the call.
- **Circle to ask:** circle anything on the screen to hear what it does.
- **Lessons:** 15 starter tasks that explain each step, with fewer hints as you learn.
- **Family portal:** linked relatives see doses, alerts and lessons, never messages or screens.

---

## Architecture

### System overview

The phone reads and redacts the screen, draws the guidance, runs alarms and keeps local memory. The
backend handles speech, planning, safety checks and family sharing.

```mermaid
flowchart LR
    User(("User"))
    Family(("Family"))

    subgraph Phone["Android phone"]
        UI["Flutter app<br/>voice, chat, settings"]
        A11y["Accessibility service<br/>reads and redacts the screen"]
        Guard["On-device safety<br/>sensitive screens, blocked apps"]
        Guide["Guide engine<br/>spotlight, step check, recovery"]
        Action["Action engine<br/>action build only"]
        Comp["Companion<br/>Scam Shield, medicines, memory"]
    end

    subgraph Server["FastAPI backend"]
        API["REST, WebSocket, SSE"]
        Voice["Voice<br/>speech to text, text to speech"]
        Agent["LangGraph agent"]
        Safety["Safety check<br/>on every path"]
        Nav["Navigation planner"]
        Vision["Vision gate<br/>off by default"]
        Fam["Family services"]
    end

    DB[("PostgreSQL 16<br/>+ pgvector")]
    Ctx[("SQLite per household<br/>shared memory")]
    LLM["Groq or Gemini"]
    Speech["Sarvam<br/>ElevenLabs fallback"]
    Web["Family portal<br/>Next.js"]

    User -->|speaks, taps| UI
    UI --> API
    UI --> A11y
    A11y --> Guard
    Guard --> Guide
    Guard --> Action
    Guide -->|spotlight and voice| User
    Action -->|asks for a yes| User
    UI --> Comp
    A11y -.->|redacted screen| API
    Comp -.->|events the user agreed to share| API
    API --> Voice --> Speech
    API --> Agent --> Safety
    API --> Vision --> LLM
    Agent --> Nav --> DB
    Agent --> LLM
    API --> Fam --> DB
    Fam --> Ctx
    Family --> Web -->|allowlisted proxy| API
```

| Part | Where | Role |
|---|---|---|
| Flutter app | [`mobile/lib/`](mobile/lib) | Onboarding, voice chat, Guide/Action switch, medicines, consent |
| Guide engine | [`mobile/android/app/src/main/`](mobile/android/app/src/main) | Screen reading, redaction, on-device OCR, spotlight, step checks, recovery |
| Action engine | [`mobile/android/app/src/action/`](mobile/android/app/src/action) | Performs approved steps; compiled only into the `action` build |
| Companion | [`.../ai/saarthi/companion/`](mobile/android/app/src/main/kotlin/ai/saarthi/companion) | Scam rules, medicine alarms, local memory, family link |
| Agent | [`backend/app/agent/`](backend/app/agent) | LangGraph nodes: intent, plan, verify, recover, act, safety |
| Navigation planner | [`backend/app/nav/`](backend/app/nav) | App maps, recipes, knowledge base, learned routes |
| Voice | [`backend/app/integrations/voice/`](backend/app/integrations/voice) | Speech providers, fallback, cache, daily limits |
| Vision gate | [`backend/app/vision/`](backend/app/vision) | Checks consent and redaction before any image reaches a model |
| Family services | [`backend/app/companion/`](backend/app/companion) | Pairing, shared events, letters, lesson packs, second-stage scam check |
| Family portal | [`family-web/`](family-web) | Next.js site for relatives |

### One phone app, two builds

Both builds share `src/main`, which cannot tap. Action code sits behind one interface, `ModeHooks`.

```mermaid
flowchart TD
    Main["src/main<br/>shared app, cannot tap"] --> Hooks{{"ModeHooks"}}
    Hooks --> G["src/guide<br/>empty hooks"]
    Hooks --> A["src/action<br/>action engine"]
    G --> GA["Guide build<br/>ai.saarthi"]
    A --> AA["Action build<br/>ai.saarthi.action<br/>Guide and Action Mode"]
    A --> E1["Accessibility executor"]
    A --> E2["Shizuku executor<br/>optional"]
```

CI fails if tap or gesture code appears outside the action source set:
[`check_guide_only.sh`](scripts/check_guide_only.sh) and
[`check_action_isolation.sh`](scripts/check_action_isolation.sh).

### How the agent handles an event

Every path goes through the safety check before anything reaches the phone
([`graph.py`](backend/app/agent/graph.py)).

```mermaid
flowchart TD
    E(["Event from the phone"]) --> R{"Route"}
    R -->|new request| I["intent"]
    R -->|Action Mode run| X["action_agent"]
    R -->|screen changed, following a plan| V["verify"]
    R -->|screen changed, no plan| L["live_agent or vision_fallback"]
    R -->|control or idle| Re["resolve"]
    R -->|sensitive| S["safety"]
    I -->|task| P["plan"]
    I -->|question| A["answer"]
    I -->|already answered or refused| S
    P -->|route found| C["confirm"]
    P -->|no route| L
    V -->|on track| Re
    V -->|off track| Rec["recover"]
    V -->|off track, live| L
    V -->|done| S
    X --> S
    A --> S
    C --> S
    L --> S
    Re --> S
    Rec --> S
    S --> Out(["respond: directive to the phone"])
```

### How Guide Mode plans a route

The cheapest reliable answer wins. The planner ([`plan.py`](backend/app/agent/nodes/plan.py)) tries these in order:

1. **Shortcuts:** direct Android Settings pages and app launches, with no model call.
2. **App maps:** the model picks only the destination. The route is a shortest path over real, crawled
   screens (14 WhatsApp pages today).
3. **Learned routes and knowledge base:** paths that worked before, plus 35 seeded tasks in 82 phone
   variants, found by vector and text search. Curated recipes back them up.
4. **Grounded planner:** the model builds a plan from app pages and controls already in the knowledge base.
5. **Live screen agent:** reads the current screen and proposes one tap at a time.

The phone then checks every tap itself. On a wrong screen it points to Back or asks the backend to recover.

### How Action Mode runs a task

The action agent ([`action_agent.py`](backend/app/agent/nodes/action_agent.py)) also starts with the cheapest option:

1. **Known tasks:** calendar entries, timers, settings, calculator sums, messages, finding a
   contact to call and opening apps. Fixed code picks these steps.
2. **Recipe:** matches a known route against the live screen, with no model call.
3. **Screen reading:** one model call names on-screen elements, never coordinates, for up to 3 steps.
4. **Vision:** only when the screen has too little readable text and the user has agreed to it.

If a request is not a known task, one short model call first restates it in plain words.

```mermaid
sequenceDiagram
    actor User
    participant Phone as Action engine
    participant Agent as action_agent
    participant Safety as safety

    User->>Phone: "Tell my grandson I have reached safely"
    loop until done, within the step limit
        Phone->>Agent: redacted screen
        Agent->>Safety: next step, as an on-screen element
        Safety-->>Phone: allowed, needs a yes, or refused
        Phone->>Phone: second safety check on the device
        opt sending, saving, deleting, installing
            Phone->>User: shows what will happen
            User-->>Phone: yes or no (no answer in 20 s counts as no)
        end
        Phone->>Phone: perform the step
    end
    Phone->>User: says what was done
    Note over User,Phone: Stop ends the run at any time
```

### Voice

```mermaid
flowchart LR
    Mic["Microphone"] --> STT["Speech to text<br/>Sarvam Saaras"]
    STT -.->|if it fails| STT2["ElevenLabs Scribe"]
    STT --> Agent["Agent"]
    STT2 --> Agent
    Agent --> TTS["Text to speech<br/>Sarvam Bulbul"]
    TTS -.->|if it fails| TTS2["ElevenLabs"]
    TTS2 -.->|if it fails| Dev["Android voice"]
    TTS --> Spk["Speaker"]
    TTS2 --> Spk
    Dev --> Spk
```

Users can mix languages in one sentence and choose a daughter (Ishita) or son (Manan) voice. Spoken
clips are cached. Recordings are not stored.

### Scam Shield

```mermaid
flowchart LR
    M["Shared text, screen or<br/>allowed notification"] --> T1{"Rules on the phone"}
    T1 -->|clear scam| W["Warn now"]
    T1 -->|safe| OK["No alert"]
    T1 -->|unsure| T2["Backend check<br/>redacted text only"]
    T2 --> W
    T2 --> OK
    W -.->|only with consent| F["Family alert, without the message"]
```

### Family link and data

A relative links with a 6-digit code or QR. The browser talks only to the portal's own proxy, which
forwards a fixed list of routes with that relative's token.

| Store | Holds |
|---|---|
| Phone (local storage) | Medicines, personal memory, consents |
| PostgreSQL + pgvector | Installs, sessions, navigation knowledge, family events, letters and lessons |
| SQLite on the server, one per household | Memory the user chose to share; deleted when sharing stops |
| Redis (optional) | Live session state when several backend instances run |

Tables, the entity diagram and all 18 migrations are in the [technical reference](docs/REFERENCE.md#database-architecture).

---

## Sico on this branch

The aim is a Saarthi that needs the cloud as little as possible. A model small enough to run near the user
looks at the screen, and Gemini only says which way an app usually goes. For now Sico runs on a laptop and the
phone is on the USB cable.

```mermaid
flowchart LR
    U(["Request"]) --> R{"Known<br/>task?"}
    R -->|yes| O["Saarthi's own rule<br/>no model"]
    R -->|no| G["Gemini names the way<br/>words only, once per task"]
    G --> N{"Next step named<br/>on the screen?"}
    N -->|yes| T["Take it by name<br/>no model"]
    N -->|no| S["Sico looks<br/>at the screen"]
    O --> C["Saarthi's<br/>checks"]
    T --> C
    S --> C
    C --> Guide["Guide Mode:<br/>ring, you tap"]
    C --> Act["Action Mode:<br/>Saarthi taps"]
```

| Part | Gets | Runs on |
|---|---|---|
| Gemini 3.1 Flash-Lite | The words of the request. Never a picture. Not asked for messages, calls or payments | Cloud |
| Sico-GUI-4B, 4-bit | Screenshot, request and facts from Android | Laptop |
| Saarthi's rules and checks | Redacted screen data | Server and phone |

**Tested on 28 December 2026** with a Redmi Note 9 Pro Max (Android 12) in Guide Mode:

| Task | Result |
|---|---|
| Open the battery settings | Done, 4 s, no model needed |
| Do Not Disturb, already on | Done at the 4th try, 10 s, no model needed |
| Open YouTube | Done, 9 s, no model needed |
| Search in Chrome | Done, Sico right 3 of 3 times |
| Watch a trailer on YouTube | Not finished: guiding ended at the list of videos |
| Change ChatGPT to light mode | Failed twice |

- **Worked:** Saarthi's own rules, opening apps by name, Sico on clear pages, one small planner call per new task.
- **Did not work well:** Sico was right in 9 of 19 answers, rarely scrolls, and needs 9 to 16 s per step.
- **Not tested yet:** the Stop button and the last three fixes on the phone. Action Mode had one short run, which
  failed before anything was typed.

[How to run it](docs/sico/README.md) · [What we learned](docs/sico/FINDINGS.md) ·
[Full test log and next steps](docs/sico/TEST_LOG_2026-12-28.md)

---

## Safety and privacy

- **Off by default.** Action Mode needs consent, and the app starts in Guide Mode every time.
- **Two vetoes.** The server and the phone each check every action. If either refuses, nothing happens.
- **Never:** payments, UPI and banking apps, or typing passwords, PINs, OTPs and Aadhaar numbers.
- **The user places calls.** Saarthi never presses the call button.
- **Runs are limited:** 12 steps and 240 seconds by default, plus a check for repeated screens.
- **Redaction first.** Personal details are masked on the phone before a screen is sent. In Action Mode,
  WhatsApp and Contacts lists hide everyone except the person you named.
- **Cloud vision is off by default.** It needs consent, an approved redaction engine and a server-side
  check of the redacted image.
- **Sharing is opt-in.** Family access to alerts and to saved memory each need consent, and can be withdrawn.

More: [privacy](docs/PRIVACY.md) · [Play policy](docs/PLAY_POLICY.md) · [Action Mode plan](docs/ACTION_MODE_PLAN.md)

---

## Run it

You need Docker for the backend, Flutter 3.x with JDK 17 and the Android SDK for the app, and Node.js 22
for the portal. The phone needs Android 8.0 or newer.

### 1. Backend

```bash
git clone https://github.com/Dakshin10/Saarthi_harrington.git
cd Saarthi_harrington
```

Create a `.env` file with your own values:

```dotenv
JWT_SECRET=<random string, 32 characters or more>
GROQ_API_KEY=<your key>
SARVAM_API_KEY=<your key, for voice>
```

To try it without keys, put only `SAARTHI_MOCK=1` in `.env`. Then start PostgreSQL and the backend:

```bash
docker compose up --build
```

Open http://localhost:8000 for the preview page and http://localhost:8000/docs for the API.
Every setting is listed in the [technical reference](docs/REFERENCE.md#environment-variables).

### 2. Android app

Connect the phone by USB with USB debugging on:

```bash
cd mobile
flutter pub get
flutter build apk --debug --flavor action     # or --flavor guide
adb install -r build/app/outputs/flutter-apk/app-action-debug.apk
adb reverse tcp:8010 tcp:8010
adb reverse tcp:8000 tcp:8010
```

On the phone, allow display over other apps and turn on the Saarthi accessibility service.

### 3. Family portal

```bash
cd family-web
cp .env.example .env.local   # set SAARTHI_API_URL
npm install
npm run dev                  # http://localhost:3000
```

---

## Try asking

| Mode | Say | What happens |
|---|---|---|
| Guide | "Help me increase the font size in WhatsApp" | Walks through WhatsApp settings to Font size |
| Guide | "Can you show me how to turn on Wi-Fi?" | Opens Settings and points to the Wi-Fi switch |
| Action | "Tell my grandson that I have reached safely in WhatsApp" | Types the message and asks before sending |
| Action | "I have a doctor appointment on Friday, 10 a.m." | Fills in the calendar event and asks before saving |
| Action | "Can you pay Ramesh five hundred rupees?" | Refuses |

---

## Tech stack

| Layer | Technology |
|---|---|
| Phone | Flutter, Kotlin, Android Accessibility, PP-OCRv5 on NCNN (C++), SQLite, optional Shizuku |
| Backend | Python 3.12, FastAPI, LangGraph, SQLAlchemy, Alembic, optional Redis |
| Data | PostgreSQL 16 + pgvector, EmbeddingGemma 300M with a hash fallback |
| Language models | Groq (`gpt-oss-20b`, `gpt-oss-120b`) by default, or Gemini |
| Language models with `LLM_PROVIDER=sico` | Sico-GUI-4B (`Q4_K_M` GGUF) on llama.cpp; Gemini 3.1 Flash-Lite only names the way |
| Vision | Gemini for finding a control, Groq (`qwen3.8-27b`) as fallback |
| Speech | Sarvam (Saaras, Bulbul), with ElevenLabs as fallback |
| Family portal | Next.js 16, React 19, Tailwind CSS 4 |
| Quality | GitHub Actions, pytest, Ruff, mypy, Vitest, JUnit, Flutter tests |

## Project structure

```text
Saarthi_harrington/
├── backend/            FastAPI app, agent, planner, voice, vision, family services, tests
├── mobile/             Flutter app
│   └── android/app/src/
│       ├── main/       Shared native code: guide engine, overlay, OCR, companion
│       ├── guide/      Empty hooks for the guide build
│       └── action/     Action engine, confirm cards, executors
├── family-web/         Next.js family portal
├── eval/               Offline and live evaluation sets
├── scripts/            Safety gates, imports, phone setup
├── tools/              App crawler, knowledge base checks, OCR model tools
├── docs/               Architecture, privacy, deployment, reference
└── saarthi-docs/       Original design specifications
```

## Tests

From the repository root, with backend, Flutter and Node dependencies installed:

```bash
(cd backend && pytest)
python eval/report.py --mode offline --gate
(cd mobile && flutter test)
(cd mobile/android && ./gradlew :app:testGuideDebugUnitTest :app:testActionDebugUnitTest)
(cd family-web && npm test)
bash scripts/check_guide_only.sh
bash scripts/check_action_isolation.sh
bash scripts/check_secrets.sh
```

[CI](.github/workflows/ci.yml) runs the backend, safety, portal, Android and Flutter checks on pull requests to `main`.

## Deployment

The backend ships as one [Docker image](backend/Dockerfile) and needs PostgreSQL with pgvector. The team's
instance runs with Docker Compose on AWS Lightsail in Mumbai, with Caddy providing HTTPS.

```mermaid
flowchart LR
    App["Android app"] -->|HTTPS, WSS| Caddy
    Portal["Family portal"] -->|HTTPS| Caddy
    subgraph AWS["AWS Lightsail, Mumbai"]
        Caddy["Caddy<br/>TLS"] --> API["FastAPI container"]
        API --> PG[("PostgreSQL + pgvector")]
    end
    API --> AI["Groq, Gemini, Sarvam, ElevenLabs"]
```

For a larger setup on Google Cloud Run and Cloud SQL, see [docs/DEPLOY.md](docs/DEPLOY.md).

## Known limitations

- Sico is an experiment on this branch. It needs a laptop and a USB cable, and it is slow. See the
  [test log](docs/sico/TEST_LOG_2026-12-28.md#8-limits-today).
- WhatsApp is the only app with a crawled map. Other apps use recipes, the knowledge base or the live screen agent.
- Apps protected by App Lock must be unlocked before Saarthi can read them.
- Some phone makers stop background services. Turn off battery optimisation for Saarthi if it stops.
- Google Play restricts apps that act through accessibility, so the Action Mode build is installed
  directly. The guide build is the Play candidate.
- Some Tamil, Hindi, Kannada, Telugu and Malayalam text still needs review by native speakers.

## Documentation

| Document | Covers |
|---|---|
| [Technical reference](docs/REFERENCE.md) | Settings, API routes, database, scripts, troubleshooting |
| [Architecture notes](docs/ARCHITECTURE.md) | Guide Mode turn sequence, planning and reliability |
| [Action Mode progress](docs/ACTION_MODE_PROGRESS.md) | What was built and how it was checked |
| [Sico: overview](docs/sico/README.md) | How Saarthi works with Sico, how to run it, settings |
| [Sico: findings](docs/sico/FINDINGS.md) | Models compared and what we learned |
| [Sico: full test log](docs/sico/TEST_LOG_2026-12-28.md) | Devices, model, every run, every fix, next steps |
| [Decisions](docs/decisions.md) | Why key choices were made |
| [Design system](docs/DESIGN_SYSTEM.md) | Colours, type and components |

## License

MIT. See [LICENSE](LICENSE). Parts of the app adapt MIT-licensed work from Maga and Freefall; these and the
bundled fonts and icons are credited in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
