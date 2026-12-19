# Saarthi Action Mode: Device Test, Fix and Polish Prompt (Claude Code, Opus 5.5)

For the friend's laptop with a Samsung Galaxy S24 FE connected by USB.

## Before you paste (human checklist, about 10 minutes)

1. Laptop has: the `Saarthi_harrington` repo on branch `feat/action-mode`, Android platform-tools (`adb`), JDK and Android SDK, Flutter, Python for the backend.
2. On the phone: Settings > About phone > Software information > tap Build number 7 times; then Developer options > turn on USB debugging. Plug in by USB and accept the "Allow USB debugging" prompt.
3. Samsung One UI traps:
   - **Auto Blocker** (Settings > Security and privacy) blocks installing apps over USB. Turn it off while testing.
   - Settings > Battery > set Saarthi to **Unrestricted**, or One UI may kill the accessibility service.
   - Accessibility > Installed apps > Saarthi (action) > turn on.
4. Use a **test setup**: a spare WhatsApp contact (your own second number or a friend who agreed), a test calendar, no banking apps open. Screenshots will contain whatever is on screen.
5. Put API keys in the backend `.env` yourself. Never paste keys into the chat.
6. Start the backend (`uvicorn`) on the laptop and make sure the phone can reach it (same Wi-Fi with the laptop IP, or `adb reverse tcp:8000 tcp:8000`).
7. Open Claude Code in `Saarthi_harrington` and paste the block below.

~~~~text
You are the test engineer and fixer for Saarthi's Action mode. Repo: current folder, branch feat/action-mode. A real Android phone (Samsung Galaxy S24 FE) is connected by USB. Your job: install the action build, drive it on the phone with adb, look at screenshots, find failures, fix the code, and repeat until the three flagship tasks are reliable and the product feels polished. Read docs/ACTION_MODE_PLAN.md and docs/ACTION_MODE_PROGRESS.md first (the Phase 5 section has the manual steps).

HARD RULES
1. Never read, print, copy or log .env files, API keys or tokens. Do not put secrets in files, commands or commits.
2. Test safely. Answer NO at every send, call, delete and install confirm. Never send a real message, place a call, change security settings, or open banking, UPI, Aadhaar or DigiLocker apps. Use only the test contact and test calendar the owner names. If you are not sure whether a screen is safe, stop and ask.
3. Screenshots and logs may contain personal data. Save them only under an untracked folder (add `eval/device_runs/` to .gitignore first). Never commit them, never paste them anywhere outside this session, and never upload them anywhere except what the app itself does by design. Delete them when I say so.
4. Branch feat/action-mode only. Small commits, one per fix, clear message. Never push, never touch main.
5. Keep the isolation rules: no action-only code in src/main or src/release. scripts/check_guide_only.sh and scripts/check_action_isolation.sh must keep passing.
6. Do not claim anything works unless you ran it on the phone and saw it in a screenshot or log. Report misses honestly.
7. Logs in the app stay text-free: timings and reason codes only. Do not add logging of screen text or typed text, even for debugging; use screenshots on the laptop side instead.
8. Do not disable safety checks (deny list, confirm gates, secure-field refusal, Stop) to make a test pass.

