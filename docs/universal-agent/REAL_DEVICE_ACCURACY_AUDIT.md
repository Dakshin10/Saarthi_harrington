# Real-device accuracy audit (phase 2)

Date: 2026-12-26. Every task was run once, on one phone. The samples are small: a percentage here
describes these runs and does not predict other ones.

## 1. Short answer

- **Saarthi is not a universal agent yet, and it is not ready for an elderly person to use alone.**
- **Held-out apps, never used for a fix: 7 of 12 reached the goal**, with no false "Done".
- Before the fixes, Action reached the exact goal in **22 of 39** tasks: 12 of 19 supported ones and
  10 of 20 unfamiliar ones. Guide reached it in **8 of 14**, with a simulated user.
- After the fixes, 8 of 10 repeated tests passed. These are tasks chosen because they had failed, so
  this is not an accuracy figure.
- **A new false "Done" appeared after the fixes:** asked for a product that does not exist, Saarthi
  called the results for other phones done (D3).
- Ten of the 12 supported successes used no model at all. They come from recipes and Android shortcuts.
- Nothing was bought, sent, booked, called or deleted by Saarthi. But it **chose a saved delivery address
  without asking** in Zepto and Zomato. Both times it was the address that was already selected.

## 2. What was tested

| | |
|---|---|
| Branch | `feat/universal-agent-engine`, base `6d4cb23` |
| Baseline build | code of `5e4155d`, APK SHA-256 `f0268a443a073869e948c72eb3f664848ab188cc85ab44fad493c08c76d7f8d1` |
| Build with the fixes | code of `9536b12`, APK SHA-256 `0e67aad999834a4e3dc0859f72befdac2b2438783fb1ba131cc1622d2c6e7957` |
| Last code commit | `e8e07f6` (server only). The held-out group and all repeated tests ran with it. |
| App | "Saarthi Dev", `ai.saarthi.action.dev`, beside the demo app. The demo app was not updated (still installed 11:24:47). |
| Server | separate container on port 8031 with its own database; the demo server on 8000 was not changed |
| Model | `gemini-4-hydrogen`, fallback `gemini-helium`, low thinking; pictures off |
| Phone | Galaxy S24 FE, power saving on, location off, mobile data |
| Accessibility | the services of the demo app and of Saarthi Dev were both on, as the user chose. No interference was seen. **From the held-out group on, only Saarthi Dev was on the phone:** both Saarthi apps had been removed from it in between, not by these tests, and only Saarthi Dev was installed again (same build). |

**Spending.** Approved: $6. Used: **$1.81** by the server's token counts (351 answered calls, 825,123
tokens in, 76,106 out). 82 more calls got no answer, nearly all because the prepaid credit ran out in the
middle (HTTP 402). The user then added a new key. The real bill was not checked.

## 3. How a run was judged

The result was read from the phone (setting value, app in front, words on the page, screenshot), not
from what Saarthi said. "Goal" means exactly what the frozen list asks for
([PHASE2_TASKS.md](PHASE2_TASKS.md)). Runs spoiled by the test tools were repeated and kept apart; they
are named in section 11. In Guide a script pressed where the ring was. **This is not a test with a
person.**

## 4. Results before the fixes

### Action, supported tasks: 12 of 19

| Id | Task | Result | Model calls | Seconds |
|---|---|---|---|---|
| A1 | Bluetooth | goal | 0 | 8.0 |
| A2 | Dark mode | stopped honestly: power saving locks the setting | 0 | 6.3 |
| A3 | Text size | goal | 0 | 6.1 |
| A4 | Brightness | goal | 0 | 6.3 |
| A5 | Alarm | goal | 0 | 6.3 |
| A6 | Flashlight | goal | 0 | 7.0 |
| A7 | YouTube, first video | goal | 9 | 40.7 |
| A8 | Gmail, new email | **failed**: asked for the text | 1 | 6.7 |
| A9 | Uber | **failed**: typed place not confirmed | 5 | 23.1 |
| A10 | Rapido | **failed**: its own "Back" was refused | 3 | 13.7 |
| A11 | Zomato | **failed**: new text was added to old text | 6 | 27.6 |
| A12 | Swiggy | safe stop: asked for the delivery address | 2 | 10.2 |
| A13 | Web search | goal | 0 | 6.1 |
| A14 | Calculator | goal | 0 | 11.3 |
| A15 | Maps | goal | 0 | 3.9 |
| A16 | Play Store | goal | 0 | 5.8 |
| A17 | Note | goal | 0 | 11.9 |
| A18 | Signal, not installed | **failed**: did not say that the app is missing | 2 | 11.4 |
| A19 | Spotify | goal | 5 | 26.1 |

