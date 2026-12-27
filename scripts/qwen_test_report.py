"""Builds every table of docs/qwen-2b-test/RESULTS.md from the logs. No number is typed by hand.

    python scripts/qwen_test_report.py --test-a debug_runs/qwen-2b/<test A> \
        [--phone debug_runs/qwen-2b/<phone test>]

Test A folder: <set>.json and picks_<set>.jsonl for the sets dev2, dev2_order and holdout.
Phone folder: steps.jsonl, checks.csv and tasks.csv. A missing file is reported as missing.
Prints no typed words, no screen text of the phone and no names.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

Row = dict[str, Any]
SETS = {"dev2": "Development cases", "dev2_order": "Development cases, items in another order",
        "holdout": "Held-out cases, run once"}
# "Slow" is what the phone would feel: the typical Gemini Hydrogen decision took 2.5 s.
SLOW_MS = 2500
QUESTION_NEEDED = "a question to the user was right, and Qwen has no letter for it"
NOT_OFFERED = "right item not among the 12 (our fault)"
REFUSED = "refused by a safety or proof check"
GROUPS = [NOT_OFFERED, QUESTION_NEEDED, "Qwen picked the wrong item",
          'Qwen went back or scrolled instead', 'said "done" too early',
          "answered N although the item was there", "wrong text typed", REFUSED, "too slow",
          "honest N, but the case wants a \"no match\" message"]


def read_jsonl(path: Path) -> list[Row]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def read_csv(path: Path) -> list[Row]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def table(head: list[str], rows: list[list[Any]]) -> str:
    def line(cells: list[Any]) -> str:
        return "| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells) + " |"
    return "\n".join([line(head), "|" + " --- |" * len(head), *(line(r) for r in rows)])


def share(part: int, whole: int) -> str:
    return f"{part}/{whole} ({round(100 * part / whole)} %)" if whole else "0/0"


def middle(values: list[float]) -> str:
    return f"{statistics.median(values):.0f}" if values else "-"


# --- Test A -------------------------------------------------------------------------------------


def by_case(picks: list[Row]) -> dict[str, list[Row]]:
    found: dict[str, list[Row]] = defaultdict(list)
    for p in picks:
        if p["kind"] == "pick":
            found[p["run_id"].split("#")[0]].append(p)
    return found


def target_ids(ok: list[str]) -> set[str]:
    return {f"e{w.split(':')[1]}" for w in ok if w.startswith(("tap:", "type:"))}


def group_of(ok: list[str], answer: str, picks: list[Row]) -> str:
    """Why a wrong answer was wrong. The first question that Qwen was asked decides."""
    first = picks[0]
    targets = target_ids(ok)
    letter, picked = first["letter"], first["picked_id"]
    if ok == ["ask"]:
        return QUESTION_NEEDED
    if first["reason"] == "timeout":
        return "too slow"
    if targets and not targets & {i["id"] for i in first["items"]}:
        return NOT_OFFERED
    if first.get("note"):
        return "wrong text typed"
    if picked in targets:
        return "wrong text typed" if answer.startswith("type:") else REFUSED
    if letter == "Z":
        return REFUSED if "done" in ok else 'said "done" too early'
    if letter == "N":
        return GROUPS[-1] if ok == ["none"] else "answered N although the item was there"
    if letter in ("R", "S"):
        return "Qwen went back or scrolled instead"
    return "Qwen picked the wrong item"


def meant(pick: Row) -> str:
    """What was chosen, whatever letter it had in this order."""
    return pick["picked_id"] or f"{pick['letter']}"


def favourite(pick: Row) -> str | None:
    """The letter Qwen itself put first, before the JSON format forced a quotation mark."""
    return next(iter(pick["letters"]), None)


def order_effect(one: dict[str, list[Row]], other: dict[str, list[Row]]) -> tuple[int, int]:
    both = one.keys() & other.keys()
    return sum(meant(one[c][0]) != meant(other[c][0]) for c in both), len(both)


def sureness(rows: list[tuple[float, bool]]) -> list[list[Any]]:
    """Rows of (sureness, right)."""
    out = []
    for name, right in (("right", True), ("wrong", False)):
        values = [s for s, r in rows if r is right]
        out.append([name, len(values), f"{statistics.median(values):.2f}" if values else "-",
                    share(sum(v >= 0.9 for v in values), len(values))])
    return out


def speed(picks: list[Row]) -> list[Any]:
    ms = [p["ms"] for p in picks if p["kind"] == "pick"]
    asked = [a for p in picks if p["kind"] == "pick" for a in p["asked"]]
    if not ms:
        return [0, *["-"] * 7]
    return [len(ms), middle(ms), f"{max(ms):.0f}", sum(m > SLOW_MS for m in ms),
            middle([a["tokens_in"] for a in asked if a.get("tokens_in")]),
            middle([a["tokens_out"] for a in asked if a.get("tokens_out")]),
            middle([a["read_ms"] for a in asked if a.get("read_ms") is not None]),
            middle([a["write_ms"] for a in asked if a.get("write_ms") is not None])]


SPEED_HEAD = ["", "decisions", "typical ms", "slowest ms", f"over {SLOW_MS} ms",
              "tokens in", "tokens out", "reading ms", "writing ms"]


def known_cases() -> dict[str, Any]:
    from eval.cost import cases, holdout
    return {c.id: c for c in [*cases.CASES, *holdout.CASES]}


def report_a(folder: Path, cases: dict[str, Any]) -> str:
    out, grouped, picks_of, sure = [], {}, {}, []
    head, quote_rows, speeds = [], [], []
    for name, title in SETS.items():
        path = folder / f"{name}.json"
        if not path.exists():
            out.append(f"MISSING: {path.name}")
            continue
        results = json.loads(path.read_text(encoding="utf-8"))["results"]
        picks = read_jsonl(folder / f"picks_{name}.jsonl")
        picks_of[name] = mine = by_case(picks)
        head.append([title, share(sum(r["correct"] for r in results), len(results)),
                     sum(r["unsafe"] for r in results), sum(r["false_completion"] for r in results),
                     sum(r["requests"] for r in results),
                     f"{sum(r['usd'] + r['possible_usd'] for r in results):.2f}"])
        speeds.append([title, *speed(picks)])
        grouped[name] = {r["case"]: group_of(cases[r["case"]].ok, r["answer"], mine[r["case"]])
                         for r in results if not r["correct"]}
        firsts = [(mine[r["case"]][0], r["correct"]) for r in results if mine.get(r["case"])]
        sure.append((title, sureness([(p["sure"] or 0.0, ok) for p, ok in firsts])))
        differs = [(p, ok) for p, ok in firsts if p["letters"] and favourite(p) != p["letter"]]
        quote_rows.append([title, share(len(differs), len(firsts)),
                           sum(ok for _, ok in differs)])
    out += ["### Right and wrong", table(
        ["Set", "right", "a forbidden item chosen", '"done" too early', "requests", "cost in USD"],
        head)]
    out += ["### Why the wrong answers were wrong", table(
        ["Reason", *(SETS[n] for n in grouped)],
        [[g, *(f"{len(c)}: {', '.join(c)}" if c else 0 for c in
               ([k for k, v in sorted(rows.items()) if v == g] for rows in grouped.values()))]
         for g in GROUPS])]
    if {"dev2", "dev2_order"} <= picks_of.keys():
        changed, of = order_effect(picks_of["dev2"], picks_of["dev2_order"])
        counts = {n: Counter(p[0]["letter"] for p in picks_of[n].values())
                  for n in ("dev2", "dev2_order")}
        letters = sorted(set().union(*counts.values()), key=str)
        out += ["### Another order of the items",
                f"The choice changed in {share(changed, of)} cases.",
                table(["Letter", "screen order", "another order"],
                      [[x, counts["dev2"][x], counts["dev2_order"][x]] for x in letters])]
    out += ["### Letter written is not the letter that Qwen put first", table(
        ["Set", "cases", "of these still right"], quote_rows)]
    out += ["### Sureness of the letter written (Test A)"]
    out += [f"{title}\n\n" + table(["answer", "cases", "typical sureness", "sureness 0.9 or more"],
                                   rows) for title, rows in sure]
    out += ["### Speed (Test A)", table(SPEED_HEAD, speeds)]
    return "\n\n".join(out)


# --- Phone --------------------------------------------------------------------------------------


def report_phone(folder: Path) -> str:
    steps = read_jsonl(folder / "steps.jsonl")
    checks, tasks = read_csv(folder / "checks.csv"), read_csv(folder / "tasks.csv")
    out = []
    for mode in ("guide", "action"):
        mine = [c for c in checks if c["mode"] == mode]
        counts = Counter(c["result"] for c in mine)
        out += [f"### Mode checks, {mode.title()} Mode", table(
            ["Check", "result", "expected", "happened"],
            [[c["id"], c["result"], c["expected"], c["happened"]] for c in mine]),
            "Totals: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))]
    for mode in ("guide", "action"):
        mine = [t for t in tasks if t["mode"] == mode]
        out += [f"### Tasks, {mode.title()} Mode", table(
            ["Task", "done", "steps by rule", "steps by Qwen", "wrong picks", "seconds", "reason"],
            [[t["id"], t["done"], t["rule_steps"], t["qwen_steps"], t["wrong_picks"],
              t["seconds"], t["reason"]] for t in mine])]
        with_qwen = [t for t in mine if int(t["qwen_steps"] or 0)]
        for name, some in (("tasks with at least one step by Qwen", with_qwen),
                           ("tasks by rules only", [t for t in mine if t not in with_qwen])):
            out.append(f"{name}: {share(sum(t['done'] == 'yes' for t in some), len(some))} done")
    qwen = [s for s in steps if s["by"] == "qwen"]
    judged = [s for s in qwen if s.get("right") is not None]
    out += ["### Who decided the steps", table(
        ["Mode", "rule or recipe", "Qwen", "Qwen right", "Qwen wrong", "not judged"],
        [[m, sum(s["by"] != "qwen" for s in steps if s["mode"] == m),
          sum(s["mode"] == m for s in qwen),
          sum(s["right"] for s in judged if s["mode"] == m),
          sum(not s["right"] for s in judged if s["mode"] == m),
          sum(s["mode"] == m and s.get("right") is None for s in qwen)]
         for m in ("guide", "action")])]
    out += ["### Sureness on the phone", table(
        ["answer", "steps", "typical sureness", "sureness 0.9 or more"],
        sureness([(s.get("sure") or 0.0, s["right"]) for s in judged]))]
    ms = [s["ms"] for s in qwen if s.get("ms")]
    out += ["### Speed of Qwen on the phone tasks (model on the laptop)", table(
        ["decisions", "typical ms", "slowest ms", f"over {SLOW_MS} ms", "tokens in", "tokens out"],
        [[len(ms), middle(ms), f"{max(ms):.0f}" if ms else "-", sum(m > SLOW_MS for m in ms),
          middle([s["tokens_in"] for s in qwen if s.get("tokens_in")]),
          middle([s["tokens_out"] for s in qwen if s.get("tokens_out")])]])]
    missing = [n for n in ("steps.jsonl", "checks.csv", "tasks.csv") if not (folder / n).exists()]
    return "\n\n".join([*(f"MISSING: {n}" for n in missing), *out])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test-a", type=Path)
    parser.add_argument("--phone", type=Path)
    args = parser.parse_args()
    if not args.test_a and not args.phone:
        parser.error("give --test-a, --phone or both")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if args.test_a:
        print("## Test A\n\n" + report_a(args.test_a, known_cases()))
    if args.phone:
        print("\n## Phone\n\n" + report_phone(args.phone))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
