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

## Saarthi with Sico on the phone

Not tested yet. Results will be added here.
