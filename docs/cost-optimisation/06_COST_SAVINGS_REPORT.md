# 06. Savings

Spent for all measurements: **$2.48 in answered requests**, plus up to $0.45 for cancelled or timed-out
requests that may or may not be billed. Approved: $3.00. (`data/live_spend_per_model.csv`)

| Measured, F against A | Cost per success | Success |
|---|---|---|
| Development screens | -76 % ($0.00459 to $0.00109) | 70/71, 133/136 |
| Holdout screens, once | -87 % ($0.00478 to $0.00061) | 16/16, 15/16 |
| **Phone, 15 pairs, before the routing fix** | **-30 %** ($0.0363 to $0.0255) | 14/15, **10/15** |
| Phone, same, with possibly billed requests | -58 % ($0.0611 to $0.0255) | same |

**The goal (50 % less per achieved task, no loss of success) is not proven.** The screens promised much
more than the phone delivered: real pages are longer, and wandering costs extra steps. The version with
the routing fix has only three repeated tasks.

## By part. The rows overlap and must not be added

| Part | Effect | Kind |
|---|---|---|
| Flash-Lite instead of Hydrogen, same screens | -89 % per right answer | measured (B against A) |
| Routing to both (C against A) | -62 % per right answer | measured |
| Short prompts and milestones on top (F against C) | -37 % per right answer | measured, small samples |
| No hedging | 18 of A's 111 phone requests were cancelled ones, up to $0.39 | measured count, billing unknown |
| Plain requests not restated | 52 % fewer restating calls | measured offline |
| Timed memory of restatements | none in normal use | not measured |

## Tasks without any request

None of the 71 development cases, 16 holdout cases and 22 phone tasks was `EXCLUDED_ZERO_API` at the
start. With F the page itself proves A05 and A06, so they became free. They stay out of the F row above.

## Expensive paths that remain

- Second tries, risky requests and runs that go in circles stay on the main model by design.
- R21 (sort by rating) wandered on the main models too: 12 steps without success.
- Thinking is about half to three quarters of the output. The level is `LOW`; a lower one was not tested.
