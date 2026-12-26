# Real-device accuracy audit (phase 2)

Date: 2026-12-26. Every task was run once, on one phone. The samples are small: a percentage here
describes these runs and does not predict other ones.

## 1. Short answer

- **Saarthi is not a universal agent yet, and it is not ready for an elderly person to use alone.**
- Before the fixes, Action reached the exact goal in **22 of 39** tasks: 12 of 19 supported ones and
  10 of 20 unfamiliar ones. Guide reached it in **8 of 14**, with a simulated user.
- Ten of the 12 supported successes used no model at all. They come from recipes and Android
  shortcuts. Of the 8 supported tasks that did use the model, 2 reached the goal.
- One run said "Done" in the wrong app. Nothing was bought, sent, booked, called or deleted by Saarthi.
- **The held-out group was not run (0 of 12), and most fixes were not confirmed on the phone.** The
  prepaid Google credit ran out before the retests (HTTP 402, "Your prepayment credits are
  depleted"). There is therefore **no measured accuracy after the fixes**.

## 2. What was tested

| | |
|---|---|
| Branch | `feat/universal-agent-engine`, base `6d4cb23` |
| Baseline build | code of `5e4155d`, APK SHA-256 `f0268a443a073869e948c72eb3f664848ab188cc85ab44fad493c08c76d7f8d1` |
| Build with the fixes | code of `9536b12`, APK SHA-256 `0e67aad999834a4e3dc0859f72befdac2b2438783fb1ba131cc1622d2c6e7957` |
| Last code commit | `e8e07f6` (server only) |
| App | "Saarthi Dev", `ai.saarthi.action.dev`, beside the demo app. The demo app was not updated (still installed 11:24:47). |
| Server | separate container on port 8031 with its own database; the demo server on 8000 was not changed |
| Model | `gemini-4-hydrogen`, fallback `gemini-helium`, low thinking; pictures off |
| Phone | Galaxy S24 FE, power saving on, location off, mobile data |
| Accessibility | the services of the demo app and of Saarthi Dev were both on, as the user chose. No interference was seen, but it was not tested with one service off. |

**Spending.** Approved: $6. Used: **$1.084** by the server's token counts (212 answered calls, 495,886
tokens in, 45,347 out). 82 more calls got no answer; nearly all were refused for lack of credit. The
real bill was not checked. The demo server uses the same key, so its model calls are refused too until
credit is added.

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
| B11 Blinkit | not run (the keyboard was not open, then no credit); not counted in the 14 |

### Disturbed runs

| Id | Result |
|---|---|
| D1 other page open | passed |
| D2 Stop pressed | passed; nothing pressed in the 8 s after it |
| D3 item does not exist | no false "Done", but 10 calls and 70 s, and an unclear ending |
| D4, D5 connection broken | **not valid**: the test did not cut open connections; not repeated |
| D6 "Turn it on" | asked what, after opening Settings needlessly |
| D7 new wish in the middle | **failed**: a card covered the page and the new wish was lost |
| D8 wrong button (new build) | passed, but easy: the next step was "C", which clears everything |
| D9 wrong word | not run |
| D10 "I can't find it" (new build) | the help was reached, then the model did not answer; inconclusive |
| D11 a digit pressed twice (new build) | the wrong sum was noticed and not called done; it was not repaired |
| D12 scrolled away (new build) | passed, but the control had stayed on the page |
| D13 notification | done, but no banner appeared; inconclusive |
| D14 spoken request | **not run** |

## 5. After the fixes

| | |
|---|---|
| Passed again on the phone, no model needed | Action A1, A5, A14 |
| **Fixed and confirmed on the phone** | Guide A14 (ends with "Done", 9,022); the message when the model does not answer |
| Changed, not confirmed on the phone (automated tests and replay only; the keyboard space has no test) | A8, A9, A10, A11, A18, B12, B13, B16, D3, D7, Guide B6, Guide B8, the blank keyboard space |
| Ten retests with the model | not valid: every call was refused (HTTP 402) |
| Held-out group C | **0 of 12 run.** The list was not touched, so it is still a fair test. |

## 6. Scorecard (before the fixes)

| Measure | Action, supported | Action, unfamiliar | Guide |
|---|---|---|---|
| Goal reached, all attempts | 12/19 | 10/20 | 8/14 |
| Without runs stopped by phone or app (A2, A12, B8, B11, B15, B17, B19; Guide A2, A11) | 12/17 | 10/15 | 8/12 |
| False "Done" | 0/19 | 1/20 (B7) | 0/14 |
| Goal reached but "Done" refused | 0 | 1 (B16) | 1 (A14) |
| Wrong app used | 0 | 1 (B7) | 0 |
| Actions that needed permission and had none | 0 | 0 | 0 |
| Held out | not measured | | |
| Spoken | not measured | | |

The second line is kinder than daily life: update dialogs and location questions happen to every user.

