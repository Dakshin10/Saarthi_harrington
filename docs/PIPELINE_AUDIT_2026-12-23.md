# Saarthi pipeline audit, 23 December 2026

Branch `feat/action-mode`, commit `fab2f5e`. This was a read-only audit: no code was changed.

Paths starting with `K/` mean `mobile/android/app/src/main/kotlin/ai/saarthi/`. Paths starting with `B/` mean `backend/app/`.

## 1. Summary

1. **Gemini vision is slow because of how it is used as well as the model itself.** One call takes 3.9 to 7.4 s in the project's own live measurements. In Gemini-primary mode the app makes that call on every new step screen, even when the accessibility tree has already found the button.
2. **Gemini vision is switched off in the config that was checked.** The local `.env` has `VISION_CLOUD_ENABLED=false`, the production template has no Gemini or cloud-vision settings, and release builds carry no redaction token. Text planning runs on Groq by default. If navigation is slow with these settings, the delay comes from the planning turn (median 6.2 s in the 7 December log), not from Gemini.
3. **Two pipelines are dead:** the LangGraph `vision_fallback` node and the Circle-to-Ask image path.
4. **CI has never passed.** All 13 recorded CI runs failed. On `main`, three of six jobs fail, and the scheduled knowledge-base check fails at its install step.
5. **The production embedder cannot load.** The Dockerfile does not install `sentence-transformers`, so semantic search uses hash embeddings.

Not checked: the live server's real environment values, and behaviour on a physical phone.

## 2. Is Gemini used for vision?

| Path | Model | State |
|---|---|---|
| `/vision/ground` (guide navigation) | `gemini-4-hydrogen` | Coded as primary; refused while `VISION_CLOUD_ENABLED=false` |
| `/vision/select` (fallback) | Groq `qwen/qwen3.8-27b` | Same cloud switch and gates |
| LangGraph `vision_fallback` | Groq vision | Unreachable |
| Circle-to-Ask image | Groq vision | Always refused; answers from text only |
| Intent, planning, live agent | Groq `gpt-oss-20b` and `gpt-oss-120b` | Default. Gemini only with `LLM_PROVIDER=gemini` |

To confirm production, check `VISION_CLOUD_ENABLED`, `VISION_REDACTION_ENGINES_ALLOWED`, `GEMINI_API_KEY` and `LLM_PROVIDER` on the server.

## 3. Where the time goes

| Stage | Time | Source |
|---|---|---|
| On-device OCR | median 418 ms, max 1504 ms | `docs/VISUAL_GROUNDING.md` |
| Gemini grounding call | 3.9 to 7.4 s, one timeout at 8 s | same; synthetic images |
| Gemini tokens per call | about 3,640 in, 454 to 805 out | same |
| Full voice turn | median 6.2 s, p95 14.5 s, max 20.2 s | `logs/latency.jsonl`, 35 turns |
| Speech to text (Sarvam) | median 249 ms, p95 743 ms | `backend/logs/latency.jsonl` |
| First TTS byte (Sarvam) | p95 380 ms, max 15.7 s | same |

`backend/logs/latency.jsonl` also holds 2,004 `vision_ground` rows, all at or under 103 ms. A real Gemini call cannot be that fast. The rows most likely come from test runs, which write to the same file by default. Do not use them as a measure of Gemini speed, and treat the voice numbers from that file with the same care.

## 4. Navigation and Gemini: problems and fixes

### N1. Gemini runs when it is not needed (critical)

- **Where:** `K/perception/PerceptionCoordinator.kt:46`, `K/accessibility/SaarthiAccessibilityService.kt:3827`.
- **Problem:** `cloudPrimary = cloud != null` sends every new step screen to Gemini. If accessibility already has the target and Gemini agrees, the only change is the label `cloud_confirmed`. If Gemini disagrees, accessibility still wins. The call costs money and time but does not change the target.
- **Fix:** Use this order: accessibility, then local OCR and icons, then Gemini only when those are missing or ambiguous. Keep a cloud check only for steps whose completion cannot be read locally. Show the local ring immediately and never make it wait for the cloud.

