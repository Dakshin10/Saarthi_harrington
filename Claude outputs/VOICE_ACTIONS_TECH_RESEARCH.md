# Voice → "do it by itself": technology research (Dec 2026)

Question: when a senior speaks a command, what is the best current technology for Saarthi to
carry it out on its own?

## 1. The rule that decides everything: Google Play Accessibility policy

Saarthi taps other apps through an AccessibilityService, so this policy limits what is allowed.

- Prohibited: any Accessibility API use that lets an app "autonomously initiate, plan, and execute
  actions or decisions".
- Allowed: "deterministic, rule-based automation, where behavior follows a static, human-defined
  script" ("If Trigger X occurs, perform Action Y").
- Exception: apps with `isAccessibilityTool="true"` may be autonomous, but only if their primary
  purpose is helping people with disabilities. Cognitive impairments qualify. "Elderly" or
  "low literacy" are not named. A "general assistant that is voice-activated" does not qualify.
- Non-accessibility-tool apps need an in-app prominent disclosure with affirmative consent
  (not only in the privacy policy) and a permission declaration form.
- Oct 29 2026 update: clarified `isAccessibilityTool` usage and disclosure rules. AppFunctions must not
  deceive AI agents, bypass security controls, or interfere with other apps.

**Consequence for Saarthi:**
- An LLM that looks at the screen and decides which taps to make (a GUI agent) is the prohibited pattern.
- A fixed command → fixed action table ("turn on Wi-Fi" → tap the Wi-Fi switch in Settings) fits the
  deterministic carve-out. This is an inference: the page does not name this exact case, so confirm it in Play review.
- So: let an LLM *understand* the words, but keep *execution* deterministic.

## 2. Options compared

### A. Understanding the command (speech → intent)

| Tech | What it is | Fit for Saarthi |
|---|---|---|
| **Own rule grammar** (VoiceActionMatcher in `VOICE_ACTIONS_PROMPT.md`) | Verb × target lexicon, 6 languages, offline | **Best first layer.** Instant, offline, deterministic, Play-safe. |
| **FunctionGemma 270M** (Google, Gemma 3 based) | Tiny on-device function-calling model, ~283 MB, runs via LiteRT-LM. Google's "Mobile Actions" demo: torch, calendar, etc. | Good offline fallback for phrasings the grammar misses. Fine-tuned version: 82.3% on MobileActions. One informal 20-command test: 6/20 vs Gemini 13/20. English-centric, so it would need Indic fine-tuning. |
| **Gemini Nano via ML Kit Prompt API** (function calling) | On-device, structured tool calls, Schema API | Preview. Needs Gemini Nano 4 and supported devices (best on Pixel). Not reliable on iQOO yet. |
| **Cloud LLM function calling** (Gemini / Claude through Saarthi backend) | Fixed tool list, model only picks tool + args | Best accuracy on messy Hinglish / Tanglish. Needs network. Send the text only, never the screen. |
| **Picovoice Rhino** (speech-to-intent, offline) | Grammar-based, on-device | No Indian languages publicly; commercial only. Skip. |

### B. Hearing the command (speech → text, Indian languages)

| Tech | Notes |
|---|---|
| **Sarvam Saaras** (v3/v4) | 22 Indian languages + English, WebSocket streaming, ~₹0.49/min reported. Indic-first, handles code-mixing. Version and price differ between sources: check Sarvam's site. |
| **AI4Bharat IndicConformer** | Open, MIT, 600M params, 22 languages. Self-hostable; streaming not confirmed. Offline / own-server option. |
| **Deepgram Nova-3** | Streaming; Hindi, Indian English, Tamil, Telugu, Kannada, Bengali, Marathi. Good global fallback. |
| **Gnani Prisma** | Vendor claims <200 ms streaming and Hinglish handling. Unverified. |
| Android `SpeechRecognizer` (on-device) | Already in Saarthi (`DeviceSpeechRecognizer`). Free, offline on many phones; quality varies by OEM. |

Most accuracy figures here come from vendor blogs. Test on your own seniors' recordings.

### C. Doing the action (intent → device)

