# 08. Known limitations

- **Routing is off by default.** `wide` lost four of 15 phone tasks. The fix for it was seen to work on
  three repeated tasks only. It needs a new paired run on new tasks before it may be the default.
- `routine` routing and the new defaults were never measured live.
- **The tap fix is not on the phone yet.** Until Saarthi Dev is rebuilt, a press on a product card can
  hit the ADD button in it.
- The 22 phone tasks have now influenced the code. They are no longer an unseen test.
- Without hedging, a silent main model is waited for up to 55 % of the time limit. P95 latency may rise;
  the paired phone run compared hedging and no hedging only together with other changes.
- The holdout has the same author as the development cases. It guards against tuning, not against a
  shared blind spot.
- Synthetic screens are short (4 to 7 items). Real ones have a median of 32, so real prompts cost more.
- Plain-request detection is for English only. All other languages are restated as before.
- Categories in the report come from English words; other languages mostly become "other".
- Limits are kept per process. Several backend workers would each have their own.
- A timed-out request counts at its largest possible cost. Whether Google charges it is not documented.
- The number of corrective tries stays a constant in the code, not a setting.
- Cloud vision stays off and was not measured.
