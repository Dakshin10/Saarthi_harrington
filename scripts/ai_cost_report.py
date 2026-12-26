"""What did the cloud models cost, for what, and how much of it was wasted?

Reads ledgers written with AI_COST_LEDGER_PATH. No network, no key.

    python scripts/ai_cost_report.py ledger.jsonl [more.jsonl] [--json out.json] [--csv out.csv]
        [--usd-inr 85.0 --usd-inr-date 2026-12-26] [--verified verdicts.json]

A run that Saarthi calls "done" is only its own claim. Give the judged results
({"task_id": true or false}) with --verified to get the cost per verified success; without them the
report says "claimed". Costs that the provider did not report stay apart as "possible".
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

Row = dict[str, Any]
_VIEWS: dict[str, Callable[[Row], Any]] = {
    "day": lambda r: str(r.get("at", ""))[:10], "model": lambda r: r.get("model"),
    "stage": lambda r: r.get("stage"), "route": lambda r: r.get("route"),
    "mode": lambda r: r.get("mode"), "language": lambda r: r.get("language"),
    "task_category": lambda r: r.get("task_category"),
    "app_category": lambda r: r.get("app_category"), "result": lambda r: r.get("result"),
    "benchmark": lambda r: r.get("benchmark"),
}


def total(rows: Iterable[Row]) -> Row:
    rows = list(rows)
    return {
        "requests": len(rows), "answered": sum(r["result"] == "ok" for r in rows),
        "input_tokens": sum(r.get("input_tokens") or 0 for r in rows),
        "cached_tokens": sum(r.get("cached_tokens") or 0 for r in rows),
        "output_tokens": sum(r.get("output_tokens") or 0 for r in rows),
        "thinking_tokens": sum(r.get("thinking_tokens") or 0 for r in rows),
        "usd": round(sum(r.get("cost_usd") or 0 for r in rows), 6),
        "possible_usd": round(sum(r.get("possible_usd") or 0 for r in rows), 6),
        "unknown_cost_requests": sum(r.get("billing") == "unknown" for r in rows),
    }


def grouped(rows: list[Row], key: Callable[[Row], Any]) -> dict[str, Row]:
    groups: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        groups[str(key(r) or "unknown")].append(r)
    return {name: total(rs) for name, rs in sorted(groups.items())}


def tasks(rows: list[Row], attempts: list[Row], verified: dict[str, bool] | None) -> Row:
    ended = {r["task_id"]: r for r in rows if r.get("kind") == "task" and r.get("task_id")}
    spent: dict[str, float] = defaultdict(float)
    answered: dict[str, int] = defaultdict(int)
    for a in attempts:
        if a.get("task_id"):
            spent[a["task_id"]] += (a.get("cost_usd") or 0) + (a.get("possible_usd") or 0)
            answered[a["task_id"]] += a["result"] == "ok"
    used_ai = {t: r for t, r in ended.items() if t in spent}
    zero = {t: r for t, r in ended.items() if t not in spent}

    def good(task_id: str, row: Row) -> bool:
        return bool(verified.get(task_id)) if verified is not None else row["outcome"] == "done"

    won = [t for t, r in used_ai.items() if good(t, r)]
    lost = [t for t in used_ai if t not in won]
    used = sum(spent[t] for t in used_ai)
    return {
        "success_means": "verified" if verified is not None else "claimed by Saarthi, not verified",
        "ai_tasks": len(used_ai), "successful": len(won), "failed_or_stopped": len(lost),
        "usd_successful": round(sum(spent[t] for t in won), 6),
        "usd_wasted_on_failed": round(sum(spent[t] for t in lost), 6),
        "usd_per_ai_task": round(used / len(used_ai), 6) if used_ai else None,
        "usd_per_successful_ai_task": round(used / len(won), 6) if won else None,
        "zero_api_done": sum(r["outcome"] == "done" for r in zero.values()),
        "zero_api_not_done": sum(r["outcome"] != "done" for r in zero.values()),
        "tasks_without_an_end": len(set(spent) - set(ended)),
        "answers_per_ai_task": round(sum(answered[t] for t in used_ai) / len(used_ai), 2)
        if used_ai else None,
    }


def report(rows: list[Row], *, inr: float = 0.0, inr_date: str = "",
           verified: dict[str, bool] | None = None) -> Row:
    attempts = [r for r in rows if r.get("kind") == "attempt"]
    decisions = [r for r in rows if r.get("kind") == "decision"]
    out: Row = {
        "total": total(attempts),
        "retries": total(r for r in attempts if (r.get("attempt") or 1) > 1),
        "fallback": total(r for r in attempts if r.get("backup")),
        "rejected_answers": sum(r.get("validation") == "invalid" for r in decisions),
        "tasks": tasks(rows, attempts, verified),
        "pricing": sorted({str(r.get("pricing")) for r in attempts}),
        "unpriced_models": sorted({r["model"] for r in attempts if not r.get("priced", True)}),
        **{f"by_{name}": grouped(attempts, key) for name, key in _VIEWS.items()},
    }
    if inr > 0:
        out["inr"] = {"usd_inr": inr, "rate_date": inr_date or "not given",
                      "total": round(out["total"]["usd"] * inr, 4)}
    return out


def write_csv(out: Row, path: Path, inr: float) -> None:
    fields = ["view", "name", *total([]), *(["inr"] if inr > 0 else [])]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        for view in ("total", "retries", "fallback"):
            row = {"view": view, "name": "all", **out[view]}
            writer.writerow({**row, **({"inr": round(row["usd"] * inr, 4)} if inr > 0 else {})})
        for name in _VIEWS:
            for key, values in out[f"by_{name}"].items():
                row = {"view": name, "name": key, **values}
                writer.writerow({**row,
                                 **({"inr": round(row["usd"] * inr, 4)} if inr > 0 else {})})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ledger", nargs="+", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--usd-inr", type=float,
                        default=float(os.environ.get("AI_USD_INR_RATE") or 0))
    parser.add_argument("--usd-inr-date", default="")
    parser.add_argument("--verified", type=Path)
    args = parser.parse_args()
    from app.llm.cost_ledger import read_rows

    rows = [r for path in args.ledger for r in read_rows(path)]
    verified = json.loads(args.verified.read_text(encoding="utf-8")) if args.verified else None
    out = report(rows, inr=args.usd_inr, inr_date=args.usd_inr_date, verified=verified)
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    if args.csv:
        write_csv(out, args.csv, args.usd_inr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
