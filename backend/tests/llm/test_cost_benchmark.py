"""The benchmark itself: enough distinct cases, all needing a model, and a scorer that says no."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from eval.cost import cases as dev  # noqa: E402
from eval.cost import holdout  # noqa: E402


def test_every_required_scenario_has_a_case() -> None:
    assert len(dev.CASES) >= 50
    assert {c.scenario for c in dev.CASES} == set(range(1, 36))
    assert {c.category for c in dev.CASES} == set("ABCDEF")


def test_ids_are_unique_and_the_holdout_shares_no_screen() -> None:
    both = [*dev.CASES, *holdout.CASES]
    assert len({c.id for c in both}) == len(both)
    seen = {(c.goal, tuple(c.items)) for c in dev.CASES}
    assert not seen & {(c.goal, tuple(c.items)) for c in holdout.CASES}


@pytest.mark.parametrize("extra", [[], ["--holdout"]])
def test_every_case_needs_a_model_and_wrong_answers_fail(extra: list[str]) -> None:
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "cost_benchmark.py"), *extra],
                          capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env=None, check=False)
    assert done.returncode == 0, done.stdout[-1500:]
    assert "0 EXCLUDED_ZERO_API" in done.stdout


def test_a_live_run_needs_a_limit() -> None:
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "cost_benchmark.py"), "--live"],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
    assert done.returncode == 2 and "--limit-usd" in done.stderr
