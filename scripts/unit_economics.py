"""Saarthi unit economics: API cost per guided task, per user and per paying family.

Every input is named below with its source. Three kinds of input:
  MEASURED  - our own live runs: docs/VISUAL_GROUNDING.md 9.3, docs/PROGRESS.md A2,
              eval/REPORT.md
  PRICE     - published provider prices, checked 13 Dec 2026 (verify before spending)
  ASSUMED   - usage assumptions the pilot must measure

Run:  python scripts/unit_economics.py          (prints a report)
      python scripts/unit_economics.py --json   (machine-readable)
"""

from __future__ import annotations

import argparse
import json

USD_INR = 92.9  # PRICE: early-December 2026 average (92.5 to 93.0)

# --- PRICE: provider list prices -------------------------------------------------------------
GROQ_20B_IN, GROQ_20B_OUT = 0.075, 0.30  # USD per 1M tokens, openai/gpt-oss-20b on Groq
GROQ_120B_IN, GROQ_120B_OUT = 0.15, 0.60  # USD per 1M tokens, openai/gpt-oss-120b on Groq
GEMINI_IN, GEMINI_OUT = 1.50, 7.50  # USD per 1M tokens, gemini-4-hydrogen, standard tier
SARVAM_STT_INR_PER_HOUR = 30.0  # Sarvam Saaras speech-to-text
SARVAM_TTS_INR_PER_10K_CHARS = 20.0  # Sarvam Bulbul v4 Flash text-to-speech
GST = 0.18  # included in the consumer price
PLAY_FEE = 0.15  # Google Play service fee on subscriptions

# --- MEASURED --------------------------------------------------------------------------------
# Gemini 4 Hydrogen live check, 13 Dec 2026, 4 calls: in 3641/3641/3636/3639, out 805/615/454/696
GEMINI_TOKENS_IN = (3641 + 3641 + 3636 + 3639) / 4
GEMINI_TOKENS_OUT = (805 + 615 + 454 + 696) / 4
# Groq live multi-app probe, 6 Dec 2026: 48 LLM calls used 29,576 tokens
GROQ_TOKENS_PER_CALL = 29_576 / 48
LIVE_AGENT_CALLS_PER_TASK = 2.96  # eval/REPORT.md, 50 tasks on 10 unmapped apps
KNOWN_TASK_CALLS = 1.0  # intent call; eval multi-app suite measured 0.83, rounded up

# --- ASSUMED (to measure in the pilot) ---------------------------------------------------------
SPEECH_SECONDS_PER_TASK = 7.0  # one request (~5 s) and one "yes" (~2 s)
STEPS_PER_TASK = 5  # "send a photo on WhatsApp" is 5 steps
SPOKEN_CHARS_UNCACHED = 400  # confirm + 5 step lines + done, all synthesised fresh
SPOKEN_CHARS_CACHED_TASK = 120  # recipe step lines come from the shared TTS disk cache
GROQ_OUTPUT_SHARE = 0.30  # share of tokens that are output (not logged per call)
VISION_CALLS_PER_STEP = 1.0  # cap is 3 per step (vision_per_task, keyed per step)
MIX = {"known": 0.70, "live_agent": 0.20, "live_agent_vision": 0.10}
MIX_NO_VISION = {"known": 0.78, "live_agent": 0.22, "live_agent_vision": 0.0}
PAID_TASKS_PER_MONTH = 30
FREE_TASKS_PER_MONTH = 10
PAYING_SHARE = 0.10  # deck assumption: 10% of activated users' families pay
ADOPTION = {1: (20_000, 2_000), 2: (100_000, 10_000), 3: (500_000, 50_000)}  # deck targets

# --- Hard caps in code (backend/app/core/config.py) --------------------------------------------
CAP_STT_SECONDS_DAY = 1200
CAP_TTS_CHARS_DAY = 20_000
CAP_VISION_PER_INSTALL_DAY = 20
CAP_VISION_GLOBAL_DAY = 2000


def usd_tokens(tokens_in: float, tokens_out: float, price_in: float, price_out: float) -> float:
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


def inr(usd: float) -> float:
    return usd * USD_INR


def unit_costs() -> dict[str, float]:
    out_tokens = GROQ_TOKENS_PER_CALL * GROQ_OUTPUT_SHARE
    in_tokens = GROQ_TOKENS_PER_CALL - out_tokens
    return {
        "gemini_call": inr(usd_tokens(GEMINI_TOKENS_IN, GEMINI_TOKENS_OUT, GEMINI_IN, GEMINI_OUT)),
        "groq_20b_call": inr(usd_tokens(in_tokens, out_tokens, GROQ_20B_IN, GROQ_20B_OUT)),
        "groq_120b_call": inr(usd_tokens(in_tokens, out_tokens, GROQ_120B_IN, GROQ_120B_OUT)),
        "stt_per_task": SPEECH_SECONDS_PER_TASK / 3600 * SARVAM_STT_INR_PER_HOUR,
        "tts_char": SARVAM_TTS_INR_PER_10K_CHARS / 10_000,
    }


