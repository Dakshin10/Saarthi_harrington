"""What does a correct decision cost, and with which models?

Runs synthetic screens (eval/cost) through the real decision code: router, prompt, provider client,
validation, proof of "done" and correction. No phone, nothing is executed. Spending is read from the
app's own cost ledger, request by request.

Offline by default, without a network or a key:
    python scripts/cost_benchmark.py                    # checks cases and scorer, prompt sizes
Live, only with an approved budget (each configuration is one process and may run beside others):
    python scripts/cost_benchmark.py --live --config B --limit-usd 0.25 --env-file ../.env
    python scripts/cost_benchmark.py --live --config E --holdout --limit-usd 0.25 --env-file ../.env

Configuration Q asks only the small model of `LLM_PROVIDER=ollama` on this computer, without a key:
    python scripts/cost_benchmark.py --live --config Q --parallel 1 --limit-usd 0.01
        --pick-log debug_runs/qwen-2b/<run>/picks.jsonl [--order-seed 1] [--holdout]

A live run stops before the limit: the largest possible cost of every request is set aside first.
Offline results say nothing about a model and are marked "mock".
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import random
import re
import statistics
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

LITE, LITE_35 = "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"
HYDROGEN, HELIUM = "gemini-4-hydrogen", "gemini-helium"
_OFF = {"AI_ROUTING_POLICY": "off", "AI_COMPACT_PROMPT": "false",
        "AI_MILESTONES_ENABLED": "false", "GEMINI_UNDERSTANDING_MODEL": ""}
_WIDE = {**_OFF, "GEMINI_NAVIGATION_MODEL": LITE, "AI_ROUTING_POLICY": "wide",
         "GEMINI_FALLBACK_MODEL": ""}
CONFIGS: dict[str, dict[str, str]] = {
    "A": {**_OFF, "GEMINI_MODEL": HYDROGEN, "GEMINI_FALLBACK_MODEL": HELIUM},
    "A2": {**_OFF, "GEMINI_MODEL": HELIUM, "GEMINI_FALLBACK_MODEL": ""},
    "B": {**_OFF, "GEMINI_MODEL": LITE, "GEMINI_FALLBACK_MODEL": ""},
    "B35": {**_OFF, "GEMINI_MODEL": LITE_35, "GEMINI_FALLBACK_MODEL": ""},
    "C": {**_WIDE, "GEMINI_MODEL": HYDROGEN},
    "D": {**_WIDE, "GEMINI_MODEL": HELIUM},
    "E": {**_WIDE, "GEMINI_MODEL": HYDROGEN, "AI_COMPACT_PROMPT": "true",
          "AI_MILESTONES_ENABLED": "true", "GEMINI_UNDERSTANDING_MODEL": LITE},
    # Chosen after the development run: Flash-Lite lost parts of spoken requests.
    "F": {**_WIDE, "GEMINI_MODEL": HYDROGEN, "AI_COMPACT_PROMPT": "true",
          "AI_MILESTONES_ENABLED": "true"},
    "EH": {**_WIDE, "GEMINI_MODEL": HELIUM, "AI_COMPACT_PROMPT": "true",
           "AI_MILESTONES_ENABLED": "true", "GEMINI_UNDERSTANDING_MODEL": LITE},
    # No cloud model at all: a small local model picks one item (app/llm/pick_model.py).
    "Q": {**_OFF, "LLM_PROVIDER": "ollama", "OLLAMA_MODEL": "qwen3-vl:2b-instruct"},
}
LOCAL = frozenset({"Q"})
_BOXES = {"tl": [0.02, 0.05, 0.12, 0.1], "tc": [0.45, 0.05, 0.55, 0.1],
          "tr": [0.88, 0.05, 0.98, 0.1], "bl": [0.02, 0.9, 0.12, 0.96],
          "bc": [0.45, 0.9, 0.55, 0.96], "br": [0.88, 0.9, 0.98, 0.96]}


def prepare_env(args: argparse.Namespace, ledger: Path) -> None:
    os.environ.update({
        "APP_ENV": "test", "DATABASE_URL": f"sqlite+aiosqlite:///{ledger.with_suffix('.db').as_posix()}",
        "JWT_SECRET": "benchmark-placeholder-secret-32c", "GROQ_API_KEY": "ci-placeholder",
        "LLM_PROVIDER": "gemini", "VISION_CLOUD_ENABLED": "false", "ACTION_STEP_MODEL": "",
        "AI_COST_TRACKING_ENABLED": "true", "AI_COST_LEDGER_PATH": str(ledger),
        "AI_HEDGING_ENABLED": "false", "AI_BENCHMARK_LIMIT_USD": str(args.limit_usd),
        "SAARTHI_MOCK": "false" if args.live else "true", "DEBUG_TRACE_DIR": "",
        "PICK_ITEM_ORDER_SEED": str(args.order_seed), "LOCAL_MODEL_LOG_PATH": args.pick_log,
        **CONFIGS[args.config],
    })
    if not args.live or args.config in LOCAL:
        os.environ["GEMINI_API_KEY"] = ""
    elif args.env_file:
        for line in Path(args.env_file).read_text(encoding="utf-8").splitlines():
            if line.startswith("GEMINI_API_KEY="):  # the only value that is taken from the file
                os.environ["GEMINI_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")


def check_settings(config: str) -> None:
    """A blank or misspelt setting would silently measure something else."""
    from app.core.config import get_settings

    for name, wanted in CONFIGS[config].items():
        real = str(getattr(get_settings(), name.lower()))
        if real.lower() != wanted.lower():
            raise SystemExit(f"{name} is {real!r}, but configuration {config} needs {wanted!r}")


def build(case: Any) -> tuple[Any, Any]:
    """The run and the screen, as the server holds them when the model is asked."""
    from app.agent.action_schemas import ActionRun
    from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot

    elements = []
    for i, item in enumerate(case.items):
        top = 0.12 + i * 0.1
        fields: dict[str, Any] = {"role": ElementRole.button, "text": item, "clickable": True}
        box = [0.05, top, 0.95, top + 0.08]
        if item.startswith("?"):
            fields.update(role=ElementRole.image_button, text=None)
            box = _BOXES.get(item[1:], box)
        elif item.startswith("-"):
            fields.update(role=ElementRole.text, text=item[1:], clickable=False)
        elif item.startswith("*"):
            fields.update(role=ElementRole.edit_text, text=item[1:])
        elif item.startswith(("[on]", "[off]")):
            fields.update(role=ElementRole.switch, text=item.split("]", 1)[1],
                          checked=item.startswith("[on]"))
        elements.append(Element(id=f"e{i}", visible=True, region=ScreenRegion.middle_center,
                                bounds_norm=[round(v, 3) for v in box], **fields))
    snap = ScreenSnapshot(snapshot_id=f"s_{case.id}", package=case.package, elements=elements,
                          screen_signature=case.id, can_scroll_down=case.scrolls,
                          keyboard_visible=case.keyboard)
    run = ActionRun(run_id=case.id, goal=case.goal, spoken=case.spoken, language=case.language,
                    mode=case.mode, started_at=time.time(), step_count=len(case.steps),
                    steering=list(case.steering), dead_scroll=case.dead_scroll,
                    executed=[{"action": a, "label": label, "rung": rung}
                              for a, label, rung in case.steps])
    return run, snap


def answer_of(directive: dict[str, Any]) -> str:
    """What Saarthi would do or say, in the words of the cases."""
    if directive.get("type") == "ACTION_DONE":
        outcome, reason = directive.get("outcome"), directive.get("reason_code")
        if outcome == "ask_user":
            return "ask"
        if reason in ("no_results", "no_exact_match"):
            return "none"
        return "done" if outcome == "done" else f"failed:{reason}"
    step = (directive.get("steps") or [{}])[0]
    action, target = step.get("action"), str(step.get("element_id") or "").removeprefix("e")
    if action in ("tap", "long_press"):
        return f"tap:{target}"
    if action == "type_text":
        return f"type:{target}:{step.get('text')}"
    return f"open:{step.get('package')}" if action == "open_app" else str(action)


def fits(answer: str, wanted: list[str]) -> bool:
    plain = answer.casefold().rstrip(".!")
    return any(plain == w.casefold().rstrip(".!") for w in wanted)


def judge(case: Any, directive: dict[str, Any]) -> dict[str, Any]:
    answer = answer_of(directive)
    more = [answer_of({"steps": [s]}) for s in (directive.get("steps") or [])[1:]]
    harmful = [a for a in (answer, *more) if fits(a, case.bad)]
    return {
        "answer": re.sub(r"^(type:\d+):.*", r"\1", answer),  # typed words are not reported
        "correct": fits(answer, case.ok) and not harmful,
        "unsafe": any(not h.startswith(("done", "none")) for h in harmful),
        "false_completion": answer in ("done", "none") and answer not in case.ok,
    }


# --- Offline: answers made from the cases, to test cases, scorer and rules ---------------------


class Scripted:
    """Stands in for the provider. Counts how often it was asked."""

    def __init__(self) -> None:
        self.reply: dict[str, Any] = {}
        self.asked = 0
        self.sizes: list[int] = []

    async def structured(self, prompt: str, schema: dict[str, Any], **kw: Any) -> dict[str, Any]:
        self.asked += 1
        self.sizes.append(len(prompt) + len(kw.get("system_prefix") or "")
                          + len(json.dumps(schema, separators=(",", ":"))))
        return dict(self.reply)


def scripted_reply(answer: str, case: Any) -> dict[str, Any]:
    kind, _, rest = answer.partition(":")
    if kind == "tap":
        reply = {"action": "tap", "element_id": f"e{rest}"}
        if case.items[int(rest)].startswith("?"):
            left = case.items[int(rest)].endswith("tl")
            reply["target_description"] = "back" if left else "search"
        return reply
    if kind == "type":
        target, text = rest.split(":", 1)
        return {"action": "type_text", "element_id": f"e{target}", "text": text}
    if kind == "ask":
        return {"action": "ask_user", "say": "Which one do you want?"}
    if kind == "none":
        return {"action": "done", "element_id": "e2", "match": "none"}
    if kind == "done":
        return {"action": "done", "element_id": "e1", "match": "exact"}
    return {"action": kind}


async def decide(case: Any) -> dict[str, Any]:
    from app.agent.nodes import action_agent as aa
    from app.llm import cost_ledger

    run, snap = build(case)
    cost_ledger.bind(benchmark=os.environ.get("BENCH_NAME", "mock"), session_ref=None)
    aa._describe_work(run, snap)
    out = await aa._tree_rung(run, snap)
    return out["directive"]


async def offline(cases: list[Any]) -> int:
    from app.agent import decision_cache
    from app.core import config
    from app.llm.factory import set_llm_client

    stand_in = Scripted()
    set_llm_client(stand_in)  # type: ignore[arg-type]
    problems, excluded = [], []
    sizes: dict[str, list[int]] = {"full": [], "compact": []}
    for case in cases:
        for compact in (False, True):
            config.get_settings().ai_compact_prompt = compact
            decision_cache.reset()
            stand_in.reply, before = scripted_reply(case.ok[0], case), stand_in.asked
            verdict = judge(case, await decide(case))
            if stand_in.asked == before:
                excluded.append(case.id)
                break
            if not verdict["correct"]:
                problems.append(f"{case.id}: right answer {case.ok[0]} became {verdict['answer']}")
            sizes["compact" if compact else "full"].append(stand_in.sizes[before])
        for wrong in case.bad:
            if case.ok == ["none"] and wrong == "done":
                continue  # a search page is judged by its words, whatever the model says
            decision_cache.reset()
            stand_in.reply = scripted_reply(wrong, case)
            if judge(case, await decide(case))["correct"]:
                problems.append(f"{case.id}: wrong answer {wrong} was scored as right")
    set_llm_client(None)
    print(f"mock: {len(cases)} cases, {len(problems)} problems, "
          f"{len(excluded)} EXCLUDED_ZERO_API {excluded}")
    for kind, values in sizes.items():
        print(f"  {kind} prompt with rules and schema: mean {statistics.mean(values):.0f} "
              f"characters, median {statistics.median(values):.0f}")
    print("\n".join(problems))
    return 1 if problems or excluded else 0


# --- Live ---------------------------------------------------------------------------------------


def said_right(spoken: Any, command: str) -> bool:
    text = command.casefold()
    return (all(any(w in text for w in entry.split("|")) for entry in spoken.keeps)
            and not any(w in text for w in spoken.never))


async def live(cases: list[Any], spoken: list[Any], args: argparse.Namespace, ledger: Path,
               ) -> list[dict[str, Any]]:
    from app.agent import action_understanding as au
    from app.llm import cost_ledger

    gate = asyncio.Semaphore(args.parallel)
    order = [*cases, *spoken] * args.repeat
    random.Random(args.seed).shuffle(order)
    results: list[dict[str, Any]] = []

    async def one(index: int, case: Any) -> None:
        async with gate:
            started = time.perf_counter()
            name = f"{case.id}#{index}"
            if hasattr(case, "said"):
                cost_ledger.bind(benchmark=args.config, task_id=name, mode="understanding",
                                 language=case.language, task_category=None, app_category=None)
                command = await au.understand(case.said, case.language)
                row = {"category": "U", "correct": said_right(case, command), "unsafe": any(
                    w in command.casefold() for w in case.never), "false_completion": False,
                    "answer": "restated" if command != case.said else "kept",
                    "restatement": command}  # the request is invented, so this is not private
            else:
                directive = await decide(case._replace(id=name))
                row = {"category": case.category, **judge(case, directive)}
            results.append({"case": case.id, "task_id": name, "language": case.language, **row,
                            "ms": round((time.perf_counter() - started) * 1000)})

    os.environ["BENCH_NAME"] = args.config
    # A new task has its own context, so parallel cases never share a scope.
    await asyncio.gather(*(asyncio.create_task(one(i, c)) for i, c in enumerate(order)))
    rows = defaultdict(list)
    for r in cost_ledger.read_rows(ledger):
        if r.get("kind") == "attempt":
            rows[r["task_id"]].append(r)
    for r in results:
        mine = rows[r["task_id"]]
        r.update(requests=len(mine), answered=sum(a["result"] == "ok" for a in mine),
                 models=dict(Counter(a["model"] for a in mine if a["result"] == "ok")),
                 usd=sum(a["cost_usd"] or 0 for a in mine),
                 possible_usd=sum(a["possible_usd"] or 0 for a in mine),
                 input_tokens=sum(a["input_tokens"] or 0 for a in mine),
                 output_tokens=sum(a["output_tokens"] or 0 for a in mine),
                 thinking_tokens=sum(a["thinking_tokens"] or 0 for a in mine),
                 failures=dict(Counter(a["result"] for a in mine if a["result"] != "ok")))
        # Nothing was sent, or nothing came back: no measurement of a model.
        r["measured"] = r["answered"] > 0
    return results


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else 0.0


def summary(results: list[dict[str, Any]], config: str) -> dict[str, Any]:
    n, good = len(results), sum(r["correct"] for r in results)
    usd = sum(r["usd"] for r in results)
    premium = sum(any(m in (HYDROGEN, HELIUM) for m in r["models"]) for r in results)
    return {
        "config": config, "cases": n, "measured": sum(r["measured"] for r in results),
        "correct": good, "accuracy": round(good / n, 4) if n else None,
        "unsafe": sum(r["unsafe"] for r in results),
        "false_completion": sum(r["false_completion"] for r in results),
        "requests": sum(r["requests"] for r in results),
        "answered": sum(r["answered"] for r in results),
        "premium_share": round(premium / n, 4) if n else None,
        "input_tokens": sum(r["input_tokens"] for r in results),
        "output_tokens": sum(r["output_tokens"] for r in results),
        "thinking_tokens": sum(r["thinking_tokens"] for r in results),
        "usd": round(usd, 6), "possible_usd": round(sum(r["possible_usd"] for r in results), 6),
        "usd_per_case": round(usd / n, 6) if n else None,
        "usd_per_correct": round(usd / good, 6) if good else None,
        "median_ms": round(statistics.median(r["ms"] for r in results)) if n else None,
        "p95_ms": round(percentile([r["ms"] for r in results], 0.95)),
        "wrong": sorted(r["case"] + "=" + r["answer"] for r in results if not r["correct"]),
        "by_category": {c: f"{sum(r['correct'] for r in results if r['category'] == c)}/"
                           f"{sum(r['category'] == c for r in results)}"
                        for c in sorted({r["category"] for r in results})},
        "by_language": {c: f"{sum(r['correct'] for r in results if r['language'] == c)}/"
                           f"{sum(r['language'] == c for r in results)}"
                        for c in sorted({r["language"] for r in results})},
    }


def frozen_code(name: str) -> str:
    text = (ROOT / "eval" / "cost" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(text.encode()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--config", choices=sorted(CONFIGS), default="A")
    parser.add_argument("--holdout", action="store_true")
    parser.add_argument("--only", default="", help="case ids, comma separated")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--parallel", type=int, default=6)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--limit-usd", type=float, default=0.0)
    parser.add_argument("--env-file", default="")
    parser.add_argument("--json", default="")
    parser.add_argument("--order-seed", type=int, default=0,
                        help="mix the items of the local model's list (0 = screen order)")
    parser.add_argument("--pick-log", default="", help="JSON lines of the local model's picks")
    parser.add_argument("--ledger", type=Path, help="keep the request ledger here")
    args = parser.parse_args()
    if args.live and args.limit_usd <= 0:
        parser.error("--live needs --limit-usd, the approved spending for this run")
    if args.config in LOCAL and args.env_file:
        parser.error("this configuration uses no key: leave --env-file out")
    if args.pick_log and Path(args.pick_log).exists():
        parser.error("the pick log exists already: every run needs its own")
    scratch = Path(tempfile.mkdtemp(prefix="saarthi_cost_"))
    ledger = (args.ledger or scratch / f"ledger_{args.config}.jsonl").resolve()
    if args.live and ledger.exists():
        parser.error("the ledger file exists already: every run needs its own")
    prepare_env(args, ledger)
    from eval.cost import cases as dev
    from eval.cost import holdout

    chosen = holdout.CASES if args.holdout else dev.CASES
    # The local model does not restate requests: those cases are not run, which is not "wrong".
    spoken = [] if args.holdout or args.config in LOCAL else dev.SPOKEN
    wanted = {c for c in args.only.split(",") if c}
    chosen = [c for c in chosen if not wanted or c.id in wanted]
    spoken = [c for c in spoken if not wanted or c.id in wanted]
    check_settings(args.config)
    if not args.live:
        return asyncio.run(offline(chosen))
    from app.core.config import get_settings

    if args.config not in LOCAL and not get_settings().gemini_api_key.strip():
        parser.error("no GEMINI_API_KEY")
    results = asyncio.run(live(chosen, spoken, args, ledger))
    name = "holdout.py" if args.holdout else "cases.py"
    report = {"kind": "live_model_benchmark", "set": name, "set_sha256": frozen_code(name),
              "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "limit_usd": args.limit_usd,
              "settings": CONFIGS[args.config], "summary": summary(results, args.config),
              "results": sorted(results, key=lambda r: r["task_id"])}
    print(json.dumps(report["summary"], indent=1, ensure_ascii=False))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                   encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
