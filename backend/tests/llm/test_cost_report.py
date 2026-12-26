"""The report counts every request, keeps claims apart from proof, and never hides waste."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

_PATH = Path(__file__).resolve().parents[3] / "scripts" / "ai_cost_report.py"
_SPEC = importlib.util.spec_from_file_location("ai_cost_report", _PATH)
assert _SPEC and _SPEC.loader
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def attempt(task: str, usd: float | None, **over: Any) -> dict[str, Any]:
    return {"kind": "attempt", "at": "2026-12-26T10:00:00", "task_id": task, "model": "m",
            "result": "ok", "attempt": 1, "backup": False, "cost_usd": usd, "possible_usd": 0.0,
            "billing": "measured", "input_tokens": 100, "output_tokens": 10, **over}


def ended(task: str, outcome: str) -> dict[str, Any]:
    return {"kind": "task", "task_id": task, "outcome": outcome}


ROWS = [
    attempt("a", 0.01), attempt("a", 0.02, attempt=2, backup=True), ended("a", "done"),
    attempt("b", None, result="timeout", billing="unknown", possible_usd=0.03),
    ended("b", "failed"), attempt("c", 0.01), ended("c", "done"), ended("zero", "done"),
    ended("crash", "failed"),
]


def test_waste_and_zero_call_tasks_are_reported_apart() -> None:
    out = script.report(ROWS)
    assert out["total"]["usd"] == pytest.approx(0.04)
    assert out["total"]["possible_usd"] == pytest.approx(0.03)
    assert out["fallback"]["requests"] == out["retries"]["requests"] == 1
    t = out["tasks"]
    assert (t["ai_tasks"], t["successful"], t["zero_api_done"], t["zero_api_not_done"]) == (
        3, 2, 1, 1)
    assert t["usd_wasted_on_failed"] == pytest.approx(0.03)
    assert t["usd_per_successful_ai_task"] == pytest.approx(0.07 / 2)
    assert "not verified" in t["success_means"]


def test_a_false_claim_is_no_success() -> None:
    t = script.report(ROWS, verified={"a": True, "c": False})["tasks"]
    assert (t["successful"], t["success_means"]) == (1, "verified")
    assert t["usd_per_successful_ai_task"] == pytest.approx(0.07)


def test_csv_and_rupees(tmp_path: Path) -> None:
    out = script.report(ROWS, inr=85.0, inr_date="2026-12-26")
    assert out["inr"]["total"] == pytest.approx(3.4)
    script.write_csv(out, tmp_path / "x.csv", 85.0)
    lines = (tmp_path / "x.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0].endswith(",inr") and any(x.startswith("model,m,") for x in lines)
