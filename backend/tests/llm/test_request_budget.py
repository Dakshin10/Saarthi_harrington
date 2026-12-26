"""One time budget per request, and the rest period of a slow main model."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest

from app.agent.action_schemas import ActionRun
from app.agent.nodes import action_agent
from app.agent.nodes.plan import plan_node
from app.agent.schemas import ScreenSnapshot
from app.agent.state import SessionState
from app.llm import budget, gemini_retry
from app.llm.gemini_retry import GeminiCallError, call_gemini
from tests.llm.test_gemini_retry import MAIN, OTHER, Script, _settings


async def test_after_one_timeout_the_backup_goes_first_for_five_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [1000.0]
    monkeypatch.setattr(gemini_retry, "_clock", lambda: now[0])
    call = Script(main=[60.0, 0.0], other=[0.0, 0.0, 0.0])
    await call_gemini(call, _settings(), limit_seconds=3)
    assert call.seen == [MAIN, OTHER]

    now[0] += 299
    assert await call_gemini(call, _settings(), limit_seconds=3) == ("answer", OTHER)
    assert call.seen == [MAIN, OTHER, OTHER], "the slow model must not be waited for again"

    now[0] += 2
    assert await call_gemini(call, _settings(), limit_seconds=3) == ("answer", MAIN)


async def test_main_model_still_answers_when_the_backup_fails_during_the_rest() -> None:
    gemini_retry.rest_model(MAIN, 300)
    call = Script(main=[0.0], other=[503, 503, 503])
    assert await call_gemini(call, _settings(), limit_seconds=5) == ("answer", MAIN)


async def test_a_503_does_not_put_the_main_model_to_rest() -> None:
    call = Script(main=[503, 503, 503, 0.0], other=[0.0])
    await call_gemini(call, _settings(), limit_seconds=5)
    assert await call_gemini(call, _settings(), limit_seconds=5) == ("answer", MAIN)


async def test_all_calls_of_one_request_share_the_budget() -> None:
    started = time.monotonic()
    with budget.request_budget(2.5):
        for _ in range(4):
            with pytest.raises(GeminiCallError):
                await call_gemini(Script(main=[60.0], other=[60.0]), _settings(), limit_seconds=8)
    assert time.monotonic() - started < 3.0


async def test_no_call_starts_when_the_budget_is_low() -> None:
    call = Script(main=[0.0])
    with budget.request_budget(0.2), pytest.raises(GeminiCallError, match="budget"):
        await call_gemini(call, _settings(), limit_seconds=8)
    assert call.seen == []


async def test_parallel_calls_and_inner_budgets_cannot_extend_it() -> None:
    with budget.request_budget(2.0), budget.request_budget(60.0):
        left = await asyncio.gather(*(asyncio.to_thread(budget.remaining) for _ in range(2)))
    assert all(x is not None and x <= 2.0 for x in left)
    assert budget.remaining() is None


async def test_background_work_is_not_cut_by_the_request() -> None:
    with budget.request_budget(0.1), budget.no_budget():
        assert budget.remaining() is None


async def test_planning_stops_with_an_honest_answer_when_time_is_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def never(*_: Any, **__: Any) -> Any:
        raise AssertionError("no planner may start without time left")

    monkeypatch.setattr("app.agent.nodes.plan.plan_from_app_map", never)
    monkeypatch.setattr("app.agent.nodes.plan.plan_intent_with_llm", never)
    monkeypatch.setattr("app.agent.nodes.plan.fetch_grounded_high_level_plan", never)
    state = SessionState(session_id="s", install_id="i", event_type="UTTERANCE")
    state = state.model_copy(update={
        "transcript": "arrange my zebra widgets", "goal": "arrange zebra widgets"})
    with budget.request_budget(0.1):
        out = await plan_node(state)
    assert out.get("plan") is None
    assert out["directive"]["type"] == "SPEAK"
    assert "too long" in out["directive"]["caption_text"]


async def test_action_makes_no_second_model_attempt_without_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def bad(prompt: str, **kwargs: Any) -> None:
        calls.append(prompt)
        await asyncio.sleep(0.3)

    monkeypatch.setattr(action_agent, "call_action_model", bad)
    run = ActionRun(run_id="r", goal="do a strange thing", started_at=time.time())
    snap = ScreenSnapshot(snapshot_id="s1", package="com.example.app", elements=[])
    with budget.request_budget(budget.LOW_SECONDS + 0.2):
        out = await action_agent._tree_rung(run, snap)
    assert len(calls) == 1
    assert out["directive"]["outcome"] == "failed"


def test_the_budget_fits_inside_both_phone_limits() -> None:
    seconds = _settings().request_budget_seconds
    assert seconds == 12.0
    assert seconds < 15  # guide: mobile/lib/core/backend_api.dart _utteranceTimeout
