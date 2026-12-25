# Root causes

Numbers come from the A/B test in [GUIDANCE_TRACE.md](GUIDANCE_TRACE.md) and from the 50-test run of 24 December 2026 on the same phone.

## R1: Guide commits to a plan before reading the screen. **PROVEN**

- The old Guide made its plan first, then tried to match it to the pages. In the A/B test 7 of 10 failed, and in 6 of those Gemini had answered in time, so speed was not the cause.
- The plans did not fit this phone:
  - G9 and G12: one step, "Open Battery settings" and "Open Storage settings". There was no next step once the page looked different.
  - G3: "Turn off Dark theme". This phone has no such switch, only a choice between Light and Dark. It ringed Dark.
  - G6: "Move the Font size slider to the right". It never found it.
- The new Guide decides each step from the current screen and passed the same 10 tests.

**What this does not prove:** the new loop also has fixed rules for common settings. Eight of the ten tests needed no Gemini call at all, so part of the gain comes from those rules and not only from reading the screen each time. G13 and G16 are the tests where Gemini chose the steps from the screen.

## R2: Guide chains Gemini calls, each with its own time limit. **PROVEN**

- The old Guide used 2 to 6 calls per test, 4.1 to 13.6 s of Gemini time, before or around its first instruction.
- Before the fix, on 24 December, the server answered G8, G10, G11 and G13 after 20.2 to 21.5 s. The phone waits 15 s, so all four failed.
- With the fix (one 12 s budget for the whole request, and the backup model first for 5 minutes after a timeout) all four gave an instruction in 10 to 12 s, and G10 and G13 passed.
- First instruction: 7.4 to 13.9 s in the old Guide, 2.6 to 5.7 s in the new one, except G13, which was slower (10.9 to 20.9 s) because every step there needs Gemini.

**R2 explains the slowness, not most of the wrong guidance.** With the speed fix in place the old Guide still failed 7 of 10, and only one of those runs ended in timeouts.

## Found along the way

| Cause | Effect | State |
|---|---|---|
| A restated request could name another setting | Saarthi said "Done" and had done nothing | Fixed, `9c50f57` |
| Android makes the keyboard connection before Saarthi's service is connected, and Saarthi made its own too late | Action never typed like a keyboard, only through a fallback that Samsung Notes does not accept | Fixed, see [ACTION_TRACE.md](ACTION_TRACE.md) |
| Samsung's brightness slider only previews a move made by accessibility | The screen looked brighter but nothing was saved | Fixed, see [ACTION_TRACE.md](ACTION_TRACE.md) |
