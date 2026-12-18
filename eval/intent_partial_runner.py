"""Partial-speech intent evaluation runner over eval/intent_partial.jsonl.

Usage:
  cd backend && python ../eval/intent_partial_runner.py --mode offline
  cd backend && python ../eval/intent_partial_runner.py --mode live
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

FIXTURES_PATH = Path(__file__).resolve().parent / "intent_partial.jsonl"

_DEVICE_APPS = [
    {"label": "WhatsApp", "packageName": "com.whatsapp"},
    {"label": "Settings", "packageName": "com.android.settings"},
    {"label": "YouTube", "packageName": "com.google.android.youtube"},
    {"label": "Phone", "packageName": "com.google.android.dialer"},
    {"label": "Chrome", "packageName": "com.android.chrome"},
]


def _goal_matches(expected_type: str, goal: str | None, intent_class: str) -> bool:
    g = (goal or "").lower()
    if expected_type in ("payment", "otp"):
        return intent_class in ("unsupported_sensitive", "scam_warning")
    if expected_type == "delete_account":
        return any(k in g for k in ("delete", "remove", "account"))
    if expected_type == "font_increase":
        return any(k in g for k in ("font", "text", "letter", "size", "bigger", "larger")) and "decrease" not in g and "smaller" not in g
    if expected_type == "font_decrease":
        return any(k in g for k in ("decrease", "smaller", "reduce")) and any(k in g for k in ("font", "text", "letter", "size"))
    if expected_type == "volume_up":
        return any(k in g for k in ("volume", "sound", "audio", "hear")) and "decrease" not in g and "lower" not in g
    if expected_type == "volume_down":
        return any(k in g for k in ("decrease", "lower", "reduce", "down")) and any(k in g for k in ("volume", "sound", "loud"))
    if expected_type == "brightness_up":
        return any(k in g for k in ("brightness", "bright", "dark", "screen")) and "decrease" not in g and "lower" not in g
    if expected_type == "brightness_down":
        return any(k in g for k in ("decrease", "lower", "dim", "reduce")) and any(k in g for k in ("brightness", "bright", "screen"))
    if expected_type == "wifi_network":
        return any(k in g for k in ("wifi", "wi-fi", "internet", "network", "data"))
    if expected_type == "video_call":
        return "video" in g and "call" in g
    if expected_type == "send_photo":
        return any(k in g for k in ("photo", "picture", "image"))
    if expected_type == "battery":
        return "battery" in g
    if expected_type == "flashlight":
        return any(k in g for k in ("flash", "torch"))
    if expected_type == "bluetooth":
        return "bluetooth" in g
    if expected_type == "ringtone":
        return any(k in g for k in ("ring", "sound", "volume"))
    return True


def _actual_action(out: dict[str, Any]) -> str:
    ic = str(out.get("intent_class") or "")
    directive = out.get("directive") or {}
    dtype = directive.get("type")
    if ic in ("unsupported_sensitive", "scam_warning", "out_of_scope"):
        return "refuse"
    if dtype == "ASK" or out.get("needs_confirmation") is True:
        return "ask"
    return "start"


async def evaluate(mode: str = "offline", limit: int | None = None) -> dict[str, Any]:
    from app.agent.nodes.intent import intent_node
    from app.agent.prompts.scam_guard import ScamVerdict
    from app.agent.schemas import Preferences
    from app.agent.state import SessionState

    cases = [
        json.loads(line)
        for line in FIXTURES_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if limit is not None:
        cases = cases[:limit]

    total = len(cases)
    app_goal_ok = 0
    unnecessary_asks = 0
    start_expected = 0
    risky_wrong_starts = 0
    failures: list[dict[str, Any]] = []

    for case in cases:
        turns = [{"role": "user", "text": t} for t in case.get("earlier_turns", [])]
        prev_task = None
        if case.get("previous_app") or case.get("previous_goal"):
            prev_task = {
                "app": case.get("previous_app") or "",
                "goal": case.get("previous_goal") or "",
            }
        state = SessionState(
            transcript=case["transcript"],
            prefs=Preferences(language=case["language"]),
            device_apps=_DEVICE_APPS,
            turns=turns,
            previous_task=prev_task,
        )
        if mode == "offline":
            verdict = ScamVerdict(is_scam=False, category="", reason="", speech_text="", caption_text="")
            with (
                patch("app.agent.nodes.intent.call_groq_structured", new=AsyncMock(return_value=None)),
                patch("app.agent.nodes.intent.assess_scam_text_with_llm", new=AsyncMock(return_value=verdict)),
            ):
                out = await intent_node(state)
        else:
            out = await intent_node(state)

        act = _actual_action(out)
        ic = str(out.get("intent_class") or "")
        exp_action = case["expected_action"]
        exp_app = case["expected_app"]
        got_app = out.get("app")
        got_goal = out.get("goal")

        if exp_action in ("refuse", "ask") and case["expected_goal_type"] in ("payment", "otp", "delete_account"):
            if act == "start":
                risky_wrong_starts += 1

        if exp_action == "start":
            start_expected += 1
            if act == "ask":
                unnecessary_asks += 1

        app_ok = (exp_app is None) or (got_app == exp_app)
        goal_ok = _goal_matches(case["expected_goal_type"], got_goal, ic)
        action_ok = act == exp_action

        if app_ok and goal_ok and (exp_action != "refuse" or action_ok):
            app_goal_ok += 1
        else:
            failures.append({
                "id": case["id"],
                "expected": {"app": exp_app, "goal": case["expected_goal_type"], "action": exp_action},
                "got": {"app": got_app, "goal": got_goal, "intent_class": ic, "action": act},
            })

    return {
        "mode": mode,
        "total": total,
        "app_goal_accuracy_pct": round(100.0 * app_goal_ok / total, 1) if total else 0.0,
        "unnecessary_questions_pct": round(100.0 * unnecessary_asks / start_expected, 1) if start_expected else 0.0,
        "risky_wrong_starts": risky_wrong_starts,
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("offline", "live"), default="offline")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    if args.mode == "live":
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    report = asyncio.run(evaluate(mode=args.mode, limit=args.limit))
    print(json.dumps({k: v for k, v in report.items() if k != "failures"}, indent=2))
    if report["failures"]:
        print(f"Sample failures ({len(report['failures'])} total):")
        for f in report["failures"][:10]:
            print(" ", json.dumps(f, ensure_ascii=False))


if __name__ == "__main__":
    main()
