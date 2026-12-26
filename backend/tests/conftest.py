"""Shared test setup: no test may reach a real model through action mode's understanding step."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent import action_understanding, decision_cache
from app.llm import cost_ledger, gemini_retry


@pytest.fixture(autouse=True)
def _no_understanding_call(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_answer(_prompt: str) -> dict[str, Any] | None:
        return None

    monkeypatch.setattr(action_understanding, "call_understanding", no_answer)


@pytest.fixture(autouse=True)
def _no_resting_model() -> None:
    gemini_retry.reset_rests()
    decision_cache.reset()
    cost_ledger.reset()
