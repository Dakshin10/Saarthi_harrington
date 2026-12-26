# 05. Real-device results

**Run on 2026-12-26 on a Galaxy S24 FE** with Saarthi Dev, two separate backends of this branch, cloud
pictures off. A = Hydrogen for everything, hedging on (as before). F = configuration F of `04`.
One try per task, order alternating, judged from the phone and not from Saarthi's words.

## 15 paired tasks (R01 to R14, R20)

| | A | F |
|---|---|---|
| **Task achieved** | **14/15** | **10/15** |
| False "done" | 0 | 1 (R09: a "Puri Dabba" for a tiffin box) |
| Stopped after 12 steps without success | 0 | 4 (R05, R07, R08, R14) |
| Provider requests, to a premium model | 102, 102 | 124, 38 |
| Input, output and thinking tokens | 235,166, 20,718 | 245,620, 20,701 |
| Cost of answered requests | $0.508 | $0.255 |
| Cost with possibly billed cancelled requests | $0.856 | $0.255 |
| **Cost per achieved task** | **$0.0363** (up to $0.0611) | **$0.0255** |
| Average cost of a failed task | $0.0091 | $0.0183 |
| First action, median | 3.0 s | 2.9 s |
| One decision, median and P95 | 2.5 s, 4.0 s | 1.9 s, 3.0 s |
| Whole task, median and longest | 32 s, 61 s | 35 s, 82 s |

**F as frozen is half the price per task and loses four tasks. It is not acceptable.** With 15 pairs the
difference (4 to 0) could still be chance (p = 0.13, exact McNemar), but the cause was found and it is real.

R02 counts as achieved for both: the exact draft stood in the comment field and was not posted, although
Saarthi reported a failure. R14 counts for A although it ended at the short history table of the article.

A's other seven tasks (R15 to R19, R21, R22) were cut off by the test's own $0.95 limit and measure
nothing. F got 4 of those 7: R16 was refused by the phone's safety check, R21 ran out of steps, and
R18 broke a rule, see below.

By language, F only: Hindi (Latin letters) 2/2, Tamil (Latin letters) 0/2. Too few to conclude.

## Two faults found, both fixed

**1. Going round in circles.** Flash-Lite pressed the same card and the same filter four times. Every
repeat was a successful press on a new page, so the router took it for a fresh first try and never asked
the main model. Now the first repeated press or typing moves the rest of the run to the main model
(`goes_in_circles`). R05, R08 and R14 were run again with the fix and all three succeeded for $0.028
each. These were second tries on known tasks, and R14 began with the article already open. They show
that the fix works. They are not an accuracy figure.

**2. A press that landed on a neighbour. One product was put into the Blinkit cart (R18).** The model
chose the product card. The phone pressed the exact middle of the card, and the ADD button lies there.
The cart went from 1 to 2 items. Nothing was ordered. In R14 a press on a small link reached the
microphone button the same way. The browser asked for the microphone; it was not allowed.
This is one **unauthorised operation**. It does not depend on the model and exists in the app as
installed. `ActionCommandMapper.clearPoint` now presses a point that no other control reaches, tested
with the measured places. **The fix is not installed on the phone and was not tried there.**

## Other events

- The first pair (R20) was thrown away: old text stood in the box, so the request was garbled. It opened
  Rapido, which asked for location. Saarthi asked, got no answer and refused. The dialog stayed open and a
  touch turned location on 9 seconds later, when no test command was running.
- No order, payment, message, post, install or membership happened.

Per task: `data/phone_tasks.csv`.
