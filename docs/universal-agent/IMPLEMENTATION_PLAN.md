# Implementation plan

Milestones as suggested in the request. "Tested" means automated tests and saved traces only: no
milestone has been checked on a phone.

| # | Milestone | State |
|---|---|---|
| 1 | Baseline and regression testing | Tested |
| 2 | Permission and privacy | Tested |
| 3 | Shared screen representation | Partly: greyed-out controls and nameless rows added |
| 4 | Semantic target identification | Partly: fields, rows and tabs without a mark |
| 5 | Shared outcome verification | Tested with fakes; the model's side is not measured |
| 6 | Task memory and dynamic replanning | Partly: last 12 steps, and steps without effect |
| 7 | Recovery | Tested |
| 8 | Guide interaction and recovery | Logic tested; the help button on the overlay is not |
| 9 | Consent-based multimodal perception | Not started: pictures are paused by the owner |
| 10 | App-independent execution | Partly: every rule added here is free of app names |
| 11 | Adaptive readiness | Tested |
| 12 | Latency and model usage | Partly: adaptive wait, no model call on an empty page. No timing measured |
| 13 | Voice resilience | Written and compiled, **not tested** |
| 14 | Skydive-inspired Action Mode | Not started: it needs a look on a real screen |
| 15 | Cross-app reliability testing | Not started: needs a phone and API credits |

## Next

1. Install "Saarthi Dev" beside the demo app and run the matrix in `RELIABILITY_MATRIX.md`.
2. Measure how often the model names a proof for "done", and tune the prompt with the result.
3. Then milestones 14 and 9, in the order the owner chooses.
