# Saarthi AI — Privacy & Data Flow (DPDP Act 2023 Readiness)

## 1. On-Device vs. Cloud Data Flow
All cloud processing is hosted in **Mumbai, India (`asia-south1`)**.

| Data Category | Stays On-Device | Sent to Cloud (`asia-south1`) | Retention / Notes |
|---|---|---|---|
| Raw screen text, phone numbers, UPI IDs, emails, cards, Aadhaar | **Yes** (`Redactor.kt`) | **Never** | Masked locally (`[phone]`, `[upi]`, `[email]`, `[card]`, `[account]`) before leaving device. |
| Passwords, OTPs, banking/UPI apps, `FLAG_SECURE` screens | **Yes** (`SensitiveScreenDetector.kt`) | **Zero screen content** (only `SENSITIVE` halt signal) | Overlay closes immediately; never waits on network. |
| Scam call state (`READ_PHONE_STATE`) | **Yes** (`ScamGuard.kt`) | **Never** | Local pause/warn prompt during active call + payment/remote-access app. |
| Redacted `ScreenSnapshot` / `ScreenDiff` | Prepared on device | **Yes** (TLS/WSS) | Ephemeral Redis session TTL (30 min) for live guidance; discarded after session. |
| Voice audio | Captured on device | **Yes** (TLS/WSS to Saarthi, then Sarvam; ElevenLabs only if Sarvam fails) | Streamed for speech-to-text and live captions; held in memory for the turn only, never stored by Saarthi. Per-phone daily cap. |
| Words Saarthi speaks (Natural voice, default on) | Off in Settings > Natural voice: phone voice only, nothing sent | **Yes** (guidance text only, never screen content) to Sarvam; ElevenLabs only if Sarvam fails | Synthesized audio cached on the backend by a hash of the text; the phone keeps recent clips in memory only. |
| Opt-in Trace Logs (`consent_trace = true`, default `false`) | Opt-in only | **Yes** (redacted steps only) | Passed through `assert_trace_pii_free`; user can delete anytime. |
| Smart sight (`visual_fallback = true`, default `false`) | **Yes**: screen pictures for local perception stay on the phone (Phase 3: Circle-to-Ask no longer uploads images) | **No pictures** | Pictures are processed in memory on the phone and discarded. |
| Cloud Vision (separate consent, default OFF; server switch `VISION_CLOUD_ENABLED`, default `false`) | Each screen is classified on the phone (`ScreenRiskClassifier`, policy `2026-12-13`; see `docs/VISUAL_GROUNDING.md` §6). **Password, PIN, OTP, card security code, login and payment-authorisation screens send nothing** (`BLOCK_CLOUD`), and neither does any screen the phone cannot classify (`LOCAL_ONLY_UNCERTAIN`: OCR missing, failed, stale or from an unregistered engine). On other screens, private values (account and card numbers, balances, amounts, emails, UPI ids, PAN, IFSC) and all non-label text are **solid-filled on the real pixels** and read back; if any fill cannot be verified, **nothing is sent**. The original screenshot is never uploaded. The decision is per screen, not per app; deny-listed banking and UPI apps still halt guidance entirely | **Only when consent, the server switch and a registered redaction engine all allow it**: one redacted JPEG crop (≤ 768 px, ≤ 300 KB) with numbered boxes, candidate ids, already-redacted accessibility labels, the step target text, the screen policy and a redaction report (exact engine token, filled regions, SHA-256 of the image, frame id); sent to Saarthi, then to Google (model `gemini-4-hydrogen`, with the user's task text and completed step captions; disclosure `2026-12-13`) or, for older consents or when Gemini is unavailable, to Groq (model `qwen/qwen3.8-27b`). The server re-checks the policy, the engine token and the fills in the decoded image, and refuses on any mismatch | Image held in memory for the call only, never stored or logged; counts, tokens and cost estimates are kept per day. **Live transmission is disabled**: the phone's engine registry and the server allowlist (`VISION_REDACTION_ENGINES_ALLOWED`) are both empty until the device privacy acceptance tests pass. Redaction is automatic and can miss things that OCR does not detect; the server can verify the declared fills, not that every private value was found. |
| Local Medicine Reminders (`med_reminders.dart`) | **Yes** (`SharedPreferences` / local phone schedule) | **Only** dose status (`taken`/`due`/`snoozed`) if `consent_family_status = true` | Prescriptions, symptoms, and conversations never leave device. |
| Opt-in Family Status View (`/family`, default `false`) | Opt-in only; revocable any time (`POST /v1/family/pair/revoke`) | **Only** dose rings, safe task counts & safety hold badge | Passwordless `saarthi://pair` 6-digit code; SHA-256 caregiver token; zero transcripts or screen text ever exposed. |

**State-aware grounding (decision D16)** sends nothing new. Gemini reads the same redacted image and the same task text, and it now also reports whether the requested setting is already ON or OFF, with the visual evidence it used. The phone compares that reading with the accessibility tree's own checked state, on the phone. Server logs record only enum codes (`outcome`, `next_action`), never the evidence text. Every gate listed above still runs first, and any failed gate means no screenshot reaches Gemini. Saarthi still never taps, swipes, types or toggles anything: it only highlights and speaks.

**Gemini-first demo path and financial apps (decision D17)** send no new kind of data.
- **Text reasoning:** with `LLM_PROVIDER=gemini`, intent and planning text go to Google (`gemini-4-hydrogen`) instead of Groq. This is the same redacted text as before.
- **No other provider:** with `VISION_GROQ_FALLBACK_ENABLED=false`, no screenshot is ever re-sent to another provider. A Gemini failure is reported to the user, who can retry or stop.
- **Financial apps:** deny-listed apps stay held as a whole by default. Per-screen classification is a migration behind a switch that fails closed: unreadable, credential, payment and unclassified screens are held. Shadow counters keep reason codes only.
- **OCR redaction engine:** it was qualified on synthetic screens on one test device (0 leaks across 216 values; `docs/VISUAL_GROUNDING.md` §9.5). It is accepted only in the debug build and on the development backend. Production uploads stay off.

**Progress-aware guidance (decision D18)** adds only task text the phone already had. It sends the last instruction Saarthi gave, the name of the control it pointed at, and whether the screen changed since then. Two privacy rules are new:
- **Notification shade and Quick Settings** (`com.android.systemui`): every text line is filled before upload except exact generic control words such as "Wi-Fi" or "Flashlight". Sender names, message previews and notification titles never reach Gemini. A screen with an OTP notification is held on the phone.
- **Diagnostics:** server logs add ids, the prompt version, image size and a hash prefix, and labels and confidences. They never add image bytes, evidence text or screen text beyond the model's short target name.

The draggable guidance panel takes touches only on its own grip and buttons. The callout text never takes touches, so taps there reach the app beneath.

## 2. User Controls & Per-Device Deletion
- **Trace Logging** (`consent_trace`), **Smart sight** (`visual_fallback`), **Cloud Vision** (`vision_consent`, explicit agreement to a versioned disclosure) and **Family Status Sharing** (`consent_family_status`) default to **OFF**. Revoking Cloud Vision takes effect on the phone at once, even offline, and the server re-checks consent on every request.
- Device deletion also removes Cloud Vision consent and per-device vision usage counters.
- **Per-device deletion:** `DELETE /v1/devices/me` and `DELETE /v1/devices/me/data` delete the `Install` record (cascading `Preference`, `Consent`, `Session`, `TaskRun`), and delete all `TraceLogRow` entries for that `install_id`.

## 3. DPDP Act 2023 Legal-Review Flags
> [!IMPORTANT]
> The following items require formal legal counsel sign-off prior to public launch in India:
1. **Verifiable Consent & Elder Caregiver Flows:** Confirm notice language (EN/TA/HI) satisfies Section 5 itemized notice requirements under India's Digital Personal Data Protection Act, 2023.
2. **Cross-Border Subprocessor Addendum:** Sarvam (STT/TTS), ElevenLabs (fallback STT/TTS), Groq (Cloud Vision, Qwen 3.8 27B) and Google (Cloud Vision grounding and optional Search research, Gemini 4 Hydrogen; decision D13) endpoints must be verified for India data residency or covered by approved DPDP cross-border transfer terms.
3. **Data Principal Rights & Grievance Officer:** Populate Data Protection / Grievance Officer contact details in the Play Store privacy policy URL and in-app Consent screen before production release.
