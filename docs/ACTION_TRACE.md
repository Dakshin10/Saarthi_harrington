# Action trace: torch, notes and sliders

**Date:** 25 December 2026. **Phone:** Galaxy S24 FE, One UI. **AI:** Gemini only, text only, pictures paused.
**Branch:** `debug/trace-audit`.

These are the three Action tests that failed on 24 December, and five that passed and had to keep passing. All ran on the final build.

## Result: 8 of 8

| Test | Before | Now | Proof | Time | Gemini calls |
|---|---|---|---|---|---|
| A2 turn on the torch | **Fail** | Pass | Android's camera log shows the torch on, then off for "turn off the torch" | 9 s | 0 |
| A21 make a note saying buy milk | **Fail** | Pass | The words are on the page, and in the saved note found by search | 46 s | 11 |
| A22 make the screen brighter | **Fail** | Pass | Saved brightness 97 to 154 | 8 s | 0 |
| A3 turn on Bluetooth | Pass | Pass | Setting 0 to 1 | 13 s | 0 |
| A4 turn off dark mode | Pass | Pass | Setting dark to light | 11 s | 0 |
| A8 turn on auto rotate | Pass | Pass | Setting 0 to 1 | 7 s | 0 |
| A14 alarm for 6 am tomorrow | Pass | Pass | 6:00 am, 26 December, switched on in the Clock app | 8 s | 0 |
| A18 search Chrome for weather in Chennai | Pass | Pass | The results page is open | 12 s | 1 |

Two more checks: "search my samsung notes for milk" typed into a normal search box, and "the screen is dim" made the screen brighter.

A21 is slow. It took 34 s and 5 calls in one run, 46 s and 11 calls in the last, because the page changed while Gemini was choosing and some steps had to be asked again.

## Causes and fixes

### A2 torch

- **Cause:** Saarthi had no torch action. It opened the app list, then told the user to do it from Quick Settings.
- **Fix:** it uses Android's torch control directly. "Done" needs Android's own report that the torch changed; without it after 2 s the run fails with `torch_not_confirmed`.
- **Limit:** the torch may go off if Android closes Saarthi.

### A21 note

- **Logged reason:** `type_focus_not_editable`. Before, every typing refusal looked the same in the log.
- **Cause 1:** Samsung Notes draws its own page. The focus is on the page around the text, not on a text field.
- **Cause 2:** Saarthi's own keyboard connection was never used in any app. Android asks for it before the service is connected, and Saarthi was not ready to give it.
- **Fix:** Saarthi uses the connection Android makes. Without a text field it types through that connection, only when the open app asks for plain text. Passwords and number fields, which may be a PIN, are refused there.

### A22 brightness

- **Cause:** there was no way to move a slider. It fell back to pictures, which are paused.
- **Fix:** the slider is moved through accessibility, one fifth of its length at a time.
- **Found on the phone:** Samsung only previews such a move. The first version said "Done" while the saved brightness had not changed. Saarthi now also presses the slider's handle once where it stands, and "Done" needs the saved value to change.

## Found in review, and fixed before the commit

| Problem | Fix |
|---|---|
| "The screen is dim" would have made it dimmer | A complaint goes to Gemini. Only an order is handled without it |
| Text could go to the field that had the focus before | Saarthi waits for the field, and types only when the keyboard belongs to the app on screen |
| New text could land in the middle of an existing note | The cursor goes to the end first |
| "Done" after typing had no proof | The words are read back. Otherwise the run fails with `type_not_confirmed` |
| The press on the slider could hit Saarthi's own bar | The bar moves away from the whole slider row first |
| Stop could come too late for a tap waiting for the bar to move | Stop cancels the waiting tap |

## Safety

- Guide mode still sends no input: sliders and the torch are refused there, on the server and on the phone.
- Sliders pass the same checks as taps: payment apps, sensitive screens and risky labels.
- No confirm card was approved during the tests. No message, call or payment was made.