def task_costs(u: dict[str, float]) -> dict[str, dict[str, float]]:
    known = {
        "stt": u["stt_per_task"],
        "llm": KNOWN_TASK_CALLS * u["groq_20b_call"],
        "tts": SPOKEN_CHARS_CACHED_TASK * u["tts_char"],
        "vision": 0.0,
    }
    live = {
        "stt": u["stt_per_task"],
        # priced at the 120B rate as an upper bound; the 20B tier answers first
        "llm": LIVE_AGENT_CALLS_PER_TASK * u["groq_120b_call"],
        "tts": SPOKEN_CHARS_UNCACHED * u["tts_char"],
        "vision": 0.0,
    }
    vision = dict(live, vision=STEPS_PER_TASK * VISION_CALLS_PER_STEP * u["gemini_call"])
    return {"known": known, "live_agent": live, "live_agent_vision": vision}


def blended(tasks: dict[str, dict[str, float]], mix: dict[str, float]) -> float:
    return sum(share * sum(tasks[kind].values()) for kind, share in mix.items())


def revenue_net(gross: float) -> float:
    return gross / (1 + GST) * (1 - PLAY_FEE)


def model() -> dict:
    u = unit_costs()
    tasks = task_costs(u)
    per_task_all = blended(tasks, MIX)
    per_task_free = blended(tasks, MIX_NO_VISION)
    paid_month = PAID_TASKS_PER_MONTH * per_task_all
    free_month_vision = FREE_TASKS_PER_MONTH * per_task_all
    free_month = FREE_TASKS_PER_MONTH * per_task_free
    free_per_paid = (1 - PAYING_SHARE) / PAYING_SHARE
    net_monthly = revenue_net(149)
    net_annual_per_month = revenue_net(1199) / 12
    cost_per_family_vision_for_all = paid_month + free_per_paid * free_month_vision
    cost_per_family_vision_paid_only = paid_month + free_per_paid * free_month
    vision_share = MIX["live_agent_vision"] * tasks["live_agent_vision"]["vision"]
    years = {}
    for year, (activated, paying) in ADOPTION.items():
        free = activated - paying
        years[year] = {
            "activated": activated,
            "paying": paying,
            "gross_annual_plan": paying * 1199,
            "net_annual_plan": paying * revenue_net(1199),
            "net_monthly_plan": paying * net_monthly * 12,
            "api_cost_upper_bound": 12 * (paying * paid_month + free * free_month),
        }
    return {
        "usd_inr": USD_INR,
        "unit": u,
        "tasks": {k: {**v, "total": sum(v.values())} for k, v in tasks.items()},
        "per_task_blended": per_task_all,
        "per_task_free_tier": per_task_free,
        "vision_share_of_task_cost": vision_share / per_task_all,
        "paid_user_month": paid_month,
        "free_user_month_with_vision": free_month_vision,
        "free_user_month_no_vision": free_month,
        "free_users_per_paying_family": free_per_paid,
        "net_revenue_monthly_plan": net_monthly,
        "net_revenue_annual_plan_per_month": net_annual_per_month,
        "cost_per_paying_family_vision_for_all": cost_per_family_vision_for_all,
        "cost_per_paying_family_vision_paid_only": cost_per_family_vision_paid_only,
        "margin_monthly_plan_vision_paid_only": net_monthly - cost_per_family_vision_paid_only,
        "margin_annual_plan_vision_paid_only": (
            net_annual_per_month - cost_per_family_vision_paid_only
        ),
        "margin_monthly_plan_vision_for_all": net_monthly - cost_per_family_vision_for_all,
        "caps_per_install_day": {
            "stt": CAP_STT_SECONDS_DAY / 3600 * SARVAM_STT_INR_PER_HOUR,
            "tts": CAP_TTS_CHARS_DAY * u["tts_char"],
            "vision": CAP_VISION_PER_INSTALL_DAY * u["gemini_call"],
        },
        "cap_vision_global_day": CAP_VISION_GLOBAL_DAY * u["gemini_call"],
        "pilot_50_users_month": 50 * paid_month,
        "net_revenue_annual_1499_per_month": revenue_net(1499) / 12,
        "margin_annual_1499_vision_paid_only": (
            revenue_net(1499) / 12 - cost_per_family_vision_paid_only
        ),
        # upper bound: every activated user is active every month
        "years": years,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    m = model()
    if args.json:
        print(json.dumps(m, indent=2))
        return
    print(f"USD/INR {m['usd_inr']}")
    for name, value in m["unit"].items():
        print(f"  {name:<16} Rs {value:.4f}")
    for kind, parts in m["tasks"].items():
        detail = ", ".join(f"{k} {v:.3f}" for k, v in parts.items())
        print(f"task {kind:<18} {detail}")
    for key in (
        "per_task_blended", "per_task_free_tier", "vision_share_of_task_cost",
        "paid_user_month", "free_user_month_with_vision", "free_user_month_no_vision",
        "net_revenue_monthly_plan", "net_revenue_annual_plan_per_month",
        "cost_per_paying_family_vision_for_all", "cost_per_paying_family_vision_paid_only",
        "margin_monthly_plan_vision_paid_only", "margin_annual_plan_vision_paid_only",
        "margin_monthly_plan_vision_for_all", "cap_vision_global_day", "pilot_50_users_month",
        "net_revenue_annual_1499_per_month", "margin_annual_1499_vision_paid_only",
    ):
        print(f"{key:<42} {m[key]:.3f}")
    for year, row in m["years"].items():
        print(f"year {year}: " + ", ".join(f"{k} {v:,.0f}" for k, v in row.items()))
    caps = {k: round(v, 2) for k, v in m["caps_per_install_day"].items()}
    print("caps per install per day:", caps)


if __name__ == "__main__":
    main()