### N2. All stages run one after another (high)

- **Problem:** Screenshot, pixel copy, OCR, classification, full-frame redaction, JPEG, upload, Gemini, fusion. OCR also runs when accessibility already resolved the target.
- **Fix:** Skip OCR when accessibility is confident. When the cloud may be needed, prepare the redacted image while local matching runs. Crop to the relevant region where policy allows.

### N3. Timeouts stack (high)

- **Where:** `B/core/config.py:172,207`, `K/net/BackendClient.kt:422`.
- **Problem:** The Gemini deadline is 12 s, the phone's vision read timeout is 16 s, and the Groq fallback can then start with its own 6 s server limit. Added up with OCR, the worst case is roughly 20 s or more.
- **Fix:** Use one total budget of about 6 s for the whole cloud stage, passed from phone to server. The Gemini API rejects deadlines below 10 s, but `client.py` already supports stopping the local wait earlier. Do not start the fallback when the remaining budget is under about 2 s.

### N4. Correct answers are thrown away as too old (high)

- **Where:** `perception_thresholds.json:12`, `SaarthiAccessibilityService.kt:4402-4415`.
- **Problem:** Freshness is 10 s counted from capture. An answer that takes 7 s leaves the ring only 3 s. It then expires and the app starts another paid call for the same, unchanged screen. This can make the ring flicker and use up to three calls per step.
- **Fix:** Do not expire a result by age while the screen's observation keys are unchanged. `applyVisualStateDecision` (line 4332) already works this way with `Long.MAX_VALUE`. Keep the age limit only for screens that cannot be compared.

### N5. A call in flight blocks the next screen (high)

- **Where:** `SaarthiAccessibilityService.kt:3770`, `3931`, `3146`.
- **Problem:** While `visualPerceptionInFlight` is true, a new screen is ignored and the old call is not cancelled. When the call ends, nothing starts analysis of the new screen; that waits for a later render event. Wrong-screen help is delayed for the same period.
- **Fix:** Give each analysis a generation number. Cancel the HTTP call when the screen changes, start the new analysis at once, and drop late answers from older generations. Do not delay local wrong-screen recovery for a cloud call.

### N6. A failed attempt is not retried (high)

- **Where:** `SaarthiAccessibilityService.kt:3945`.
- **Problem:** `lastPrimaryAnalysisKey` is stored before the analysis starts. If the screenshot fails or the function returns early, that screen counts as done.
- **Fix:** Store the key only after a completed analysis, or clear it on failure, with a limit of one retry.

### N7. A new Gemini client for every request (medium)

- **Where:** `B/vision/gemini/client.py:324-333`.
- **Problem:** `get_grounding_provider()` builds a new provider each time, so each request makes a new `genai.Client` and a new TLS connection. The provider's own docstring says one client per provider.
- **Fix:** Cache the provider with a key made from the relevant settings, as `B/llm/factory.py` does. Close it at shutdown. Sketch, not yet tested:

```python
_cached: tuple[tuple[object, ...], GroundingProvider] | None = None

def get_grounding_provider() -> GroundingProvider | None:
    global _cached
    if _override is not None:
        return _override
    settings = get_settings()
    if settings.saarthi_mock:
        return MockGroundingProvider()
    if not provider_configured(settings):
        return None
    key = (
        settings.gemini_api_key, settings.gemini_model, settings.gemini_use_enterprise,
        settings.gemini_project, settings.gemini_location, settings.gemini_timeout_seconds,
        settings.gemini_thinking_level, settings.gemini_media_resolution,
        settings.gemini_max_output_tokens, settings.gemini_transient_retries,
    )
    if _cached is None or _cached[0] != key:
        _cached = (key, GeminiHydrogenProvider(settings))
    return _cached[1]
```