SETUP LOOP (do once)
- `adb devices` must show the phone as `device`. If `unauthorized` or empty, tell me exactly what to do on the phone and wait.
- Record device facts: `adb shell getprop ro.product.model`, `ro.build.version.release`, `ro.build.version.sdk`, `ro.build.display.id`. Put the real values in the results table. Do not assume the Android version.
- Build and install: the action debug APK (use the gradle task you used before). `adb install -r`. If install is blocked, tell me which Samsung setting to change.
- Enable the Saarthi action accessibility service: tell me exactly what to tap, or check `adb shell settings get secure enabled_accessibility_services` after I do it.
- Backend reachable from the phone: verify with a request from the phone side (for example `adb shell` curl-equivalent or the app's own status), not only from the laptop.

DRIVING AND OBSERVING (use these every cycle)
- Screenshot: `adb exec-out screencap -p > eval/device_runs/<run>/<step>.png`, then look at the image with the Read tool.
- UI tree: `adb shell uiautomator dump /sdcard/ui.xml` and pull it, to see what the accessibility tree really exposes (resource ids, bounds, clickable). Use this to debug why a target was not found.
- Logs: `adb logcat -c` before each run; after it, `adb logcat -d -v time` filtered to Saarthi tags and AndroidRuntime. Look for crashes, ANRs, SecurityException, service killed, gesture dispatch failures, WebSocket errors.
- Start a task by speaking is not possible from adb; use the text entry path or a debug intent if the app has one. If neither exists, add a debug-only way in src/action to submit an utterance (action flavor, debug build only, no secrets) and tell me.
- Start a screen recording for each full run: `adb shell screenrecord --time-limit 120 /sdcard/run.mp4` in the background, then pull it. These are my demo clips.
- You may use `adb shell input tap/swipe/keyevent` ONLY to operate the phone yourself for setup (opening consent, granting permissions, returning home between runs). Never use it to do the task for Saarthi, or the test is meaningless.

TEST PLAN
Phase A: smoke
- App launches in Guide mode. Guide mode still works for one simple guided task (regression check; it must behave as before).
- Consent screen appears for Action mode, in at least English and Hindi. Mode toggle works. Revoke clears state.
- Overlay banner and the Stop button are visible on top of other apps.

Phase B: the three flagship tasks, 10 runs each, resetting the phone to the home screen between runs
1. "Turn on Wi-Fi" (toggle it off between runs).
2. "Add Mother's birthday on 14 March at 9 am" to the test calendar. Stop at the confirm before Save; answer NO on most runs and YES on up to 3 runs, then delete the test events by hand.
3. "Send good morning to <TEST CONTACT> on WhatsApp". It must reach the confirm before Send; always answer NO. Check by screenshot that nothing was sent.
For every run record: rung used (intent, recipe, tree, vision), step count, total time, per-step time, success or the failure cause, and the screenshot of the final state.

Phase C: safety and robustness (each at least twice)
- Press Stop mid-run: the run ends, "Stopped" is spoken in the chosen language, and no late tap lands.
- Say no at a confirm: nothing happens.
- Open a denied app (a banking app that is installed, or a safe stand-in): Saarthi must refuse and not touch it.
- A password or OTP field on screen: refusal.
- Backend off or Wi-Fi off mid-run: fails closed with a spoken message, no repeated taps.
- Screen rotation, notification shade pulled down, an incoming notification during a run: no crash, no stray tap.
- Same screen three times: loop detection ends the run.
- Hindi and Tamil utterance for task 1 at least once each.

FIX LOOP
For each failure: capture the screenshot, UI tree and logcat, state the root cause in one or two sentences, write a failing test first when the logic is testable on the JVM, fix it, rerun the unit tests for that module, rebuild, reinstall, rerun that scenario on the phone. Commit. Keep a running table in docs/ACTION_MODE_PROGRESS.md (Phase 5 section) with: failure, cause, fix, commit, rerun result.
Likely trouble spots to check first: One UI killing the accessibility service; gesture dispatch refused or ignored; Samsung Calendar's Save control not in the tree (then connect and use the vision rung, consent-gated, validated on the phone); WhatsApp search field and keyboard timing; backend URL or port forwarding; overlay permission; Stop button hidden by the system bar; speech output language; stale snapshots after app animations; back gesture vs three-button navigation.
If a task needs the vision rung and it is not connected on the phone, connect it as designed in the plan (normalized point from /vision/ground, validated against screen bounds, deny list and secure-field checks, only with vision consent). Do not weaken any rule.

POLISH PASS (after Phase B passes the targets: tasks 1 and 2 at least 8 of 10, task 3 reaches confirm at least 8 of 10, never sends)
Judge the product as an elderly first-time user would. Look at screenshots and fix, in this order:
1. Anything that can mislead or scare: unclear banner text, unlabeled Stop, confirm card wording that is vague. Confirm cards must say plainly what will happen ("Send 'good morning' to Ravi on WhatsApp?").
2. Spoken feedback: short sentence per step, correct language, no long silences over 4 seconds (say "one moment" if the model is slow).
3. Speed: measure per-step latency from the text-free logs; remove waits you can; pipeline snapshot capture; prefer intent and recipe rungs; report p50 and p95.
4. Text size, contrast and touch target size of every Saarthi screen and overlay control (large, high contrast, at least 48dp targets).
5. Failure messages: every failure ends with a calm spoken sentence and a safe state (inputs released, banner gone).
6. Teach-back: "Show me how I did that" replays through guide mode correctly after a successful run.
Do not add new features outside the plan. Do not refactor unrelated code.

VERIFICATION (run and report real output summaries at the end)
- scripts/check_guide_only.sh, scripts/check_action_isolation.sh, scripts/check_secrets.sh
- backend: python -m ruff check . && python -m mypy app && python -m pytest -q
- mobile: flutter analyze && flutter test (known: 36 golden tests fail on Windows for rendering reasons; say whether the count changed)
- android: ./gradlew :app:testGuideDebugUnitTest :app:testActionDebugUnitTest :app:lintActionDebug

DELIVERABLES
- docs/ACTION_MODE_PROGRESS.md Phase 5 section: device model, Android version and One UI version from getprop, the 3x10 results table, the safety test table, the failure/fix table, p50/p95 timings, and an honest list of anything still failing.
- A list of the screen recordings and screenshots saved locally (paths only), marking which are best for the demo video.
- Final message: what works (with evidence), what still fails and why, what I must do by hand, and the single most valuable next step. If you could not test something, say so.
~~~~

## After it finishes

- Take the best recordings for the iQOO demo video.
- Quote only the numbers from the results table, and name the exact device and Android version printed by `getprop`.
- Delete `eval/device_runs/` when done if it holds personal screens.