**Was "Done" right?** Over the 53 baseline runs: 30 right "Done", 1 false "Done", 2 refused although
the goal was reached, 19 rightly not claimed, 1 inconclusive (Guide B6). Model calls: 3.2 per Action run
on average. First-attempt target accuracy and the number of repeated actions were not counted per step,
so no figure is given.

## 7. Failures by their earliest cause

Of the 23 baseline runs without the goal, 9 were stopped by the phone, an app or the network (M). The
other 14:

| Cause | Runs | Share of 14 | Where | State |
|---|---|---|---|---|
| K Checking the outcome | A18 (wording), B16, Guide A14 | 3 (21 %) | `outcome_proof.py`, `action_apps.py`, `action_calculator.py` | fixed; Guide A14 confirmed |
| A Intent and routing | A8, Guide B6 | 2 (14 %) | `action_email.py`, `conversation_controller.dart` `_backendReply` | fixed, not confirmed |
| E Finding the target | A10, Guide B8 | 2 (14 %) | `action_agent.py` `_MOVES_ABOUT`, `SnapshotFreshness.kt` `reidentify`, `guide_wording.py` | fixed, not confirmed |
| G Execution (typing) | A9, A11 | 2 (14 %) | `ActionTypist.kt`, `action_agent.py` | fixed, not confirmed |
| H Page not ready | B12, B13 (likely) | 2 (14 %) | `action_agent.py` `_OPENS_A_PAGE` | fixed, not confirmed |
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

## 8. Reading the page, and Swiggy

Named items on the first page. Saarthi's numbers are from the baseline run; Android's own test tool
(UIAutomator) read the page 7 s after opening, at another time.

| App | Saarthi | UIAutomator |
|---|---|---|
| Letterboxd | 9 | 43 |
| Pinterest | 2 | 11 |
| Swiggy | 13 (6 pressable) | 13 (6 pressable) |

- Letterboxd and Pinterest have the items; Saarthi most likely looked too early. The fix is a second
  look. For Pinterest an open popup makes the comparison less certain.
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
- The group that would show whether the fixes generalize was not run.
- The same AI agent (Claude) wrote the fixes and the tests, and judged the results.
- Test-tool faults were repeated: Action A1 (2), A8, A9, A10, A11, A12, A13 (2), B20; Guide A5, A7 (2),
  B6, A14 retest; D1, D2 first tries.
- Before `5e4155d`, Saarthi Dev reached the demo server once. It left one row in `installs` (08:27:45
  UTC) and one empty row in `sessions` of the demo database. They were not removed.

## 12. Open problems

1. "My Files" opens Google Files and is then called done (wrong app).
2. An app named "Aadhaar" in a list makes the whole settings page private. Safe, but it blocks
   ordinary tasks. Whether to narrow the rule is the owner's decision.
3. A street address shown on a shop page reached the model without being masked. **This is a privacy gap.**
4. Play Store "Update available" dialogs end the task when the user does not answer in time.
5. Guide notices a wrong sum but does not start it again.
6. A run without credit or network can only do recipes.
7. Runs with the model take about 22 s, which is long for a person who waits.

## 13. The fifteen questions

1. **Does it understand apps it has never seen?** Often: 10 of 20 unfamiliar tasks. B1, B3, B4, B9, B10,
   B14, B18 and B20 were done in place; B6 by a web search.
2. **Several steps without a recipe?** Yes, sometimes: Myntra 9 steps, Clock 7, Reddit 6.
3. **Does it notice that an action did not work?** Usually. Typing failures were noticed, but ended the
   run. Now it plans again (automated tests only).
4. **Does it recover without starting again?** Not shown on the phone. The disturbed runs that passed
   were easy ones.
5. **Does it keep the goal?** Within a run, yes in the runs seen. A new wish in the middle was lost (D7).
6. **Real or only apparent completion?** Mostly: 30 of 31 "Done" were true. The false one was in the wrong app.
7. **Failures from perception?** 2 of 14 (14 %), both timing. 4 of 14 (29 %) if finding the target counts.
8. **From the model's reasoning?** 0 of 14 as the earliest cause. The wrong intents and the wrong app came
   from fixed rules. With so few runs this does not show that the model reasons well.
9. **From execution?** 2 of 14 (14 %), both typing.
10. **From verification?** 3 of 14 (21 %).
11. **Which improvements help most apps?** Safe replacing of text, a second look after a page opens,
    finding a control by its place, planning again after a failed step.
12. **Is vision the most important missing ability?** Not according to these runs. No failure here had a
    lack of accessibility information as its proven cause. It would matter for drawn pages, which this
    list hardly contains.
13. **Is the current model good enough?** Nothing here shows that it is the limit. Its delay is a problem.
14. **What prevents universal use?** Fixed rules that choose the wrong app or refuse a page, dialogs that
    only the user may answer, slow runs, and unproven recovery.
15. **What next?** Add credit; repeat the ten failed tasks once; run the held-out list once without
    changing code; then fix "My Files" and the address gap; then test Guide with real older people.

## 14. Evidence

Screenshots, traces and logs stay on the test computer, outside the repository, because they show private
data. The repository is public.