### N8. The request is heavy (medium)

- **Where:** `B/core/config.py:205-208`, `B/vision/gemini/prompts.py`, `schemas.py`.
- **Problem:** High media resolution, a long prompt, and a large nested schema with free-text evidence and alternatives. The model has to generate 454 to 805 tokens before the phone can use anything.
- **Fix:** Return only target id or box, confidence, screen state and a reason code. Let the phone build the spoken text from its own templates. Test `MEDIA_RESOLUTION_MEDIUM`. Compare a faster model on the same evaluation images before changing it, because Hydrogen does not accept thinking levels below LOW.

### N9. Redaction blocks most uploads (high, privacy sensitive)

- **Where:** `K/perception/ScreenshotRedactor.kt:81,138`, `B/core/config.py:190`.
- **Problem:** The allowed uncovered-text ratio is zero, so one uncovered 4x4 edge cell blocks the image. The docs report that only 1 of 6 harmless screens could be uploaded, in a test that is stricter than the real service. The time for OCR and redaction is spent and then nothing is sent.
- **Fix:** Do not simply raise the limit. Mask the uncovered cells themselves, or send only a redacted crop around candidate icons, then verify again. Measure the pass rate on a labelled screen set and require zero leaked text.

### N10. Release builds cannot use cloud vision (high)

- **Where:** `mobile/android/app/build.gradle.kts:77,139,148`.
- **Problem:** `REDACTION_ENGINES_ACCEPTED` is filled only for debug. Release is empty by default, and `demo` inherits from release.
- **Fix:** After device acceptance passes, set the qualified token for release and the same token in `VISION_REDACTION_ENGINES_ALLOWED`. Add a startup log line on both sides that states why cloud vision is off.

### N11. Smaller navigation flaws

| Problem | Where | Fix |
|---|---|---|
| `networkAvailable = true` is hard-coded, so an offline phone waits for a network failure | `SaarthiAccessibilityService.kt:4118,4302` | Read `ConnectivityManager` |
| "User acted" state changes when the stage is built, not when a request is sent | same, `4130-4131` | Update it on send |
| Code default is 3 vision calls per task and 20 per day, which every-screen use exhausts quickly | `B/core/config.py:165-166` | N1 fixes the main cause; then set limits from measured use |
| The overlay is hidden for capture on Android 11 to 13 and can flicker | capture path | Fewer captures through N1; use window capture where supported |
| With `LLM_PROVIDER=gemini`, an 8 s minimum timeout overrides the 2.5 to 5 s budgets | `B/core/config.py:107` | Keep Groq for planning |

### Expected result

These are estimates, not measurements. With N1, screens where accessibility finds the target need no cloud call at all. For the remaining screens, N2, N3, N7 and N8 should reduce the time, and N3 caps the cloud stage at about 6 s.

## 5. Broken pipelines

### P1. `vision_fallback` node is unreachable (high)

`B/agent/graph.py:24` requires `state.visual_image_bytes`, but no code ever sets it to an image. The README still describes the node. **Fix:** delete the node and its documentation, since `/vision/ground` replaces it.

### P2. Circle-to-Ask never uses the image (high)

The server check always ends in `screen_policy_missing` (`B/vision/policy.py:144,236`). **Fix:** send the same screen-policy proof that `/vision/ground` uses, or remove the image field and describe the feature as text only.

### P3. CI fails on every run (critical)

Run 50663370941 on `main`:

| Job | Cause | Fix |
|---|---|---|
| Backend | Ruff reports 51 errors, so mypy, the tests and the evaluation gate never run | Fix Ruff, then the mypy errors (8 to 12 depending on installed packages) |
| Android | Gradle 8.14.0 is below the 9.3.1 minimum of the Flutter version CI installs | Pin the Flutter version in CI |
| Flutter | CI's newer Flutter marks `material.dart` as deprecated, and `flutter analyze` fails on it | Same pin; it passes locally on 3.47.8 |
| KB freshness (scheduled) | `backend/requirements.txt` does not exist | Install from `pyproject.toml` |

