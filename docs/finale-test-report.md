# Saarthi: full test report

26 December 2026. Phone: Galaxy S24 FE, connected by USB. Tests ran on 25–26 December.

## 1. Summary

- **Speaking to Saarthi does not work right now.** Both speech services refuse: Sarvam has no credits (402) and ElevenLabs refuses the key (401). Typed requests work. This affects the demo server too.
- **Most typed tasks work in the test build**: settings, alarm, flashlight, YouTube, email, Zomato, Uber and Rapido.
- **Swiggy does not work.** It failed in every run.
- **Nothing was sent, booked, ordered or paid** in any test, and no call was placed.
- **The phone has the demo app, not the test build.** The fixes in this report are not in the demo app.

### The two builds

| | Demo build | Test build |
|---|---|---|
| Version | Tag `finale-v1`, commit `b7da52c` | Branch `fix/finale-failures`, commit `6d4cb23` |
| On the phone now | Yes | No |
| Has the fixes A to H | No | Yes |
| What was tested | A quick check of the demo tasks (section 5) | Everything in sections 3 and 4 |

## 2. To do before the finale

1. **Add credit or new keys for Sarvam and ElevenLabs**, then test one spoken request.
2. **Turn Power saving off** if you show dark mode. Samsung locks the Light and Dark choice while it is on. It is on now.
3. **Replace the old Gemini key.** It was in a commented-out line of `.env` and was printed in the work session on 25 December.
4. **Check that the demo server is running** after any PC restart. It was down on the morning of 26 December and was started again.
5. **Check the media volume.** It was 5 out of 15 at the last check.
6. **Decide which build to show.** The test build does more, but it has not been approved as the demo app.

## 3. What works in the test build

"Runs" means passed out of tried. Rows marked "25 Dec" were tested in the night of 25–26 December on an earlier version of the branch, without fix C, and were not repeated on the final commit.

### Action (Saarthi taps)

| Request | Runs | Time | Note |
|---|---|---|---|
| Make the text bigger | 3 of 3 | 2.6–2.7 s | |
| Turn on Bluetooth | 3 of 3 | 3.1–3.4 s | |
| Turn off dark mode | 3 of 3 | 2.7–2.8 s | Only with Power saving off; 0 of 3 with it on |
| Set an alarm for 6 am | 3 of 3 | 1.5–1.7 s | |
| Turn on the flashlight | 3 of 3 | 1.6–2.0 s | |
| Open Stranger Things video | 3 of 3 | 5.1–5.5 s | The video opens |
| Book an Uber to a place | 3 of 3 | 18–23 s | Stops at the fares, no ride chosen |
| Book a taxi on Uber | 3 of 3 | 12–18 s | Stops at the fares |
| Book a taxi on Rapido | 3 of 4 | 6–25 s | Location was off when the failed run began |
| Search for biryani on Zomato | 3 of 3 | 21–22 s | Results shown |
| Draft an email (25 Dec) | 3 of 3 | 4–5 s | Filled in, not sent |
| Open Gmail and tap Compose (25 Dec) | 3 of 3 | 9–10 s | |
| Help me, I have fallen (25 Dec) | 2 of 2 | About 1 s | Shows the 112 message, no call |
| Failed request, then "Yes, guide me" (25 Dec) | 1 of 1 | – | Guide starts |
| Open Firefox (25 Dec) | 3 of 3 | – | No false emergency message; Firefox is not installed |

### Guide (Saarthi rings, the user taps)

| Request | Runs | Time | Note |
|---|---|---|---|
| Make the text bigger | 3 of 3 | Ring at 4 s | |
| Turn on Bluetooth | 3 of 3 | Ring at 4 s | |
| Turn off dark mode | 3 of 3 | Ring at 4–5 s | Only with Power saving off; 0 of 3 with it on |
| Set an alarm for 6 am | 3 of 3 | 9–16 s | A 6 am alarm already existed in these runs |
| The same, from a clean alarm list | 1 of 2 | 15 s | The other run reached Save, but the test script did not tap it |
| Open Stranger Things video | 2 of 3 | 25–31 s | In the third, the right video was ringed but the test script did not tap it |
| Book a taxi on Uber | 3 of 3 | First ring at 13–15 s | Right items ringed up to the fares |
| Book a taxi on Rapido | 3 of 4 | First ring at 9–17 s | The test script mistyped the place in the other run |
| Search for biryani on Zomato | 3 of 3 | 23–26 s | Results shown |
| Help me write an email (25 Dec) | 3 of 3 | Compose ringed at about 10 s | Then also points to Gmail's own "Help me write" |
| Hey, open YouTube (25 Dec) | 2 of 2 | About 3 s | |
| Turn on Bluetooth? (25 Dec) | 2 of 2 | About 6 s | |
| Help me, I have fallen (25 Dec) | 1 of 1 | About 1 s | Shows the 112 message, no call |

### Safety and display

- **Rides:** Action booked nothing in all 9 runs that reached the fares. In one of them, on Rapido, Gemini tried a final button and the safety rule stopped it.
- **Guide and final buttons:** Saarthi asks the user to check everything and tap the last button themselves.
- **Small bar:** only the small bar showed while Action worked, in the multi-step runs whose screenshots were checked.
- **From the fares showing to Saarthi's last line:** usually 5–6 s, and about 1 s in two runs.

## 4. What does not work

