# What we tested and learned, 27 and 28 December 2026

## Models compared

| Model | Test | Result |
|---|---|---|
| Qwen3-VL 2B alone, text only | 59 saved screens | 47 right (80 %) |
| | Same screens, items in another order | 39 right (66 %) |
| | 16 new screens | 10 right |
| | Guide Mode on a phone | 2 of 8 tasks |
| | Action Mode on a phone | stopped: it started a stopwatch nobody asked for |
| Qwen first, Gemini when unsure | 60 new screens | Qwen decided 26 alone, 21 of them right (81 %) |
| | Guide Mode on a phone | 8 of 10 tasks, 3 of them at the first try |
| Plain word matching, no model | 59 saved screens | 18 clear matches, only 9 right |
| Sico-GUI-4B, looks at the screenshot | 7 questions on 5 phone screens | see below |

These tests differ in size and kind, so the numbers cannot be compared directly. Details for Qwen alone:
`docs/qwen-2b-test/RESULTS.md`.

## Sico with single screenshots

Redmi Note 9 Pro Max screenshots, model on a laptop, 28 December.

| Request | Answer | Right | Seconds |
|---|---|---|---|
| Open the battery settings | taps Battery | yes | 45 (first answer) |
| Which app is using my battery the most? | taps the right row | yes | 14.9 |
| Open the world clock in the Clock app (already open) | finished | yes | 14.3 |
| Put on Do Not Disturb (already on) | wants to switch it off | **no** | 16.4 |
| Send a message to a contact, short name used | goes back | **no** | 15.7 |
| Turn on Do Not Disturb (already on) | already on, finished | yes | 14.0 |
| Open the chat with the contact, full name used | taps the right chat | yes | 15.3 |

First try: 3 of 5. The two wrong ones were right after clearer words. Seven questions show a direction and
not an accuracy.

## What we learned

1. **Sico sees well.** It finds the right place and notices when a page is the right one.
2. **Unclear words confuse it.** So the request is made clear first, and Android's facts are added.
3. **A model being sure means little.** 11 of 16 wrong steps of Qwen were at least 90 % sure. Safety must
   come from Saarthi's checks.
4. **Word matching alone is not enough.** Half of the clear matches were wrong.
5. **It is slow on this laptop:** about 15 seconds per step with the full screenshot.

6. **It does not know apps.** It sees a menu but does not know where an app keeps a setting. A text model
   does, so Gemini now names the way, from the words of the request only.
7. **Telling Sico the way makes it worse.** With the whole way it was right on 3 of 6 screens, without it on
   4 of 6. So the way steers our code and not the question to Sico.
8. **Clean sentences help most.** Raw step names gave 1 of 6 right answers, plain sentences 4 of 6.

## Saarthi with Sico on the phone

Redmi Note 9 Pro Max, Guide Mode, model on a laptop, 28 December.

| Task | Runs | Result |
|---|---|---|
| Open the battery settings | 1 | Done in 4.0 s, without Sico |
| Put on Do Not Disturb (already on) | 4 | Failed three times, then done in 10.2 s without Sico |
| Open YouTube | 1 | Done in 8.6 s, without Sico |
| Search in Chrome | 1 | Done in 67.1 s, Sico 3 of 3 right |
| Watch a trailer on YouTube | 2 | First stopped by the user. Then Saarthi called it done at the list of videos, which is too early |
| Change ChatGPT to light mode | 2 | Failed both times, the second time with the Gemini planner |

- Sico answered 19 times: 9 right, 8 wrong, 2 "back" steps after a wrong one.
- One answer took 9 to 16 seconds.
- Our own code had a part in every failed Guide task. Most faults are fixed, but the last three fixes have only
  passed automated tests, and ending at the list of videos is still open.
- Action Mode had one run: send a message to a contact. It stopped at Android's "Select app" window because
  Sico did not answer in time. Nothing was sent.
- The Stop button, the planned Action tasks and five Guide tasks have not been tested.

**So far this does not show that Sico is ready for users.** The tasks that ended well were mostly solved by
Saarthi's own rules. Every run, number and change is in
[TEST_LOG_2026-12-28.md](TEST_LOG_2026-12-28.md).