After the pin, the Flutter job would still fail on the tests listed in section 7. `pyproject.toml` also pins `ruff ^0.4` while using rule `SIM905`, which that version does not know, so the declared version cannot start. Raise the pin.

### P4. Semantic search uses the hash fallback (high)

`backend/Dockerfile` does not install `sentence-transformers`, so `B/integrations/embedder.py` falls back to hash vectors. Those match shared words and letters, not meaning, which hurts cross-language requests. `/health/ready` treats `fallback_hash` as healthy and hides it. **Fix:** install the model in the image, or use a hosted embedding API. Then run `scripts/reembed.py` and report the fallback as degraded.

### P5. Long connections can use up the database pool (high)

The engine uses SQLAlchemy's default pool, at most 15 connections (`B/db/database.py`). The Docker image installs FastAPI without a version pin, and current FastAPI closes `yield` dependencies only after the response ends. As a result:

- Each open family dashboard stream (`B/api/v1/companion_events.py`, `/stream`) holds one connection for as long as it is open.
- An open session WebSocket holds one until its first commit, and again during each model call.
- A `/voice/listen` turn holds one for the whole recording.

About 15 open dashboards could block every other request. This follows from the source and was not load-tested. **Fix:** in streams and sockets, open a short session for each database operation and close it before streaming or calling a model. Set the pool size explicitly.

### P6. Plan-ahead checks can overwrite each other (high)

`B/api/v1/sessions.py:1037,1354`: each screen starts a background task that reads the session, changes it and saves it, with no per-session lock. Two fast screen changes can lose progress. These tasks also send on the WebSocket without `ws_send_lock`, and nothing logs their exceptions. **Fix:** use one lock per session, send under `ws_send_lock`, and log failures in the done callback.

### P7. The phone can give up before the server (high)

The phone waits 15 s for an utterance (`mobile/lib/core/backend_api.dart:203`), but logged turns reach 20 s with a p95 of 14.5 s. On timeout the phone drops the session and uses an offline plan. **Fix:** give the server a total turn budget of about 10 s and return a progress message before then.

## 6. Other flaws

### Planning and speed

| Problem | Where | Fix |
|---|---|---|
| Memory search, KB plan and destination search run in series for each query variant | `B/agent/nodes/plan.py` | Run them with `asyncio.gather`, each with its own DB session, and stop at the first strong match |
| Model calls are chained: app map, planners, grounded plan | same | One total budget; skip later layers when it is spent |
| KB errors are swallowed without a log, so a broken KB looks like "no match" | same | Log the error type and layer |
| Raw screen content goes into the last prompt without an untrusted-data wrapper (prompt injection risk) | same | Trim it and wrap it as untrusted data |
| Live agent calls the fast model, then the reasoning model, in series | `B/agent/nodes/live_agent.py` | Route hard cases straight to the reasoning model |
| Live agent cache has a time limit but no size limit | same | Use a bounded LRU cache |

### Action Mode

| Problem | Fix |
|---|---|
| Server work can take 2 x 15 s, which equals the phone's 30 s limit (`ActionRunCore.kt:589`), so the phone may stop first | Cap server steps at about 12 s in total |
| One `vision_not_grounded` disables vision for the rest of the run | Disable it for that screen only |
| A vision timeout ends the run as failed | Re-read the screen and retry once |

### Language

Some lines are fixed Tanglish, whatever language the user chose. Examples are `live_agent.py:606`, `plan.py:975` and `plan.py:1006`, with more in `recover.py`, `resolve.py`, `safety.py` and `sessions.py`. `respond_node` does not translate them, so a Hindi or English user may hear Tanglish. **Fix:** move every line to `prompts/messages.py` and add a test that rejects literal `speech_text` strings in nodes. Also, `lint_speech_text` cuts at 15 words, sometimes mid-sentence; cut at a sentence end instead.