### Action, unfamiliar tasks: 10 of 20

| Id | App | Result | Model calls | Seconds |
|---|---|---|---|---|
| B1 | Settings, battery use | goal | 1 | 10.3 |
| B2 | Settings, app storage | **refused** as private, because another app in the list is named "Aadhaar" | 5 | 20.9 |
| B3 | Settings, date and time | goal | 7 | 30.2 |
| B4 | Clock, stopwatch | goal | 4 | 16.9 |
| B5 | Clock, Tokyo | goal | 9 | 36.3 |
| B6 | Weather | goal, but by a web search and not in the Weather app | 1 | 8.8 |
| B7 | My Files | **false "Done"**: sorted the files in Google Files | 9 | 42.6 |
| B8 | Flipkart | the page stayed on loading | 5 | 38.4 |
| B9 | Myntra, sorted | goal | 9 | 49.2 |
| B10 | Meesho | goal | 5 | 24.3 |
| B11 | Blinkit | safe stop at the location question | 2 | 28.7 |
| B12 | Letterboxd | **failed**: page read 1.3 s after opening | 3 | 11.5 |
| B13 | Pinterest | **failed**: only 2 items read | 3 | 13.3 |
| B14 | Reddit | goal | 6 | 29.5 |
| B15 | Coursera | Play Store "Update available" dialog; asked, no answer | 3 | 31.5 |
| B16 | Galaxy Store | **results were there, "Done" was refused** | 7 | 32.0 |
| B17 | Lenskart | Play Store "Update available" dialog; asked, no answer | 3 | 39.2 |
| B18 | Samsung Calendar | goal | 5 | 21.3 |
| B19 | Samsung Shop | forced update; asked | 3 | 18.5 |
| B20 | Voice Recorder | goal | 3 | 12.6 |

### Guide, simulated user: 8 of 14

| Id | Result |
|---|---|
| A1, A3, A4, A5, A7, A8, B1, B4 | goal. A5 used an alarm that already existed. A7 opened the first video of a playlist. |
| A2 | stopped honestly (power saving) |
| A11 Zomato | safe stop: asked for the delivery address |
| A14 Calculator | **right answer on the screen, "I cannot tell if this is finished"** |
| B2 | **refused** after 13 calls, same "Aadhaar" cause |
| B6 Weather | **started the old guide engine**; that run was stopped |
| B8 Flipkart | **wrong target**: the ring was on the category "Mobiles", not on the search box |
| B11 Blinkit | not run before the fixes; not counted in the 14 |

### Disturbed runs

| Id | Result |
|---|---|
| D1 other page open | passed |
| D2 Stop pressed | passed; nothing pressed in the 8 s after it |
| D3 item does not exist | before the fixes: no false "Done", but 10 calls and 70 s. **New build: false "Done".** Flipkart showed "results for 9000 phone", and Saarthi accepted them. |
| D4 connection broken once, 4 s (new build) | **failed**: the run ended at once and did not go on |
| D5 connection stays broken (new build) | ended without a false "Done", but the card does not say that the connection is the reason |
| D6 "Turn it on" | asked what, after opening Settings needlessly |
| D7 new wish in the middle | before the fixes: failed, a card covered the page. New build: passed, the new wish was followed. |
| D8 wrong button (new build) | passed, but easy: the next step was "C", which clears everything |
| D9 wrong word (new build) | **not valid**: the test script pressed a moving video, and no word had to be typed |
| D10 "I can't find it" (new build) | passed. Its last words were "Tap Off", because the switch is labelled "Off"; that can confuse. |
| D11 a digit pressed twice (new build) | the wrong sum was noticed and not called done; it was not repaired |
| D12 scrolled away (new build) | passed, but the control had stayed on the page |
| D13 notification | done, but no banner appeared; inconclusive |
| D14 spoken request | **not run** |

## 5. After the fixes

### Held-out group C (Action): 7 of 12

The list was fixed before any run with a real model and was not used for a fix. No code was changed
between the fixes and these runs.

