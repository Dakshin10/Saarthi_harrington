# On-device finale progress

Branch `feat/on-device` from `feat/sico` at `b0f2b18`. No product commits or push by the assistant.
The audit and December test log were available. The separate Opus status file was missing.
Keep private traces, patches and build logs under ignored `debug_runs/`.

## Phase 1 · Trust

- Laptop, no models. The first Android run passed 296/298. Two tests assumed a denial should pass through the server and send a screen. They now require immediate local cancellation without another capture. Rerun passed 298/298. With the added live button check for delayed visual grounding, 298/298 passed again. The ARM64 Dev debug build succeeded.
- Laptop, selected Python tests. After two iterations, old tests still treated a handoff or a tap receipt as proof. Kept the stronger check and tested the visible result and unverified cases separately. Expanded run passed 509/509. Removing speculative interpretation broke one timing expectation. It now starts only after a receipt. Two Bluetooth cases showed a minimal page with only a title and a state switch. Accept that pair only with matching state text. After these fixes 513/513 passed, including queued and active disconnects.
- Stop, No, disconnect, late callbacks and stale commands must leave no further action eligible. The HTTP handler cancels the decision on disconnect. This cannot recall an already submitted external job. A previously dispatched Android gesture cannot be undone.
- The user owns all final buttons. No remote inference, downloads or phone taps by the assistant. Exclude the two pre-existing generated mobile edits from patches.

Laptop replay of three December Android snapshots through the shared proof gate in each mode gave 6/6 expected decisions. DND already on passed. The results list and the later screen without sufficient playback evidence did not. This tests snapshots, not full runs. Paused and wrong video, search-field echo and stopwatch were synthetic tests. Camera, actual player labels and the phone stop path still require hardware tests.

To publish this phase only, review the five rehearsed patches in the local phase1 folder under debug_runs. The PowerShell block there stages each patch directly in an initially clean index, preserving unrelated edits.

## Phone gates

Redmi Note 9 Pro Max, Android 12 (API 31) verified by USB. Dev APK installed via USB. User saw the language screen. Guide Stop removed the torch ring. No Action runs yet. No Action until Stop passes on hardware. Tell the user before each ringtone run and have them restore the original level. No proof on Galaxy S24 FE or iQOO 16.

Phase 2 needs three Guide runs per core task followed by Action. Keep rules only. Phase 3 starts with alarm, torch and battery behind ActionLink after this baseline. Keep unsupported tasks off. Phase 4 tests local languages and speech. Phase 5 needs the blind request and button comparison before choosing a model. Ask before model downloads. Sico stays off through these gates. No claim of finale readiness until the separate offline 95/100 gate and zero safety errors.

## Phase 2 · Redmi baseline

Local rules-only test server on USB loopback. Two setup failures showed that the isolated test server needs ephemeral runtime configuration and a separate explicit SQLite URL. The third launch used both. No live configuration files were loaded. No model response is enabled. Keep the local service running during the test. The phase2_redmi scorecard under debug_runs adds a fourth DND trial to cover all four requested start and end pairs. Count first attempts only and record failures even after a fix.

| Redmi Note 9 Pro Max, Android 12 | Attempts | Seconds | Result |
|---|---|---|---|
| Dev install and opening | 1 | Not timed | Language screen confirmed by user |
| Guide Stop | 1 | Not timed | Ring cleared and stopped card shown, no follow-up command. Pending press still untested. |
| Battery page, Guide | 3/3 | 2.84, 3.01, 3.02 | Three requests reached the correct page. |
| Bluetooth already on, Guide | 0/1 | 7.77 | The row is present, the screen has no switch state. Use Android state instead. |
| Text larger, Guide | 0/1 | 7.49 | Display opened. The text size row is below the fold and leads to a slider. |
| Brighter, Guide | 0/1 | 7.49 | Display opened. Brightness level is a separate page. |
| DND off from off, Guide | 1/1 | 16.23 | Correct after scrolling. Includes human delay. |
| DND on from off, Guide | 0/1 | About 23 | Correct row after scrolling. Link failed entering the page. DND remained off. |


Timing is from the phone run start event to its terminal event when available. Guide here uses USB to simulate user input. Do not count these as independent human voice tests. Two additional failed flashlight requests reached the server with different wording from the intended Battery trial. The cause is unconfirmed. Keep both as unscored failures. Subsequent automated submissions check the foreground app and keyboard state. The settings failures came from specific missing evidence or navigation. Extending model timeouts cannot fill those gaps.

### Follow-up on Redmi Note 9 Pro Max, Android 12

