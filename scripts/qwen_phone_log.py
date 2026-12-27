"""Writes the logs of the Qwen phone test (docs/qwen-2b-test) while it runs. On this computer only.

    python scripts/qwen_phone_log.py RUN collect                 # leave it running
    python scripts/qwen_phone_log.py RUN begin R01               # the next run belongs to R01
    python scripts/qwen_phone_log.py RUN judge R01 3 wrong "opened a reaction video"
    python scripts/qwen_phone_log.py RUN check GC1 guide pass "never acts" "15 s, nothing pressed"
    python scripts/qwen_phone_log.py RUN task R01 action yes "official trailer is open"

RUN is the folder that the test server writes to (trace/, picks.jsonl). `collect` turns them into
one row per step in steps.jsonl, right after the step. It reads files only, never the phone.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Any

Row = dict[str, Any]
CHECK_FIELDS = ["id", "mode", "result", "expected", "happened", "run_id"]
TASK_FIELDS = ["id", "mode", "done", "rule_steps", "qwen_steps", "wrong_picks", "seconds", "reason",
               "run_id"]
_POLL_SECONDS = 0.3
_MESSAGE = re.compile(r"_(?:ws_from_phone|ws_to_phone|request|reply)\.json$")


def read_rows(path: Path) -> list[Row]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def unpacked(body: Any) -> list[Row]:
    if not isinstance(body, dict):
        return []
    return body["messages"] if isinstance(body.get("messages"), list) else [body]


class Collector:
    """Pairs what the server told the phone with what Qwen chose before and what came of it."""

    def __init__(self, run: Path) -> None:
        self.run = run
        self.open: Row | None = None
        self.start: Row = {}
        self.screens: dict[str, Row] = {}
        self.number = 0
        self.seen: set[str] = set()
        self.used_picks: set[tuple[str, str, int]] = set()

    def look(self) -> None:
        for path in sorted((self.run / "trace").glob("*/*.json"), key=lambda p: p.name):
            if str(path) in self.seen or not _MESSAGE.search(path.name):
                continue
            try:
                message = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:  # still being written: next time
                return
            self.seen.add(str(path))
            # The phone uses plain requests to .../action, or the stream with the same messages.
            if str(message.get("path", "")).endswith(("/action", "/stream")):
                for body in unpacked(message.get("body")):
                    self.take(message["at_ms"], body)

    def take(self, at_ms: int, body: Row) -> None:
        kind = body.get("type")
        screen = body.get("screen") or {}
        if screen.get("snapshot_id"):
            self.screens[screen["snapshot_id"]] = screen
        if kind == "action_start":
            self.close("no answer")
            self.number = 0
            self.start = {"mode": body.get("mode", "action"), "at_ms": at_ms}
        elif kind in ("action_step", "confirm_action"):
            self.close("no result")
            self.open = self.step(at_ms, body, kind)
        elif kind == "action_result":
            result = body.get("outcome")
            before = self.open or {}
            same = before.get("signature") == screen.get("screen_signature")
            self.close(result, reason=body.get("reason_code"), executed=body.get("executed"),
                       confirm=body.get("confirm"), page_changed=not same if screen else None,
                       app_after=screen.get("package"))
        elif kind == "action_control":
            self.close("stopped")
            self.write({**self.base(at_ms, body), "by": "user", "did": body.get("command")})
        elif kind == "action_done":
            self.close("no result")
            picks = self.picks(body.get("run_id"))
            self.write({**self.base(at_ms, body), **self.chosen(picks), "did": "end",
                        "result": body.get("outcome"), "reason": body.get("reason_code")})

    def base(self, at_ms: int, body: Row) -> Row:
        self.number += 1
        current = self.run / "current.txt"
        return {"id": current.read_text(encoding="utf-8").strip() if current.exists() else "",
                "run_id": body.get("run_id"), "mode": self.start.get("mode"), "step": self.number,
                "at_ms": at_ms, "since_start_ms": at_ms - self.start.get("at_ms", at_ms),
                "right": None, "evidence": ""}

    def step(self, at_ms: int, body: Row, kind: str) -> Row:
        first = (body.get("steps") or [{}])[0]
        screen = self.screens.get(body.get("snapshot_id") or "", {})
        el = next((e for e in screen.get("elements") or [] if e["id"] == first.get("element_id")),
                  {})
        picks = self.picks(body.get("run_id")) if body.get("rung") == "tree" else []
        return {**self.base(at_ms, body), **self.chosen(picks), "rung": body.get("rung"),
                "app": screen.get("package"), "signature": screen.get("screen_signature"),
                "did": "ask" if kind == "confirm_action" else first.get("action"),
                "steps_in_command": len(body.get("steps") or []),
                "opens": first.get("package"), "label": first.get("label") or el.get("text"),
                "place": el.get("bounds_norm"), "typed_letters": len(first.get("text") or "")}

    def picks(self, run_id: Any) -> list[Row]:
        fresh = []
        for p in read_rows(self.run / "picks.jsonl"):
            key = (str(p.get("run_id")), str(p.get("snapshot_id")), p.get("at_ms", 0))
            if p["kind"] == "pick" and p.get("run_id") == run_id and key not in self.used_picks:
                self.used_picks.add(key)
                fresh.append(p)
        return fresh

    @staticmethod
    def chosen(picks: list[Row]) -> Row:
        if not picks:
            return {"by": "rule"}
        last = picks[-1]
        asked = [a for p in picks for a in p["asked"]]
        return {"by": "qwen", "letter": last["letter"], "sure": last["sure"],
                "picked_id": last["picked_id"], "note": last.get("note"),
                "refused_before": [p["letter"] for p in picks[:-1]],
                "items": [f"{i['letter']} {i['name']}" for i in last["items"]],
                "screen_items": last["screen_items"], "reason_model": last["reason"],
                "tokens_in": sum(a.get("tokens_in") or 0 for a in asked),
                "tokens_out": sum(a.get("tokens_out") or 0 for a in asked),
                "questions": len(asked), "load_ms": max(a.get("load_ms") or 0 for a in asked),
                "ms": round(sum(p["ms"] for p in picks), 1)}

    def close(self, result: Any, **more: Any) -> None:
        if self.open is not None:
            self.write({**self.open, "result": result, **more})
            self.open = None

    def write(self, row: Row) -> None:
        with (self.run / "steps.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def judge(run: Path, task: str, step: int, right: bool, evidence: str) -> None:
    """The last run of [task] is the one that is judged."""
    path = run / "steps.jsonl"
    rows = read_rows(path)
    last = [r["run_id"] for r in rows if r["id"] == task][-1]
    changed = [{**r, "right": right, "evidence": evidence}
               if (r["id"], r["run_id"], r["step"]) == (task, last, step) else r for r in rows]
    if changed == rows:
        raise SystemExit("no such step, or it was judged like this already")
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in changed),
                    encoding="utf-8")


def add(path: Path, fields: list[str], row: Row) -> None:
    new = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as file:
        out = csv.DictWriter(file, fields)
        if new:
            out.writeheader()
        out.writerow(row)


def last_run(run: Path, task: str) -> list[Row]:
    mine = [r for r in read_rows(run / "steps.jsonl") if r["id"] == task]
    return [r for r in mine if r["run_id"] == mine[-1]["run_id"]] if mine else []


def task_row(steps: list[Row], task: str, mode: str, done: str, reason: str) -> Row:
    acts = [s for s in steps if s["by"] != "user"]
    return {"id": task, "mode": mode, "done": done,
            "rule_steps": sum(s["by"] == "rule" and s["did"] != "end" for s in acts),
            "qwen_steps": sum(s["by"] == "qwen" for s in acts),
            "wrong_picks": sum(s["by"] == "qwen" and s["right"] is False for s in acts),
            "seconds": round(max((s["since_start_ms"] for s in steps), default=0) / 1000, 1),
            "reason": reason, "run_id": steps[-1]["run_id"] if steps else ""}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", type=Path)
    parser.add_argument("what", choices=["collect", "begin", "judge", "check", "task"])
    parser.add_argument("rest", nargs="*")
    args = parser.parse_args()
    run, rest = args.run, args.rest
    if args.what == "collect":
        collector = Collector(run)
        while True:
            collector.look()
            time.sleep(_POLL_SECONDS)
    if args.what == "begin":
        (run / "current.txt").write_text(rest[0], encoding="utf-8")
    elif args.what == "judge":
        judge(run, rest[0], int(rest[1]), {"right": True, "wrong": False}[rest[2]], rest[3])
    elif args.what == "check":
        steps = last_run(run, rest[0])
        add(run / "checks.csv", CHECK_FIELDS, dict(zip(
            CHECK_FIELDS, [rest[0], rest[1], rest[2], rest[3], rest[4],
                           steps[-1]["run_id"] if steps else ""], strict=True)))
    else:
        task, mode, done, reason = rest
        add(run / "tasks.csv", TASK_FIELDS, task_row(last_run(run, task), task, mode, done, reason))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
