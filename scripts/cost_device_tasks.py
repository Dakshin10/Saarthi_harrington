"""Does every device task of the cost benchmark really need a model? No phone, no network.

    python scripts/cost_device_tasks.py [--frozen docs/universal-agent/PHASE2_TASKS.md]

A task that a fixed rule finishes is printed as EXCLUDED_ZERO_API and must be replaced. The frozen
holdout of the accuracy audit is only compared for equal wording; its content is never printed.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]
for name, value in (("DATABASE_URL", "sqlite+aiosqlite://"), ("JWT_SECRET", "placeholder-" * 4),
                    ("GROQ_API_KEY", "ci-placeholder"), ("APP_ENV", "test")):
    os.environ.setdefault(name, value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path,
                        default=ROOT / "docs" / "universal-agent" / "PHASE2_TASKS.md")
    args = parser.parse_args()
    from eval.cost.device_tasks import TASKS

    from app.agent.action_known import rung_knows
    from app.agent.action_schemas import ActionRun
    from app.agent.nodes.action_agent import _only_opens

    frozen = args.frozen.read_text(encoding="utf-8").casefold() if args.frozen.exists() else ""
    bad = 0
    for task in TASKS:
        run = ActionRun(run_id="x", goal=task.goal, language=task.language)
        fixed = rung_knows(task.goal, date.today(), task.language) or _only_opens(run) is not None
        used = task.goal.casefold() in frozen
        bad += fixed or used
        verdict = "EXCLUDED_ZERO_API" if fixed else "ALREADY_USED" if used else "needs a model"
        print(f"{task.id} {task.category} {task.language} {verdict}")
    print(f"{len(TASKS)} tasks, {bad} to replace")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
