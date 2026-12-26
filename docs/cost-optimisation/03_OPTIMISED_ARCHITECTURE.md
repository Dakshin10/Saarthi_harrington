# 03. Optimised architecture

```mermaid
flowchart TD
    U[User's words] --> F{Fixed rule knows it?}
    F -- yes --> P[Phone step, no model]
    F -- no --> C{English, verb + thing + known app?}
    C -- no --> R[Restate: model, once per session]
    C -- yes --> L
    R --> L[Screen arrives]
    L --> I[Intent / recipe rung] -- not known --> M{Milestone plainly on the page?}
    I -- known --> P
    M -- yes --> V
    M -- no --> Q{Router: low risk, first try?}
    Q -- yes --> A[Flash-Lite]
    Q -- no --> B[Main model]
    A -- error or bad JSON --> B
    A --> X[Validation]
    B --> X
    X -- rejected --> B
    X -- done, not proved by the page --> B
    X -- accepted --> V[Safety node] --> P
```

```mermaid
flowchart LR
    G[gemini.py / vision client] --> T[gemini_retry.py] --> S[cost_ledger.reserve]
    S -- over a limit --> N[not sent: cost_limit]
    S --> H[Gemini] --> E[cost_ledger.settle] --> J[(JSONL: ids, counts, USD)]
    J --> K[scripts/ai_cost_report.py]
```

## Parts

| File | What it does | Default |
|---|---|---|
| `llm/cost_ledger.py`, `llm/pricing.py` | One row per physical request; limits checked before sending | on, limits 0 |
| `llm/gemini_retry.py` | One model after the other; stops for 60 s after 401/402/403; obeys Retry-After | on |
| `llm/model_router.py` | Fixed rules choose the model and record why; a repeated press goes to the main model | `off` |
| `agent/action_understanding.py` | Skips restating plain requests; keeps a restatement for the session | on |
| `agent/prompts/action_rules.py` | Rules by topic; places only for items that need them; smaller schema | off |
| `agent/task_plan.py`, `agent/element_resolver.py` | Finds a named section or comment field when exactly one fits | off |
| `agent/decision_cache.py` | Two open copies of one question share one answer | on |

## Routing

The main model always gets: second tries, a run whose last step failed, a user's correction, private
or financial screens, empty screens, and requests that send, buy, delete, install or change an
address. `routine` allows Flash-Lite for plain English navigation only. `wide` allows it for every
other first decision, in all languages and in guide mode.

## Safety boundaries that did not move

Validation, proof of "done", the address rule, the final-button rule, the safety node and the user's
confirmations run on every answer, whichever model gave it. A plan never presses send, post, pay,
buy or delete. A "done" from Flash-Lite that the page does not prove is asked again of the main model.

## Investigated and not built

- **Reuse of a screen decision over time.** Built, then removed: tests showed that it repeats an answer
  that the user or the phone had just rejected. Traces had one harmless repeat in 395 calls.
- **Provider caching.** Gemini 4 caches from 4,096 tokens; requests here have about 2,700.
- **Task memory across users or days.** It would need stored screen content and a review of consent.
  The gain is unknown until repeated real tasks are measured.
