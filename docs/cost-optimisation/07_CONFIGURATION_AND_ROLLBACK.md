# 07. Configuration and rollback

| Setting | Default | Meaning |
|---|---|---|
| `AI_COST_TRACKING_ENABLED` | true | Rows in the log, and in the file if there is one |
| `AI_COST_LEDGER_PATH` | empty | JSONL file. Without it the daily limit restarts with the server |
| `AI_PRICING_PATH` | empty | JSON file with other prices |
| `AI_USD_INR_RATE` | 0 | Read by the report script only, like `--usd-inr`; give the date with `--usd-inr-date` |
| `AI_COST_DAILY_/SESSION_/TASK_LIMIT_USD` | 0 | 0 = no limit |
| `AI_BENCHMARK_LIMIT_USD` | 0 | Set by `--limit-usd` |
| `AI_MAX_PROVIDER_ATTEMPTS_PER_DECISION` | 4 | Retries, backup and repairs together |
| `AI_MAX_MODEL_DECISIONS_PER_TASK` | 30 | Then the task fails honestly |
| `AI_HEDGING_ENABLED` | false | true = ask the backup beside a silent main model |
| `GEMINI_NAVIGATION_MODEL` | gemini-3.1-flash-lite | The cheap model |
| `AI_ROUTING_POLICY` | off | `off`, `routine` or `wide` |
| `GEMINI_UNDERSTANDING_MODEL` | empty | Empty = main model |
| `AI_SKIP_CLEAR_REQUESTS` | true | |
| `AI_VERIFY_CHEAP_DONE` | true | Keep on |
| `AI_COMPACT_PROMPT`, `AI_MILESTONES_ENABLED` | false | |

`GEMINI_MODEL` is the reasoning model and `GEMINI_FALLBACK_MODEL` the recovery model; no second pair of
names was added.

## Rollback without a new build

Set these and restart the backend. A blank value never switches anything off here: this app keeps the
default for blank settings.

```
AI_ROUTING_POLICY=off
AI_SKIP_CLEAR_REQUESTS=false
AI_COMPACT_PROMPT=false
AI_MILESTONES_ENABLED=false
AI_HEDGING_ENABLED=true
```

This gives the old models, prompts and hedging. The circuit breaker, attempt limits and accounting
stay. For the exact old code use commit `6a48dda`. The phone app changed in one place: where it
presses (`clearPoint`).

Configuration F of the benchmark: `AI_ROUTING_POLICY=wide`, `AI_COMPACT_PROMPT=true`,
`AI_MILESTONES_ENABLED=true`.
