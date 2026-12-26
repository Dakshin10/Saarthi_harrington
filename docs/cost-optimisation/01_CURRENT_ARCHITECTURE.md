# 01. Architecture before this work (commit `6a48dda`)

## Life of a request

1. The phone sends `action_start` with the user's words and a redacted accessibility tree.
2. If no fixed rule knows the request, a model **restates** it in plain words
   (`action_understanding.py`). The app is opened meanwhile.
3. The action ladder runs for every screen, cheapest first: Android intent, recipe, **tree** (one
   structured model call that may name element ids only), vision (switched off).
4. The answer is validated, "done" has to be proved by the page, and the safety node may refuse or
   ask. The phone executes one step and reports back.

Guide mode uses the same ladder; the user presses.

## Model calls

| Call | Model | When |
|---|---|---|
| Understanding | Hydrogen | Every request that no fixed rule knows |
| Action or guide decision | Hydrogen | Every screen without a fixed rule |
| Corrective decision | Hydrogen | An answer was rejected (at most two tries, three in a doubtful search) |
| Vision | Hydrogen | Off: `VISION_CLOUD_ENABLED=false` |

## Retries

Two retries with growing waits after 5xx and network errors. After 3 seconds of silence Helium was
asked **as well**, and the first answer won. The losing call was cancelled and may still have been
charged. All Helium answers in the history came from this path.

## Tokens

Mean action decision: 2,693 in, 236 out. Of the input about 1,409 tokens are fixed rules and schema.
Of the output only about 60 tokens are the answer; the rest is thinking, charged as output.