| Tech | Status | Fit |
|---|---|---|
| **Direct Android APIs** (CameraManager torch, AudioManager volume/ringer, AlarmClock, Settings.System brightness) | Stable | **Use first.** No screen-tapping at all. |
| **Settings.Panel + one deterministic accessibility tap** | Stable | For Wi-Fi / Bluetooth / data / location, which Android does not let apps toggle directly. Fixed script = Play-safe pattern. |
| **AppFunctions** (Android 16+, Jetpack) | Experimental preview. Only privileged system assistants (Gemini) can call *other* apps' functions. | Third-party Saarthi **cannot** use it to control WhatsApp etc. Useful the other way: expose Saarthi's own functions ("add medicine", "call family") so Gemini can call Saarthi. Later work. |
| **App Actions / Built-in intents** (older) | Still works via shortcuts; `actions.xml` deprecated | Superseded by AppFunctions. Skip. |
| **Gemini Computer Use** (screenshot → tap coordinates, Android actions like `open_app`, `long_press`) | API reported GA Nov 2026 (dates differ between sources) | Powerful, but it is exactly the "autonomous plan and execute" pattern Play prohibits for non-accessibility-tool apps. Also sends screenshots to the cloud. **Do not use for execution.** |
| **Open-source GUI agents**: DroidRun (MIT, reports 91.4% on AndroidWorld with GPT-5, vendor-reported), OpenGUI (BUSL-1.1, not open source), OAssist (MIT, TalkBack-first), OpenDroid, MobileUse | Research / hobby grade | Same policy problem. Useful only as reference code for reading accessibility trees, and for an internal test harness. |

## 3. Recommended stack for Saarthi

```
mic ─► STT (device SpeechRecognizer → Sarvam Saaras streaming when online)
     ─► SafetyGuard / ScamGuard (unchanged, always first)
     ─► Intent:
          1. Rule grammar (VoiceActionMatcher)          offline, instant
          2. FunctionGemma 270M, Indic fine-tune        offline fallback (phase 2)
          3. Backend LLM function calling, fixed tools  online fallback
     ─► VoiceActionPolicy (instant / confirm / blocked)
     ─► Executor, in this order:
          a. direct Android API
          b. Settings.Panel + single verified accessibility tap (allow-listed Settings packages)
          c. fall back to the normal teaching guide
     ─► spoken result + undo window
```

Why this shape:
- The LLM only *chooses from a fixed list* of actions; it never plans taps. Execution stays
  deterministic, which keeps Saarthi inside the Play carve-out.
- Offline first: seniors on poor networks still get torch, volume, alarm, Saarthi settings.
- No screenshots leave the phone for this feature.

## 4. Policy steps before shipping

1. Prominent in-app disclosure + explicit "Do it for me" opt-in (already in `VOICE_ACTIONS_PROMPT.md`).
2. Resubmit the Accessibility permission declaration form describing the fixed action table.
3. Decide whether to claim `isAccessibilityTool`. Only defensible if Saarthi's primary purpose is framed
   around cognitive or vision impairment, not "seniors". Without it, stay strictly deterministic.
4. Check the Play Policy Deadlines page for the Oct 29 2026 changes (not fetched in this research).

## 5. Later (phase 2+)

- Fine-tune FunctionGemma on Hindi/Tamil/Kannada/Telugu/Malayalam command data for a fully offline fallback.
- Expose Saarthi's own features as AppFunctions so "Hey Google, ask Saarthi to add my BP tablet" works on Android 16+.
- Use DroidRun / Gemini Computer Use only inside an internal QA harness to auto-test guides, never in the shipped app.

## Sources

- Google Play — Use of the AccessibilityService API: https://support.google.com/googleplay/android-developer/answer/10964491?hl=en
- Google Play — Policy announcement Oct 29 2026: https://support.google.com/googleplay/android-developer/answer/18100766?hl=en
- Android AppFunctions docs: https://developer.android.com/ai/appfunctions
- 9to5Google — AppFunctions and Gemini: https://9to5google.com/2026/02/25/android-appfunctions-gemini/
- Google Developers Blog — On-device function calling (AI Edge Gallery): https://developers.googleblog.com/on-device-function-calling-in-google-ai-edge-gallery/
- arXiv 2609.25373 — Extending FunctionGemma for mobile function calling: https://arxiv.org/abs/2609.25373v1
- Android Police — Gemini vs FunctionGemma, 20 commands: https://www.androidpolice.com/gave-gemini-and-tiny-offline-model-same-20-phone-commands-offline-surprised-me/
- ML Kit GenAI Prompt API function calling: https://developers.google.com/ml-kit/genai/prompt/android/function-calling
- Gemini API computer use: https://ai.google.dev/gemini-api/docs/generate-content/computer-use
- AlphaSignal — Gemini Computer Use GA: https://alphasignal.ai/news/google-ships-gemini-computer-use-to-let-ai-click-type-and-scroll
- DroidRun benchmark: https://droidrun.ai/benchmark/
- OpenGUI: https://github.com/Core-Mate/OpenGUI
- OAssist: https://github.com/outsidepro-arts/OAssist
- Picovoice Rhino: https://picovoice.ai/platform/rhino
- Gramosoft — Indian speech models 2026: https://blog.gramosoft.tech/best-speech-models-indian-languages/
- Vexyl — Indian STT APIs: https://vexyl.ai/speech-to-text-api-indian-languages/
- Dialnexa — STT for Indian voice agents: https://dialnexa.com/blogs/best-speech-to-text-models/
- Gnani STT: https://www.gnani.ai/speech-to-text-api