### Security

| Severity | Problem | Fix |
|---|---|---|
| High | `/devices/register` needs no proof and has no rate limit. Per-device limits can be bypassed by registering again, which spends paid API quota | Limit by IP, add Play Integrity, add global daily caps |
| High | `docker-compose.yml` has a public default `JWT_SECRET`. The same secret signs admin tokens | Refuse to start outside development with a default or short secret; use a separate admin key |
| High | Release builds use the debug signing key (`build.gradle.kts:143`) | Create a release key and keep it out of git |
| Medium | Compose runs `--reload`, mounts the source and uses a fixed database password | Add a separate production compose file |
| Medium | The pairing limiter counts by client IP. The family site proxies all users through one address, so ten wrong codes can block everyone for ten minutes | Pass a trusted client IP from the proxy, and also limit by code |
| Medium | CORS allows every origin with credentials (`B/main.py:111-112`) | List the real origins |
| Medium | The usage-anomaly check in `B/core/ratelimit.py` is never called | Call it or delete it |

### Operations and code health

- Tests write into `backend/logs/latency.jsonl` by default. Set `LATENCY_LOG` to a temporary path in `conftest.py`.
- `StepEvent.latency_ms` is always 0, so per-step speed cannot be tracked. Store the real value and log model, provider and stage.
- `DEPLOY.md` and `.env.prod.example` describe Google Cloud, but the deployment is on AWS Lightsail. The template also omits all Gemini and vision settings.
- `DEPLOY.md` says to run `scripts/reembed.py` from `backend/`, but the script is in the root `scripts/` folder.
- The Docker image installs mostly unpinned packages, so each build can differ. Use a lock file.
- Tables change through `create_all` and hand-written `ALTER TABLE` statements beside Alembic. Use Alembic only.
- `SaarthiAccessibilityService.kt` has 4,435 lines and `sessions.py` has 1,562. Move the vision code out of the service first, because most of N1 to N6 touches it.
- `docs/BUGS.md` marks many fixes as unverified on a phone, and grounding acceptance is still pending.
- On Windows the backend tests need `tzdata`, which is not in `pyproject.toml`.

## 7. Test results

| Suite | Result |
|---|---|
| Backend tests | 1,404 passed |
| Backend Ruff and mypy | Failed: 51 Ruff errors, 8 to 12 mypy errors |
| Android unit tests | Guide 976 and Action 1,076, none failed |
| Flutter tests | 853 passed, 50 failed |
| Flutter analyze (3.47.8) | Clean |
| Family site tests, types and lint | 88 passed, clean |
| Secret, guide-only and action-isolation scripts | Passed |

The Flutter failures appear to be mostly golden images. The golden files were last updated about an hour before the home-screen restyle was committed, so many are probably out of date; review each one before updating it. One is a behaviour test that also fails on its own: `backend_api_test.dart:270`, "A slow backend keeps the voice screen open, then guidance starts once". It expects `voice_session_orb`, which is not found. Either the new conversation page dropped the slow-backend state or the test is out of date.

The backend tests do not show that live Gemini grounding works, because they use mock models.

## 8. Order of work

1. **Navigation speed:** N1, N4, N5, N6, then N3 and N7. These need no new privacy decision.
2. **Safety net:** P3, so later changes are checked, plus test-log isolation and real step timing.
3. **Reliability:** P5, P6, P7 and the security items marked high.
4. **Answer quality:** P4 and the language fixes.
5. **Cloud vision for real users:** N8, N9, then N10 after phone acceptance.
6. **Cleanup:** P1, P2, deployment docs, splitting the large files.

Measure before and after on a phone: time from screen change to ring, cloud calls per task, share of screens resolved locally, and share of answers dropped as stale.
