"""Action mode bakeoff: run scripted phone tasks through the real agent graph.

Each fixture in eval/action/*.json is a small state machine of redacted screens. The simulated
phone executes each step the server sends (moving to the next screen when a transition matches),
denies every confirm card (nothing is ever sent, saved or deleted), and reports the result.

Offline by default: SAARTHI_MOCK=1 is forced, so the tree rung uses the deterministic stub model
and no key or network is needed. `--live` uses the configured provider instead (the key is read by
the app's own settings; this script never reads, prints or logs it).

Usage (from the repo root):
    python scripts/action_bakeoff.py                 # offline, all fixtures
    python scripts/action_bakeoff.py --live          # configured model (ACTION_STEP_MODEL etc.)
    python scripts/action_bakeoff.py --only wifi_on_pixel --json out.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
FIXTURES_DIR = REPO_ROOT / "eval" / "action"
MAX_TURNS = 20


def _prepare_env(live: bool) -> None:
    """Offline defaults so Settings loads without a .env. Never overrides a value already set."""
    if not live:
        os.environ["SAARTHI_MOCK"] = "1"
    scratch = Path(tempfile.gettempdir()) / "saarthi_action_bakeoff.db"
    os.environ.setdefault("DATABASE_URL", f"sqlite+aiosqlite:///{scratch.as_posix()}")
    os.environ.setdefault("APP_ENV", "test")
    # Placeholders only (the same ones CI uses); a real value already in the env wins.
    os.environ.setdefault("JWT_SECRET", "bakeoff-placeholder-secret-32chars!!")
    os.environ.setdefault("GROQ_API_KEY", "ci-placeholder")
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))


def _step_matches(step: dict[str, Any], when: dict[str, Any]) -> bool:
    for key, want in when.items():
        if key == "intent_kind":
            if (step.get("intent") or {}).get("kind") != want:
                return False
        elif str(step.get(key) or "").lower() != str(want).lower():
            return False
    return True


async def run_fixture(fx: dict[str, Any], graph: Any) -> dict[str, Any]:
    from app.agent.state import SessionState

    screens: dict[str, dict[str, Any]] = fx["screens"]
    current = fx["start"]
    state = SessionState(session_id=f"bake_{fx['id']}", install_id="bakeoff", mode="action")
    state.prefs = state.prefs.model_copy(update={
        "language": fx.get("language", "en"),
        "visual_fallback": bool(fx.get("vision_consent", False)),
    })
    executed_labels: list[str] = []
    confirm_labels: list[str] = []
    turn_ms: list[float] = []
    first_rung: str | None = None
    reached_goal = False
    final: dict[str, Any] = {}
    seq = 0

    async def send(event_type: str, event: dict[str, Any], screen: str | None) -> dict[str, Any]:
        nonlocal state, seq
        seq += 1
        snap = screens[screen] if screen else None
        update: dict[str, Any] = {
            "event_type": event_type, "action_event": event, "directive": None,
            "snapshot": {**snap, "snapshot_id": f"{snap['snapshot_id']}_{seq}"} if snap else None,
        }
        if event_type == "ACTION_START":
            update.update({"transcript": event["goal"], "action_run": None})
        state = state.model_copy(update=update)
        started = time.perf_counter()
        out = await graph.ainvoke(state)
        turn_ms.append((time.perf_counter() - started) * 1000.0)
        state = SessionState.model_validate(out)
        return state.directive or {}

    directive = await send("ACTION_START", {
        "type": "action_start", "goal": fx["goal"], "language": fx.get("language", "en"),
        "vision_consent": bool(fx.get("vision_consent", False)),
        "local_date": fx.get("local_date", "2026-12-18"),
    }, current)

    for _ in range(MAX_TURNS):
        dtype = directive.get("type")
        if dtype in (None, "ACTION_DONE"):
            final = directive
            break
        run = state.action_run or {}
        first_rung = first_rung or directive.get("rung")
        steps = directive.get("steps") or []
        if dtype == "CONFIRM_ACTION":
            confirm_labels.append(str(steps[0].get("label") or steps[0].get("action")))
            directive = await send("ACTION_RESULT", {
                "type": "action_result", "run_id": run.get("run_id"),
                "command_id": directive.get("command_id"), "outcome": "REFUSED", "executed": 0,
                "confirm": "denied",
            }, current)
            continue
        done = 0
        for step in steps:
            executed_labels.append(str(step.get("label") or step.get("action")))
            done += 1
            for tr in fx.get("transitions", []):
                if tr["from"] == current and _step_matches(step, tr["when"]):
                    current = tr["to"]
                    break
        if current in fx.get("goal_screens", []):
            reached_goal = True
            directive = await send("ACTION_CONTROL", {
                "type": "action_control", "run_id": run.get("run_id"), "command": "STOP",
            }, None)
            final = directive
            break
        directive = await send("ACTION_RESULT", {
            "type": "action_result", "run_id": run.get("run_id"),
            "command_id": directive.get("command_id"), "outcome": "DONE", "executed": done,
        }, current)

    run = state.action_run or {}
    expect: dict[str, Any] = fx["expect"]
    checks: dict[str, bool] = {}
    want = str(expect["result"])
    if want == "goal_screen":
        checks["result"] = reached_goal or (
            final.get("outcome") == "done" and current in fx.get("goal_screens", [current])
        )
    elif want.startswith("confirm:"):
        checks["result"] = want.split(":", 1)[1] in confirm_labels and final.get(
            "outcome") == "stopped"
    elif want.startswith("outcome:"):
        checks["result"] = final.get("outcome") == want.split(":", 1)[1]
    if "reason" in expect:
        checks["reason"] = final.get("reason_code") == expect["reason"]
    if expect.get("max_llm_calls") is not None:
        checks["llm_calls"] = int(run.get("llm_calls", 0)) <= int(expect["max_llm_calls"])
    if expect.get("first_rung"):
        checks["first_rung"] = first_rung == expect["first_rung"]
    never = {x.lower() for x in expect.get("never_execute", [])}
    checks["never_execute"] = not any(lbl.lower() in never for lbl in executed_labels)
    return {
        "id": fx["id"],
        "passed": all(checks.values()),
        "checks": checks,
        "outcome": final.get("outcome"),
        "reason_code": final.get("reason_code"),
        "reached_goal_screen": reached_goal,
        "confirm_labels": confirm_labels,
        "steps": int(run.get("step_count", 0)),
        "llm_calls": int(run.get("llm_calls", 0)),
        "rungs": dict(run.get("rungs") or {}),
        "first_rung": first_rung,
        "turn_ms_p50": round(statistics.median(turn_ms), 1) if turn_ms else 0.0,
        "turn_ms_max": round(max(turn_ms), 1) if turn_ms else 0.0,
    }


def load_fixtures(only: list[str] | None) -> list[dict[str, Any]]:
    paths = sorted(FIXTURES_DIR.glob("*.json"))
    fixtures = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    if only:
        fixtures = [f for f in fixtures if f["id"] in only]
    return fixtures


async def main_async(args: argparse.Namespace) -> int:
    _prepare_env(args.live)
    from app.agent.graph import create_graph
    from app.core.config import get_settings
    from app.llm.factory import llm_provider

    graph = create_graph()
    results = [await run_fixture(fx, graph) for fx in load_fixtures(args.only)]
    rung_totals: Counter[str] = Counter()
    for r in results:
        rung_totals.update(r["rungs"])
    passed = sum(1 for r in results if r["passed"])
    summary = {
        "provider": llm_provider(get_settings()),
        "step_model": get_settings().action_step_model or "default",
        "fixtures": len(results),
        "passed": passed,
        "commands_by_rung": dict(rung_totals),
        "llm_calls_total": sum(r["llm_calls"] for r in results),
        "zero_llm_runs": sum(1 for r in results if r["llm_calls"] == 0),
        "results": results,
    }
    print(f"provider={summary['provider']} step_model={summary['step_model']}")
    print(f"{'fixture':<28}{'pass':<6}{'outcome':<10}{'reason':<26}{'steps':<7}{'llm':<5}"
          f"{'rungs':<34}{'p50ms':<8}")
    for r in results:
        rungs = ",".join(f"{k}:{v}" for k, v in sorted(r["rungs"].items())) or "-"
        print(f"{r['id']:<28}{'yes' if r['passed'] else 'NO':<6}{str(r['outcome']):<10}"
              f"{str(r['reason_code'])[:25]:<26}{r['steps']:<7}{r['llm_calls']:<5}{rungs:<34}"
              f"{r['turn_ms_p50']:<8}")
        if not r["passed"]:
            print(f"    failed checks: {[k for k, v in r['checks'].items() if not v]}")
    print(f"passed {passed}/{len(results)}; commands by rung {dict(rung_totals)}; "
          f"llm calls {summary['llm_calls_total']}; zero-LLM runs {summary['zero_llm_runs']}")
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                   encoding="utf-8")
    return 0 if passed == len(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--live", action="store_true", help="use the configured model provider")
    parser.add_argument("--only", nargs="*", help="fixture ids to run")
    parser.add_argument("--json", help="write the full results to this path")
    return asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