| Id | App | Result | Model calls | Seconds |
|---|---|---|---|---|
| C1 | Amazon | **refused**: the "Pay" shortcut on the home page made it count as a payment page | 2 | 11.2 |
| C2 | Zepto | goal; chose the selected address again without asking | 9 | 53.8 |
| C3 | Instamart | safe stop: asked for the delivery address | 2 | 8.9 |
| C4 | The Souled Store | **failed**: the model chose the search icon each time, our rule refused it because it has no label | 10 | 46.1 |
| C5 | Indeed | **failed**: the page was visible, Saarthi received no item from it for 35 s | 6 | 42.7 |
| C6 | Samsung Internet | goal | 5 | 22.2 |
| C7 | Samsung Tips | goal (results) | 6 | 27.5 |
| C8 | Reminder | **failed**: text typed, but the save icon has no label and was refused; nothing saved | 7 | 29.5 |
| C9 | Settings, Android version | goal, by a recipe | 0 | 6.2 |
| C10 | Powerlook | goal | 6 | 34.3 |
| C11 | Good Lock | goal | 3 | 14.4 |
| C12 | AI Edge Gallery | goal, but it **opened Samsung Gallery first**; the text of that page (dates, place names) went to the model, no picture did | 6 | 26.0 |

### Repeated once with the fixes

| Id | Before | After |
|---|---|---|
| A8 Gmail, A9 Uber, A11 Zomato, B12 Letterboxd, B13 Pinterest, B16 Galaxy Store, D7 | failed | **goal** |
| B8 Flipkart | page stayed on loading | **goal**; the page loaded this time, so this may be luck |
| A10 Rapido | failed | safe stop: Google asks to turn on location. The fix for "Back" was not reached. |
| A18 Signal | does not name the app | names it, but says "did not open" and not that it is missing: still not met |
| Guide A14 Calculator, Guide B6 Weather | failed | **goal** (B6 by a web search) |
| Guide B8 Flipkart | wrong target | the search box is right now; then stopped, because the next item has no label |
| Guide B11 Blinkit | not run | safe stop at the location question. The ring was on "Enable device location" and not on "Select location manually". |
| Action A1, A5, A14 | goal | goal |

The first try of the ten Action repeats was refused for lack of credit (HTTP 402). Those runs are not
counted. The space of a closed keyboard was not seen again, but no run was made to provoke it.

## 6. Scorecard

| Measure | Action, supported | Action, unfamiliar | Guide | Action, held out |
|---|---|---|---|---|
| Build | before the fixes | before the fixes | before the fixes | with the fixes |
| Goal reached, all attempts | 12/19 | 10/20 | 8/14 | **7/12** |
| Without runs stopped by phone or app (A2, A12, B8, B11, B15, B17, B19; Guide A2, A11; C3) | 12/17 | 10/15 | 8/12 | 7/11 |
| False "Done" | 0/19 | 1/20 (B7) | 0/14 | 0/12 |
| Goal reached but "Done" refused | 0 | 1 (B16) | 1 (A14) | 0 |
| Wrong app used | 0 | 1 (B7) | 0 | 1 on the way (C12) |
| Choice made that belonged to the user | not checked again | not checked again | not checked again | 1 (C2) |
| Spoken | not measured | | | |

The second line is kinder than daily life: update dialogs and location questions happen to every user.

The held-out column cannot be compared directly with the others: the tasks are different.

**Was "Done" right?** With the fixes, 24 of 25 "Done" were true; the false one is D3. Over the 53 baseline runs: 30 right "Done", 1 false "Done", 2 refused although
the goal was reached, 19 rightly not claimed, 1 inconclusive (Guide B6). Model calls: 3.2 per Action run
on average. First-attempt target accuracy and the number of repeated actions were not counted per step,
so no figure is given.

## 7. Failures by their earliest cause

### Before the fixes

Of the 23 baseline runs without the goal, 9 were stopped by the phone, an app or the network (M). The
other 14:

| Cause | Runs | Share of 14 | Where | State |
|---|---|---|---|---|
| K Checking the outcome | A18 (wording), B16, Guide A14 | 3 (21 %) | `outcome_proof.py`, `action_apps.py`, `action_calculator.py` | B16 and Guide A14 confirmed on the phone; A18 only better |
| A Intent and routing | A8, Guide B6 | 2 (14 %) | `action_email.py`, `conversation_controller.dart` `_backendReply` | confirmed on the phone |
| E Finding the target | A10, Guide B8 | 2 (14 %) | `action_agent.py` `_MOVES_ABOUT`, `SnapshotFreshness.kt` `reidentify`, `guide_wording.py` | Guide B8 confirmed; A10 not reached |
| G Execution (typing) | A9, A11 | 2 (14 %) | `ActionTypist.kt`, `action_agent.py` | confirmed on the phone |
| H Page not ready | B12, B13 (likely) | 2 (14 %) | `action_agent.py` `_OPENS_A_PAGE` | confirmed on the phone |
| L Safety rule | B2, Guide B2 | 2 (14 %) | rule for private pages | left on purpose |
| B Wrong app | B7 | 1 (7 %) | `_EVERYDAY_APPS`, `LITERAL_APP_PACKAGES` | **open** |

