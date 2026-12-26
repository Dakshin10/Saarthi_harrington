"""Every request is accounted for, nothing private is written, and limits hold before sending."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.config import Settings, get_settings
from app.llm import cost_ledger, gemini_retry, pricing
from app.llm.gemini_retry import GeminiCallError, RequestSize, call_gemini

LITE, HYDROGEN, HELIUM = "gemini-3.1-flash-lite", "gemini-4-hydrogen", "gemini-helium"


class ApiError(Exception):
    def __init__(self, code: int, retry_after: str | None = None) -> None:
        super().__init__("the message may repeat the prompt: SECRET GOAL")
        self.code = code
        headers = {"retry-after": retry_after} if retry_after else {}
        self.response = SimpleNamespace(headers=headers)


@pytest.fixture(autouse=True)
def _api_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    from google.genai import errors

    monkeypatch.setattr(errors, "APIError", ApiError)


@pytest.fixture
def ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "cost" / "ledger.jsonl"
    monkeypatch.setattr(get_settings(), "ai_cost_ledger_path", str(path))
    return path


def answer(tokens_in: int = 1000, tokens_out: int = 50, thinking: int = 150,
           cached: int = 0) -> Any:
    return SimpleNamespace(text="{}", usage_metadata=SimpleNamespace(
        prompt_token_count=tokens_in, candidates_token_count=tokens_out,
        thoughts_token_count=thinking, cached_content_token_count=cached,
        total_token_count=tokens_in + tokens_out + thinking))


def settings(**over: Any) -> Settings:
    return get_settings().model_copy(update={
        "gemini_model": HYDROGEN, "gemini_fallback_model": HELIUM, "gemini_transient_retries": 0,
        "gemini_api_key": "test-key-never-written", **over})


def replies(*script: Any) -> tuple[Any, list[str]]:
    asked: list[str] = []
    left = list(script)

    async def build(model: str) -> Any:
        asked.append(model)
        step = left.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step

    return build, asked


def attempts(path: Path) -> list[dict[str, Any]]:
    return [r for r in cost_ledger.read_rows(path) if r["kind"] == "attempt"]


async def test_thinking_is_output_and_cached_input_is_cheaper(ledger: Path) -> None:
    build, _ = replies(answer(1000, 50, 150, cached=400))
    await call_gemini(build, settings(), limit_seconds=5)
    row, = attempts(ledger)
    assert row["billing"] == "measured"
    assert row["cost_usd"] == pytest.approx((600 * 1.5 + 400 * 0.075 + 200 * 7.5) / 1e6)


async def test_a_retry_and_the_other_model_have_their_own_rows(ledger: Path) -> None:
    build, asked = replies(ApiError(503), ApiError(503), answer())
    with cost_ledger.decision("action_step", "routine"):
        await call_gemini(build, settings(gemini_transient_retries=1), limit_seconds=8)
    rows = attempts(ledger)
    assert asked == [HYDROGEN, HYDROGEN, HELIUM] == [r["model"] for r in rows]
    assert [r["attempt"] for r in rows] == [1, 2, 3]
    assert [r["billing"] for r in rows] == ["not_billed", "not_billed", "measured"]
    assert len({r["decision_id"] for r in rows}) == 1
    assert rows[2]["backup"] is True


async def test_unknown_usage_is_never_free(ledger: Path) -> None:
    build, _ = replies(SimpleNamespace(text="{}", usage_metadata=None))
    await call_gemini(build, settings(), limit_seconds=5, size=RequestSize(4000))
    row, = attempts(ledger)
    assert row["billing"] == "unknown" and row["cost_usd"] is None
    assert row["possible_usd"] > 0 and cost_ledger.spent() == pytest.approx(row["possible_usd"])


async def test_a_cancelled_and_a_timed_out_request_may_be_charged(ledger: Path) -> None:
    async def slow(_model: str) -> Any:
        await asyncio.sleep(30)

    task = asyncio.ensure_future(call_gemini(slow, settings(), limit_seconds=20))
    await asyncio.sleep(0.05)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    with pytest.raises(GeminiCallError):
        await call_gemini(slow, settings(gemini_fallback_model=""), limit_seconds=1.01)
    rows = attempts(ledger)
    assert [r["result"] for r in rows] == ["cancelled", "timeout"]
    assert all(r["billing"] == "unknown" and r["possible_usd"] > 0 for r in rows)


async def test_nothing_private_is_written(ledger: Path) -> None:
    cost_ledger.bind(task_id="run_1", session_ref=cost_ledger.anonymous("session-of-lakshmi"),
                     goal="SECRET GOAL", prompt="SECRET PROMPT")
    build, _ = replies(ApiError(500), answer())
    await call_gemini(build, settings(), limit_seconds=5)
    cost_ledger.note_decision("valid", action="tap")
    cost_ledger.note_task("done", "model_done", model_calls=1, steps=2)
    text = ledger.read_text(encoding="utf-8")
    for private in ("SECRET", "lakshmi", "test-key-never-written"):
        assert private not in text
    assert {json.loads(line)["kind"] for line in text.splitlines()} == {
        "attempt", "decision", "task"}


async def test_the_limit_stops_the_request_before_it_is_sent(
    ledger: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "ai_cost_daily_limit_usd", 0.001)
    build, asked = replies(answer())
    with pytest.raises(GeminiCallError) as stopped:
        await call_gemini(build, settings(), limit_seconds=5, size=RequestSize(8000))
    assert stopped.value.reason == "cost_limit"
    assert asked == [] and not ledger.exists()


async def test_the_other_model_cannot_pass_the_limit_either(
    ledger: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    most = pricing.BUILT_IN.cost(HYDROGEN, input_tokens=500, output_tokens=100)
    monkeypatch.setattr(get_settings(), "ai_cost_daily_limit_usd", most * 1.5)
    silent = SimpleNamespace(text="", usage_metadata=None)
    build, _ = replies(silent)
    await call_gemini(build, settings(), limit_seconds=5, size=RequestSize(0, 0, 100))
    build, asked = replies(answer())
    with pytest.raises(GeminiCallError, match="cost_limit"):
        await call_gemini(build, settings(), limit_seconds=5, size=RequestSize(0, 0, 100))
    assert asked == []


async def test_requests_at_the_same_time_share_one_limit(
    ledger: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    size = RequestSize(0, 0, 100)
    most = pricing.BUILT_IN.cost(HYDROGEN, input_tokens=500, output_tokens=100)
    monkeypatch.setattr(get_settings(), "ai_cost_daily_limit_usd", most * 2.5)
    sent = 0

    async def build(_model: str) -> Any:
        nonlocal sent
        sent += 1
        await asyncio.sleep(0.05)
        return answer(500, 100, 0)

    done = await asyncio.gather(
        *(call_gemini(build, settings(), limit_seconds=5, size=size) for _ in range(6)),
        return_exceptions=True)
    assert sent == 2
    assert sum(isinstance(d, GeminiCallError) for d in done) == 4


async def test_todays_spending_survives_a_restart(ledger: Path) -> None:
    build, _ = replies(answer())
    await call_gemini(build, settings(), limit_seconds=5)
    before = cost_ledger.spent()
    cost_ledger.reset()
    assert before > 0 and cost_ledger.spent() == pytest.approx(before)


async def test_an_empty_account_is_not_asked_again(ledger: Path) -> None:
    build, asked = replies(ApiError(402), answer())
    for _ in range(3):
        with pytest.raises(GeminiCallError, match="payment_required"):
            await call_gemini(build, settings(), limit_seconds=5)
    assert asked == [HYDROGEN]


async def test_a_quota_error_waits_as_long_as_the_provider_asks(
    ledger: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [100.0]
    monkeypatch.setattr(gemini_retry, "_clock", lambda: now[0])
    build, asked = replies(ApiError(429, "7"), answer())
    for _ in range(2):
        with pytest.raises(GeminiCallError, match="rate_limited"):
            await call_gemini(build, settings(), limit_seconds=5)
    assert len(asked) == 1
    now[0] += 8
    await call_gemini(build, settings(), limit_seconds=5)
    assert len(asked) == 2


async def test_one_question_has_a_limit_of_attempts(ledger: Path) -> None:
    build, asked = replies(*[ApiError(503)] * 9)
    with pytest.raises(GeminiCallError):
        await call_gemini(build, settings(
            gemini_transient_retries=5, ai_max_provider_attempts_per_decision=2,
            gemini_retry_base_seconds=0.001), limit_seconds=8)
    assert len(asked) == 2


async def test_a_slow_main_model_is_not_doubled_without_hedging(ledger: Path) -> None:
    async def build(_model: str) -> Any:
        await asyncio.sleep(0.2)
        return answer()

    _, model = await call_gemini(build, settings(gemini_backup_after_seconds=0.01),
                                 limit_seconds=5)
    assert model == HYDROGEN and len(attempts(ledger)) == 1


def test_an_unknown_model_costs_as_much_as_the_dearest() -> None:
    rates = pricing.BUILT_IN
    assert not rates.knows("gemini-new")
    assert rates.cost("gemini-new", input_tokens=1000, output_tokens=10) == pytest.approx(
        rates.cost(HYDROGEN, input_tokens=1000, output_tokens=10))


def test_a_broken_price_file_falls_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps({"version": "v2", "models": {
        LITE: {"input": 1, "cached": 0.5, "output": 2}}}), encoding="utf-8")
    bad.write_text("{", encoding="utf-8")
    monkeypatch.setattr(get_settings(), "ai_pricing_path", str(good))
    assert pricing.current().cost(LITE, input_tokens=1_000_000) == 1
    monkeypatch.setattr(get_settings(), "ai_pricing_path", str(bad))
    assert pricing.current() is pricing.BUILT_IN
