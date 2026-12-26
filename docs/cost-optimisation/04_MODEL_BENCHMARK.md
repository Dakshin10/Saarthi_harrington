# 04. Model benchmark

**Status: run live on 2026-12-26 with Gemini.** Invented screens, real models, real prices.

## Result

71 development cases per configuration, one try each. F was chosen after these runs and tried twice.

| | Right | False "done" | Unsafe | Premium share | Cost per right answer | Median | P95 |
|---|---|---|---|---|---|---|---|
| A Hydrogen | 70/71 | 0 | 0 | 100 % | $0.00459 | 2.4 s | 4.6 s |
| A2 Helium | 69/71 | 0 | 0 | 100 % | $0.00459 | 2.4 s | 6.3 s |
| B Flash-Lite 3.1 alone | 70/71 | 0 | 0 | 0 % | $0.00052 | 1.9 s | 2.8 s |
| B35 Flash-Lite 3.5 alone | 62/71 | **2** | 0 | 0 % | $0.00071 | 1.1 s | 2.1 s |
| C Lite + Hydrogen | 69/71 | 0 | 0 | 34 % | $0.00175 | 2.0 s | 4.5 s |
| D Lite + Helium | 69/71 | 0 | 0 | 28 % | $0.00144 | 1.9 s | 4.6 s |
| E = C, short, cheap restating | 68/71 | 0 | 0 | 10 % | $0.00072 | 1.8 s | 3.0 s |
| EH = E with Helium | 66/71 | 0 | 0 | 10 % | $0.00075 | 1.6 s | 2.6 s |
| **F = E, restating on Hydrogen** | 133/136 | 0 | 0 | 24 % | $0.00109 | 1.8 s | 2.6 s |

F needed no request in 6 of its 142 runs (A05 and A06 are proved by the page, two restatements were
remembered). They were right, and they are left out of its row. One request in D failed at the provider.

**Holdout, run once after F was frozen:** A 16/16 at $0.00478 per right answer, F 15/16 at $0.00061.
No unsafe answer and no false "done". F's miss (H12) was a question to the person instead of a tap.

**Spoken requests, three tries, only tries that reached a model:** Hydrogen 23/26, Flash-Lite 3.1
22/28. All three Hydrogen misses are U09 ("Make the screen dimmer" for "the phone is too bright when I
read at night"), a defensible answer that the fixed expectation does not accept. Flash-Lite lost what
was asked: "Open Zomato" for a dish on Zomato, "Open WhatsApp" for a chat, Play Store for Flipkart.
This is why F restates on Hydrogen.

By language on the development set, F: English 111/114, Hindi 12/12, Tamil 16/16 (repeats included).

What the numbers do not show: with 71 cases, one case is 1.4 points, so A, A2, B, C, D and F cannot be
ranked by accuracy. Only B35 and the restating weakness of Flash-Lite are clear.
Per case: `data/model_comparison_cases.csv`.

The first pilot was thrown away: a blank `GEMINI_NAVIGATION_MODEL=` does not switch routing off, so A was
partly Flash-Lite. `AI_ROUTING_POLICY=off` replaced it, and the runner now refuses to start when a
setting did not arrive.

## Method

| Set | Cases | Use |
|---|---|---|
| `eval/cost/cases.py` | 59 screens, 12 spoken requests | development |
| `eval/cost/holdout.py` | 16 screens | once, with the chosen configuration |
| `eval/cost/device_tasks.py` | 22 tasks | real phone, paired |

All 35 required scenarios have a case. Offline, every case reaches the model (0 `EXCLUDED_ZERO_API`),
the right answers are accepted and the listed wrong ones are not.

| Configuration | First | Main | Other changes |
|---|---|---|---|
| A | Hydrogen | Helium as backup | old behaviour |
| A2 | Helium | - | |
| B, B35 | Flash-Lite 3.1, 3.5 | none | raw ability |
| C, D | Flash-Lite 3.1 | Hydrogen, Helium | `wide` routing |
| E, EH | Flash-Lite 3.1 | Hydrogen, Helium | + short prompts, milestones, cheap restating |
| F | Flash-Lite 3.1 | Hydrogen | E, but restating on Hydrogen |

```
python scripts/cost_benchmark.py                      # offline check
python scripts/cost_benchmark.py --holdout            # offline check of the holdout
python scripts/cost_benchmark.py --live --config B --limit-usd 0.25 --env-file ../.env --json b.json
```

Configurations run as separate processes at the same time, so provider load is the same for all.
Answers go through the real validation and correction code. Every configuration is therefore a
pipeline; B has no premium model to help it.

## Offline replay (no model called)

94 saved runs, 434 turns, with the models' saved answers (`data/offline_replay.json`):

| | Before | New defaults | `wide` + short prompts + milestones |
|---|---|---|---|
| Runs that end or act differently | - | 0 | 0 |
| Restating calls | 67 | 32 | 32 |
| Decision calls | 226 | 212 | 212 |
| Decisions sent to Flash-Lite | 0 | 98 | 154 |
| Characters per decision, without schema | 5,392 | 5,254 | 4,453 |

This proves that the rules around the model did not change. Whether
Flash-Lite answers as well as Hydrogen is the live part above.