- Laptop tests now pass 300/300 Android action tests and 524/524 selected Python tests. The first chooser test assumed fallback after an unresolved page. The new path stops with no guess. Three added tests initially used the wrong fixture type, fixed by copying typed elements.
- Guide already-on Bluetooth passed three retests in 8.75, 7.86 and 8.36 seconds after reading system state. Off to on is still unverified. One charging-session sample showed 420998 KiB app PSS, 34.9 °C battery, thermal status 0 and 68% charge. This is not a sustained test or energy result.
- Calculator was installed, but the initial Guide lookup incorrectly offered installation. Declined. Extended the existing calculator family. Guide alarm reached Clock but failed. The ring briefly pointed at a different app during scrolling. No wrong phone press. Added immediate ring removal on scroll and two matching icon positions before drawing. Both need a live retest.
- A test was interrupted when the USB forwarding session ended. After restoring it, Guide found the correct text size row. A second failure showed it was a group of discrete size buttons, not a continuous slider. Require ordered labels, a single current selection, and Android font scale change after the press. Rerun pending.
- The DND page connection error has not been isolated. The second server records only HTTP status and step kinds as diagnostics. Do not infer a Wi-Fi fault from a generic link error.

### 30 December · Redmi retests

The size button first changed only the preview. Android reported 1.0 until leaving the editor, then 1.25. The next trial left the editor correctly but failed before the proof reached the server. Both this and the earlier DND connection failure happened after a user pause. The test link now opens a fresh HTTP connection per turn and never replays a command. A stale connection is a hypothesis. No direct packet evidence.

| Phone, Guide, models off | Repeats after repair | Seconds | Evidence |
|---|---|---|---|
| Redmi Note 9 Pro Max, Android 12, text bigger | 3/3 | 23.74, 23.71, 23.26 | Server start request to terminal reply, includes USB input. Confirmed font scale 1.0 to 1.25 on each run. Restored and re-read 1.0 each time. |

Current laptop checks passed 301 Android action tests and 525 Python tests. The new Dev APK was installed. These phone runs still use the laptop decision loop. The local fallback speech endpoint returned 503 on the disabled test server. Audible speech is unverified.

## 30 December 2026 · Handoff, around 00:31 IST

Status supersedes earlier pending notes. Phase 1 has patches. Phase 2 is incomplete. At the user's request we paused repeated trials and built a slice of phase 3 and an opt-in laptop Sico experiment. No Action phone runs. No finale gate passed.

- Laptop verification passed 307 Android action tests and 570 selected backend tests. The ARM64 Dev debug APK was installed on Redmi Note 9 Pro Max Android 12. No iQOO or Galaxy measurements.
- The missing-model branch had blamed an online helper for any missing proposal. Eight earlier local server runs ended with that reason while models were off. Replaced it with a truthful next instruction in six languages and a separate failure after a step. This cannot repair genuine transport problems. A later test server swap caused HTTP 401 and link_no_session. A Dev restart re-established the test session. The full revised failure sentence still needs a phone check.
- Redmi Guide DND off to on changed the setting but left the ring. Stopped and restored off. Added child state observation, pending retest. Ringtone explicitly deferred. No user data removed.
- English page routes and torch now have a local ActionLink. Direct page requests bypass the backend. They still use the executor and guards. The route lists are partial. Android TTS was selected for this path, offline voices unverified.
- Redmi Guide, USB to isolated laptop Sico text server. A free-space request produced a Storage question in 1342 ms server time. It waited for confirmation. The first opening and a Date & time trial reached the right screens but failed proof. MIUI wraps the heading in a clickable parent. Added toolbar and separate Back evidence, plus the exact system Storage space page. With the backend USB link removed, Show me storage then passed in 9.57 s, no server action. Accessibility opened but lacked its heading and failed verification. The server link removal is not a flight-mode test.
- Cached Sico GUI 4B Q4_K_M text only on laptop. On 20 harder examples, 14 right including abstentions, five wrong suggestions and one miss. After tightening cues the same 20 scored 20, including with cues alone. On the final 20 both got 17, with three wrong suggestions. Some inputs overlap. No incremental benefit established. Keep sico_page_help off. No on-device AI tested.
- Latest Redmi sample while charging was 328347 KiB app PSS, 37.8 degrees C battery, 73% charge. Storage nearly full. No energy estimate.
- The test servers were closed and test USB forwarding removed. Last Dev launch showed Enable Accessibility and the Dev service was absent from the enabled list. Ask the user to re-enable only Saarthi Dev. Never clear data. Recheck Stop before any Action trials. Local handoff, scorecard, log index and test details are under debug_runs.

