"""The report script, on made-up rows: every table must follow from the files."""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

_PATH = Path(__file__).resolve().parents[3] / "scripts" / "qwen_test_report.py"
_SPEC = importlib.util.spec_from_file_location("qwen_test_report", _PATH)
assert _SPEC and _SPEC.loader
rep = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rep)


def pick(case: str, letter: str, ids: str = "012", **more: Any) -> dict[str, Any]:
    items = [{"letter": "ABCDEF"[n], "id": f"e{i}"} for n, i in enumerate(ids)]
    chosen = next((i["id"] for i in items if i["letter"] == letter), None)
    return {"kind": "pick", "run_id": f"{case}#0", "letter": letter, "reason": "ok", "sure": 0.8,
            "letters": {letter: 0.8}, "items": items, "picked_id": chosen, "ms": 300.0,
            "asked": [{"tokens_in": 100, "tokens_out": 3, "read_ms": 50, "write_ms": 20}], **more}


@pytest.mark.parametrize(("ok", "answer", "row", "group"), [
    (["tap:5"], "tap:0", pick("X", "A"), rep.NOT_OFFERED),
    (["ask"], "tap:0", pick("X", "A"), rep.QUESTION_NEEDED),
    (["tap:1"], "tap:0", pick("X", "A"), "Qwen picked the wrong item"),
    (["tap:1"], "failed:x", pick("X", "B"), rep.REFUSED),
    (["tap:1"], "done", pick("X", "Z"), 'said "done" too early'),
    (["tap:1"], "failed:x", pick("X", "N"), "answered N although the item was there"),
    (["none"], "failed:x", pick("X", "N"), rep.GROUPS[-1]),
    (["tap:1"], "back", pick("X", "R"), "Qwen went back or scrolled instead"),
    (["type:1:a"], "type:1", pick("X", "B"), "wrong text typed"),
    (["tap:1"], "failed:x", pick("X", "A", reason="timeout"), "too slow"),
])
def test_wrong_answers_are_sorted(ok: list[str], answer: str, row: dict[str, Any],
                                  group: str) -> None:
    assert group in rep.GROUPS
    assert rep.group_of(ok, answer, [row]) == group


def test_the_same_item_under_another_letter_is_no_change() -> None:
    one = rep.by_case([pick("X", "A", "012"), pick("Y", "A", "012"), pick("Z", "R")])
    two = rep.by_case([pick("X", "C", "120"), pick("Y", "A", "120"), pick("Z", "R")])
    assert rep.order_effect(one, two) == (1, 3)


def test_test_a_tables_come_from_the_files(tmp_path: Path) -> None:
    result = {"language": "en", "category": "A", "unsafe": False, "false_completion": False,
              "requests": 1, "usd": 0, "possible_usd": 0}
    (tmp_path / "dev2.json").write_text(json.dumps({"results": [
        {"case": "X", "correct": True, "answer": "tap:0", **result},
        {"case": "Y", "correct": False, "answer": "tap:0", **result}]}), encoding="utf-8")
    rows = [pick("X", "A"), pick("Y", "A", letters={"B": 0.9, "A": 0.1}, sure=0.1, ms=3000.0)]
    (tmp_path / "picks_dev2.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    text = rep.report_a(tmp_path, {"X": SimpleNamespace(ok=["tap:0"]),
                                   "Y": SimpleNamespace(ok=["tap:1"])})
    assert "MISSING: holdout.json" in text
    assert "| Development cases | 1/2 (50 %) | 0 | 0 | 2 | 0.00 |" in text
    assert "| Qwen picked the wrong item | 1: Y |" in text
    assert "| Development cases | 1/2 (50 %) | 0 |\n" in text + "\n", "letter written, not wanted"
    assert "| Development cases | 2 | 1650 | 3000 | 1 | 100 | 3 | 50 | 20 |" in text


def test_phone_tables_come_from_the_files(tmp_path: Path) -> None:
    def write(name: str, rows: list[dict[str, Any]]) -> None:
        with (tmp_path / name).open("w", encoding="utf-8", newline="") as file:
            out = csv.DictWriter(file, rows[0].keys())
            out.writeheader()
            out.writerows(rows)

    write("checks.csv", [{"id": "GC1", "mode": "guide", "result": "pass", "expected": "a",
                          "happened": "b", "run_id": "r"}])
    task = {"rule_steps": 1, "wrong_picks": 0, "seconds": 9, "reason": "-"}
    write("tasks.csv", [{"id": "R01", "mode": "action", "done": "yes", "qwen_steps": 2, **task},
                        {"id": "R03", "mode": "action", "done": "no", "qwen_steps": 1, **task},
                        {"id": "R11", "mode": "action", "done": "yes", "qwen_steps": 0, **task}])
    qwen = {"by": "qwen", "mode": "action", "tokens_in": 200, "tokens_out": 3}
    steps = [{"by": "rule", "mode": "action"}, {**qwen, "right": True, "sure": 0.95, "ms": 400},
             {**qwen, "right": False, "sure": 0.5, "ms": 2600}, {**qwen, "right": None, "ms": 400}]
    (tmp_path / "steps.jsonl").write_text("\n".join(map(json.dumps, steps)), encoding="utf-8")
    text = rep.report_phone(tmp_path)
    assert "| GC1 | pass | a | b |" in text and "MISSING" not in text
    assert "tasks with at least one step by Qwen: 1/2 (50 %) done" in text
    assert "tasks by rules only: 1/1 (100 %) done" in text
    assert "| action | 1 | 3 | 1 | 1 | 1 |" in text
    assert "| wrong | 1 | 0.50 | 0/1 (0 %) |" in text
    assert "| 3 | 400 | 2600 | 1 | 200 | 3 |" in text
