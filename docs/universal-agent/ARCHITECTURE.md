# Architecture

One engine serves both modes. The server decides, the phone acts (Action) or points (Guide), and
the phone looks at the screen again after every step.

```
request -> understand -> rung: intent -> recipe -> screen text + model -> (picture, paused)
                              |
                         one step or a short chunk
                              v
phone: freshness check -> safety check -> covered? -> tap or ring -> page settled? -> result
                              |
server: safety again, effect of the step, dead ends, proof of "done" -> next step or honest end
```

## What each concern was, and what it is now

| Concern | Before (`6d4cb23`) | Now |
|---|---|---|
| Android's own questions | The run ended, or the button was unknown to the safety rules | Only the user answers. Action waits up to 90 s, then goes on (D4, D5) |
| Private text | Some names, addresses and mails left the phone | Masked on the phone unless the request needs it; numbers and mails again on the server (D6) |
| "Done" | The model's word was mostly enough | One rule for both modes: something on the page must prove it (`outcome_proof.py`, D7) |
| Finding the control | Unmarked fields and nameless rows were refused | Fields that read as input, and rows with harmless names, are found (`action_agent.py`) |
| Dead ends | Same press again until the loop limit | Presses without effect are remembered and refused after two (`action_dead_ends.py`, D9) |
| Reasons for an end | Mostly "I could not do it" | Locked setting, app did not open, page not readable, no fares |
| Guide: user is stuck | The same reminder every 20 s for ever | After two reminders another way is offered, then one reminder a minute (D10) |
| Guide: typing | Exact words in any field | The right field; long words may have a slip; other words go to the server (`TypedWords.kt`) |
| Waiting for a page | Fixed 700 ms | Two looks that are alike, 300 ms to 1.9 s (`PageSettled.kt`, D11) |
| Notification over the target | It was tapped | Waited for, up to 7 s; Guide takes the ring away (`WindowCover.kt`) |
| Speech to text fails | The answer was lost | The phone reads the same recording itself on Android 13 and later |
| Connection breaks | The run failed | One repeat; the server gives the same answer again (D12) |

## Where things are

- Server: `backend/app/agent/nodes/action_agent.py` (loop), `action_dead_ends.py`,
  `outcome_proof.py`, `action_rides.py`, `backend/app/safety/`.
- Phone: `mobile/android/app/src/action/kotlin/ai/saarthi/action/core/` (`ActionRunCore`,
  `GuideExecutor`, `PageSettled`, `WindowCover`, `TypedWords`, `LocalActionSafety`).
- The safety rules exist twice, on purpose. `backend/tests/fixtures/safety_cases.json` is read by
  both test suites, so they cannot drift apart unseen.
