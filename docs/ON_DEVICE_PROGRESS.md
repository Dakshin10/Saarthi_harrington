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

