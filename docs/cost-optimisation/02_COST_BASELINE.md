# 02. Cost baseline

Source: the private request ledger and debug traces of 2026-12-26, 08:41 to 12:47 UTC. Only totals
are kept here (`data/baseline_per_model.csv`, `data/baseline_per_kind.csv`). Prices: Google standard
tier, read on 2026-12-26.

| Model | Rows | Answered | Input | Output | USD |
|---|---|---|---|---|---|
| gemini-4-hydrogen | 384 | 302 | 732,020 | 71,825 | 1.64 |
| gemini-helium | 103 | 103 | 249,045 | 21,451 | 0.53 |
| Total | 487 | 405 | 981,065 | 93,276 | 2.17 |

| Kind of call (347 answers matched to a trace) | Answers | USD |
|---|---|---|
| Action decision | 208 | 1.208 |
| Guide decision | 45 | 0.273 |
| Understanding | 67 | 0.182 |
| Corrective, action and guide | 23 | 0.147 |
| Other | 4 | 0.021 |

**Repeats.** 44 of 395 traced requests had exactly the text of an earlier one. 35 were restatements,
mostly the same test run again. Only one repeat came within 15 seconds.

## What this baseline cannot say

- The 82 unanswered rows are failures. 51 of them were HTTP 402 (empty account), which is not charged.
- The old ledger has no row for cancelled hedged calls. The true bill can be higher.
- It has no task id, so **cost per successful task cannot be computed** for the past.
- Different test runs are mixed. It is a cost profile, not a controlled comparison.

## What counts as a benchmark task

A task counts only if a model must decide. `scripts/cost_benchmark.py` and
`scripts/cost_device_tasks.py` check this without a network and print `EXCLUDED_ZERO_API` otherwise.