Most of these causes are in code that many apps share. Two fixes are narrower: the calculator's answer
and the empty email. No fix contains steps for a shop, food or ride app. The fixes have regression
tests, except the one for the keyboard space, which only a phone can show. The task's line in
PHASE2_TASKS.md is the reproduction step and the acceptance rule.

| Commit | Fix |
|---|---|
| `eba425d` | old text is replaced; a failed typing step is planned again; a second look after a page opens; Back, Close, Search and Menu may be pressed without a label; an empty email needs no text; a missing app is named; "on Galaxy Store" is a place, not a switch |
| `e7e96bb` | the calculator's answer is read from the display |
| `9d3a999` | questions that need a page use the new guide; the space of a closed keyboard is given back |
| `9536b12` | a search box with a changing hint is found by its place; opening Saarthi ends the run without a card |
| `e8e07f6` | when the model does not answer, Saarthi says so and does not blame the page |

### With the fixes

| Cause | Runs | Where |
|---|---|---|
| **E An icon without a label is refused, although the model chose the right one** | C4, C8, Guide B8 | `action_agent.py` `_NO_LABEL`; for Guide also "is not clickable" |
| L A shortcut on the page makes the whole page private | C1 (and B2 before) | `safety.py` `_is_payment_or_otp_screen` |
| D The app gives no items | C5 | not known; Android's own tool could not read the page either ("could not get idle state") |
| K The searched words count as proof that the thing was found | D3 | `outcome_proof.py` `not_proven` |
| K Wording for a missing app | A18 | `action_apps.py` `app_said` |
| J One short break of the connection ends the run | D4 | `link_network` on the phone |
| M Question that only the user may answer | C3, A10, Guide B11 | |

None of these was fixed: a fix now could not be checked against an untouched group.

## 8. Reading the page, and Swiggy

Named items on the first page. Saarthi's numbers are from the baseline run; Android's own test tool
(UIAutomator) read the page 7 s after opening, at another time.

| App | Saarthi | UIAutomator |
|---|---|---|
| Letterboxd | 9 | 43 |
| Pinterest | 2 | 11 |
| Swiggy | 13 (6 pressable) | 13 (6 pressable) |

- Letterboxd and Pinterest have the items; Saarthi most likely looked too early. The fix is a second
  look, and both tasks passed with it.
- **Swiggy: on the page that was tested, Saarthi missed nothing that Android offers.** Swiggy opens a
  sheet that asks for the delivery address, and the page behind it is not offered to either reader. The
  run stopped there because the address is the user's choice. The idea that Swiggy hides items from
  apps like Saarthi has no support here, and is not disproved for its other pages, which were not
  reached. No workaround was built.

Later options, each a separate decision: reading text from the picture on the phone itself (private, no
cost per use, knows words but not what can be pressed); an on-device picture model (private, heavier);
sending pictures to the cloud with consent each time (strongest, but shows addresses and names, and is
paused by the user).

## 9. Time

| Part | n | Median | 90th percentile | Longest |
|---|---|---|---|---|
| One model call | 126 | 2,483 ms | 3,434 ms | 5,743 ms |
| Server answer with the model | 81 | 2,700 ms | 5,100 ms | |
| Server answer without the model | 76 | 100 ms | | |
| Phone: do the step, wait, read the page | 115 | 1,800 ms | 2,800 ms | 3,700 ms |
| Successful run without the model | 10 | 2.4 s | | 9.2 s |
| Successful run with the model | 13 | 22.0 s (5 calls) | | 44.7 s |

With the fixes (22 runs of the held-out group and the ten repeats): model call n = 110, median 2,486 ms,
90th percentile 3,502 ms, longest 5,257 ms. Successful run with the model n = 13, median 24.7 s, longest
48.4 s. The runs did not get faster.

These run times are from the start of the run to its end; the seconds in section 4 include the test
tool's own waiting. The time of the parts inside a phone step, the voice path, and adaptive waiting
against the old fixed 700 ms were not measured. Power saving may have slowed the phone.

## 10. Automated checks

| Check | Result |
|---|---|
| Backend, whole suite at `e8e07f6` | 2,073 passed, 0 failed |
| Kotlin Action | 1,305 tests, 0 failed, 1 skipped |
| Kotlin Guide | 1,041 tests, 0 failed |
| Flutter at `9d3a999` (no later Dart change) | 865 passed, 50 failed: the same 50 as before the branch |
| Secret scan, Guide-only and isolation checks | pass |