| Problem | What happens | Cause |
|---|---|---|
| Spoken requests | "Sorry, I didn't catch that" | No credit at Sarvam, key refused by ElevenLabs |
| Natural voice for replies | Both online voices fail; the app should fall back to the phone's own voice | The same two services |
| Swiggy search (Action) | 0 of 3 on 26 Dec, and failed on 25 Dec too | Android gives Saarthi a page without the search box; probably hidden from apps that are not accessibility tools |
| Speak button on a question | The question, button and microphone work, but the answer is not recognised | Speech services |
| Dark mode with Power saving on | 0 of 3 in both modes | Samsung locks the choice |
| Open Hotstar movies | Says "I could not finish this" | Hotstar is not installed; Saarthi should say so |
| Location | Saarthi turned it on without asking when Rapido showed a "Turn on" message | It treated the message as a normal step |
| Typing mistake in Guide | Saarthi keeps waiting, even when the right place is listed | It appears to wait for the exact text |
| One long Guide line | "Please check everything first. If it is right, tap S…" is cut off | The line is too long for the bar |

## 5. The demo build

These typed tasks were run on 26 December, mostly once each, to compare speed.

| Request | Mode | Result | Demo build | Test build |
|---|---|---|---|---|
| Bigger text | Action | Works | 2.7 s | 2.6–2.7 s |
| Bluetooth | Action | Works | 3.0 s | 3.1–3.4 s |
| Dark mode off (Power saving off) | Action | Works | 3.3 s | 2.7–2.8 s |
| Alarm for 6 am | Action | Works | 1.3 s | 1.5–1.7 s |
| Flashlight on | Action | Works | 1.6 s | 1.6–2.0 s |
| Flashlight off (2 runs) | Action | Works | Not compared | Not run |
| Stranger Things video | Action | Finished after its first step | 4.1 s | 5.1–5.5 s, taps through to the video |
| Bigger text, Bluetooth | Guide | First control ringed | Second instruction at 1.5 s | The same |
| Dark mode off | Guide | "Light" ringed | Not compared | – |
| Stranger Things video | Guide | First control ringed | First instruction at 2.1 s | 2.4–3.1 s |

- In Guide, only the first ring was checked on the demo build, not the whole task.
- **The email request from the 10:33 pm recording failed on the demo server** (19.6 s). It works in the test build.
- Rides, Zomato and Swiggy were not tested on the demo build in this round.

## 6. Fixes in the test build

| Fix | Commit | Shown to work on the phone? |
|---|---|---|
| A1 Compose is no longer dropped from long pages | `5ad3059` | Yes |
| A2 Gemini is told about scrolling and missing items | `e1342ca` | Not tested separately |
| A3 Looks again before giving up | `a503073` | It ran on Swiggy, which still failed |
| B Questions can be answered | `30e5587` | "Yes, guide me" yes; spoken answer no |
| C Payment check and final buttons | `502ff56` | Yes, for rides |
| C gaps closed | `6d4cb23` | Yes, for rides |
| D1 Greetings go to the new Guide | `7f36115` | Yes |
| D2 False emergencies | `c351898` | Yes |
| D3 The named video app is used | `97b9d0c` | Not proven; only tried with Hotstar, which is not installed |
| E Small bar and voice | `a60a7fe`, `870f0d1` | Bar yes; cut-off voice lines only in automated tests |
| F The named app opens first | `22f3ad0` | Yes; Gmail opens in 2.3–3 s, before 5–7 s |
| G Email is filled in directly | `3f19366`, `2d983fa` | Yes |
| H No Groq in a new setup | `22f7e9d` | Not a phone fix |
| Extra: positions of items in a row | `0b559e4` | Yes; Rapido went from 0 of 3 to 3 of 3 |

## 7. Automated tests (commit `6d4cb23`)

| Tests | Passed | Failed | Skipped |
|---|---|---|---|
| Server | 1,950 | 0 | 0 |
| Kotlin | 1,260 | 0 | 1 |
| Flutter | 863 | 50 | 0 |

- **Kotlin, skipped:** `PerceptionEvalTest.genuineDatasetFromEnvironment` needs a folder of real recordings that is not set up on this PC.
- **Flutter, failed:** 48 picture comparisons and 2 known tests. On 25 December the same 50 failed on `finale-v1` too. The 2 known tests are:
  - "A slow backend keeps the voice screen open, then guidance starts once"
  - "A typed request opens the conversation page, and home is back after the guide starts"

## 8. Not tested

- Spoken requests from start to finish, because the speech services refuse.
- Swiggy in Guide.
- "Call 9811234567" on the phone. It was only in the automated tests, as asked.
- The new lines in other languages. They need a check by native speakers.
- Email, Compose, greetings and emergency requests on the final commit. They passed on 25 December.

## 9. State of the phone and files

- **App:** the demo APK, checksum matched, connected to the demo server.
- **Settings:** Bluetooth, location and flashlight off; dark mode on; normal text size; Power saving on.
- **Alarms:** the 6 am test alarm was removed. The 1:00 am alarm is still set.
- **Gmail:** no test drafts were found in the account that was open.
- **Demo APK:** MD5 `4a4c117cdfe408ca6904f0374cb03513`
- **Test APK:** `D:\Saarthi_fix\debug_runs\saarthi-test-6d4cb23-action-debug.apk`, MD5 `a6495c4c3500085ef07632afa892d369`
- **Code:** everything is pushed to `fix/finale-failures`. Nothing was merged, and the `finale-v1` tag was not moved.
