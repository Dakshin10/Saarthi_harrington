# Guide trace: old Guide against the new loop

**Date:** 25 December 2026. **Phone:** Galaxy S24 FE, One UI. **AI:** Gemini only, text only, pictures paused.
**Branch:** `debug/trace-audit`.

The new Guide uses Action's loop: it reads the screen, asks for one step, waits for the user, checks the result and reads the screen again. `GuideExecutor` never sends input. The old Guide is still there (see "Switching back").

## Result

| | Old Guide | New Guide |
|---|---|---|
| Passed | **3 of 10** | **10 of 10**, after one fix found during the test |
| False "finished" messages | 2 (G3, G16) | 1, then fixed (G13) |
| Gemini calls per test | 2 to 6 | 0 in eight tests, 2 in G16, 6 to 9 in G13 |

| Test | Old | First instruction | Gemini calls | First stage that failed | New | First instruction | Gemini calls |
|---|---|---|---|---|---|---|---|
| G1 turn on Bluetooth | Pass | 8.6 s | 3 | | Pass, 30 s wait | 4.1 s | 0 |
| G3 turn off dark mode | **Fail** | 13.9 s | 5 | Choosing the target: ringed Dark, then said it was finished | Pass, 30 s wait and wrong tap | 5.0 s | 0 |
| G6 bigger letters | **Fail** | 10.4 s | 4 | Finding the target: asked to scroll until time ran out | Pass, 30 s wait and wrong tap | 2.8 s | 0 |
| G8 do not disturb | **Fail** | 10.2 s | 4 | Checking the result: ringed the same switch again after it was on | Pass | 4.0 s | 0 |
| G9 battery usage | **Fail** | 8.5 s | 2 | Planning: one step, "Open Battery settings", then nothing | Pass, page opened directly | none needed | 0 |
| G10 turn on location | Pass | 11.8 s | 4 | | Pass | 3.8 s | 0 |
| G11 auto rotate | **Fail** | 11.3 s | 4 | Finding the target: asked to scroll on the wrong page | Pass, 30 s wait | 2.6 s | 0 |
| G12 storage | **Fail** | 7.4 s | 2 | Planning: one step, "Open Storage settings", then nothing | Pass | 2.8 s | 0 |
| G13 eye comfort shield | Pass | 10.5 s | 4 | | Pass, 30 s wait and wrong tap | 10.9 to 20.9 s | 6 to 9 |
| G16 alarm for 6 am | **Fail** | 11.8 s | 3 | Choosing the target: ringed an existing alarm, then said it was finished | Correct up to Save | 5.7 s | 2 |

How to read the table:

- "First instruction" is the time from sending the request to the first thing the user is asked to do. The phone and computer clocks differ by up to 1.6 s; both columns carry the same correction.
- Each old test counts one run. G3 was run twice because its first run ended in Gemini timeouts ("This is taking too long right now"). Both failed.
- The old Guide ran with the speed fix of Part 1 already in place.
- G13 is the only test where the new Guide is slower to start. Samsung does not let other apps open that page directly, so each step needs Gemini.
- In G16 the script never pressed Save. The time shown was right and Save was ringed in red with "Please check everything first".
- G12 ringed "Settings" on Android's own app chooser, then the storage page opened.

### Runs that do not count

Two G13 runs were spoiled by the script: its deliberate wrong tap opened the Samsung account page. Saarthi refused to guide there, which is correct. The wrong tap was moved to another row and the test repeated.

## What the phone found, and the fixes

| Problem | Fix | Commit |
|---|---|---|
| Action's panel covered half of the page the user had to tap | Guide shows a small bar | `bc22849` |
| A tap reported by a part of the control, or on a switch while the page scrolled, counted as wrong | Any part of the ringed control counts, and so does the control's own change | `bc22849` |
| "Tap the marked place" and "Tap Navigate up" | The row's name is used, and "Go back one page." | `bc22849` |
| "Turn on eye comfort shield" was restated by the backup model as "Turn on dark mode". Dark mode was already on, so Saarthi said "Done" | A plain "turn on X" is never restated as another setting. A restatement that drops "on" or "off" is refused too | `9c50f57` |

Three G13 runs after the last fix passed.

## Known limits

- The new Guide is only in the action build. The Play build keeps the old Guide.
- If the server cannot be reached, the new Guide says it could not find the next step. It does not fall back to the old one.
- Plain questions still go to the old path. That check knows English and "?" only.
- Every new line except English needs native review (marked in `guide_wording.py`).
- It asks the user to tap, type or scroll. It cannot yet ask her to move a slider.

## Switching back

`actionSetOldGuide {old: true}` over the bridge, or `old_guide` in the `saarthi_guide_engine` preferences.