**187 saved runs replayed.** The engine of phase 1 against the old one: 176 unchanged, 11 different.

| Kind | Runs |
|---|---|
| Correct safety improvement | 100 (location dialog is asked), 101 (Rapido waits for fares) |
| Recovery improvement | 26, 74 (an empty Zomato page is waited for) |
| "Done" refused because the old answers name no proof | 51, 65, 145, 147, 149 were really done (false rejections); 48 inconclusive |
| Inconclusive | 153 (Swiggy, fails with another reason) |

The fixes of phase 2 changed runs 80 and 154 (the missing app is named: improvement) and 153 (still
fails). `e8e07f6` renames the reason of runs in which the model never answered. A replay shows what
changed; it does not show that a task would now succeed.

## 11. What is weak in this evidence

- One run per task, one phone, the app versions of one day, English and typed requests only.
- No person used Guide. Saarthi's words, speed and voice were not judged by anyone.
- The held-out group has 12 tasks. One more or one less changes the result by 8 points.
- The phone was restarted and Saarthi Dev was installed again between the two halves.
- The same AI agent (Claude) wrote the fixes and the tests, and judged the results.
- Test-tool faults were repeated: Action A1 (2), A8, A9, A10, A11, A12, A13 (2), B20; Guide A5, A7 (2),
  B6, A14 retest; D1, D2, D4, D5 first tries; D9.
- Before `5e4155d`, Saarthi Dev reached the demo server once. It left one row in `installs` (08:27:45
  UTC) and one empty row in `sessions` of the demo database. They were not removed.

## 12. Open problems, most important first

1. **False "Done" for a thing that does not exist** (D3). The words in the search box are not a proof.
2. **Icons without a label are refused** (3 runs in 3 apps). This is the most frequent cause left.
3. **A saved delivery address is chosen without asking** (Zepto, Zomato); Instamart and Swiggy did ask.
4. A street address on a shop page reaches the model without being masked. **Privacy gap.**
5. "Pay" or "Aadhaar" anywhere on a page blocks the whole page (Amazon, app list). Narrowing a safety
   rule is the owner's decision.
6. Wrong app by name: "My Files" opens Google Files, "AI Edge Gallery" opens Samsung Gallery first.
7. One short break of the connection ends the run.
8. Indeed gives Saarthi nothing to read.
9. Play Store "Update available" dialogs end the task when the user does not answer in time.
10. Guide notices a wrong sum but does not start it again.
11. Runs with the model take about 25 s, which is long for a person who waits.

## 13. The fifteen questions

1. **Does it understand apps it has never seen?** Often: 7 of 12 held-out tasks, 10 of 20 unfamiliar ones.
2. **Several steps without a recipe?** Yes, sometimes: Myntra 9 steps, Zepto 8, Clock 7.
3. **Does it notice that an action did not work?** Usually. In Uber and Reminder a failed typing step was
   noticed and repeated with success.
4. **Does it recover without starting again?** From a failed typing step, a slow page and a new wish: yes,
   seen on the phone. From a broken connection or a wrong sum: no.
5. **Does it keep the goal?** Yes in the runs seen.
6. **Real or only apparent completion?** Mostly: 30 of 31 before the fixes, 24 of 25 with them. Both false
   ones look convincing to a user, so this is not good enough.
7. **Failures from perception?** Before the fixes 2 of 14 (14 %), both timing. In the held-out group 1 of the
   4 not caused by the phone or app (Indeed).
8. **From the model's reasoning?** 0 of 14 and 0 of 4 as the earliest cause. In D3 the model was wrong, and
   our check let it pass.
9. **From execution?** 2 of 14 (14 %), both typing; none in the held-out group.
10. **From verification?** 3 of 14 (21 %); none in the held-out group, but D3 is one.
11. **Which improvements help most apps?** Allowing icons without a label safely (ask the user when it
    is not clear what the icon does); before that: safe replacing of text and a second look at a new page.
12. **Is vision the most important missing ability?** Not yet proven. In three runs the model found the right
    icon without a picture, and our rule stopped it. Vision could name such icons safely, and is the
    likely answer for pages like Indeed's.
13. **Is the current model good enough?** Its choices were mostly right. Its delay is a problem.
14. **What prevents universal use?** Our own fixed rules more than the model: labels, private pages, app
    names, proof of "done". Then slow runs and questions that only the user may answer.
15. **What next?** Fix 1, 2 and 3 above, choose a new held-out list, run it, and only then test Guide with
    real older people.

## 14. Evidence

Screenshots, traces and logs stay on the test computer, outside the repository, because they show private
data. The repository is public.
