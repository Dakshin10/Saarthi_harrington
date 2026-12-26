"""Gemini as the primary text provider (LLM_PROVIDER=gemini): no network, fake SDK client."""
from __future__ import annotations

from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core import config as app_config
from app.core.config import Settings, get_settings
from app.llm import factory
from app.llm.gemini import GeminiLLMClient
from app.llm.groq import GroqLLMClient


@pytest.fixture(autouse=True)
def _fresh_settings() -> Iterator[None]:
    old = app_config._settings
    app_config._settings = None
    factory.set_llm_client(None)
    yield
    app_config._settings = old
    factory.set_llm_client(None)


def _settings(**kw: Any) -> Settings:
    base: dict[str, Any] = {
        "llm_provider": "gemini",
        "gemini_api_key": "test-gemini-key",
        "saarthi_mock": False,
    }
    base.update(kw)
    return get_settings().model_copy(update=base)


def _Err(code: int) -> Exception:
    from google.genai import errors

    cls = errors.ClientError if code < 500 else errors.ServerError
    return cls(code, {"error": {"code": code, "message": "x", "status": "X"}})


def _fake_sdk(*results: Any) -> MagicMock:
    sdk = MagicMock()
    sdk.aio.models.generate_content = AsyncMock(side_effect=list(results))
    sdk.aio.models.get = AsyncMock(return_value=SimpleNamespace(name="m"))
    return sdk


def _resp(text: str) -> SimpleNamespace:
    usage = SimpleNamespace(prompt_token_count=11, candidates_token_count=7)
    return SimpleNamespace(text=text, usage_metadata=usage)


SCHEMA = {"type": "object", "properties": {"app": {"type": "string"}}, "required": ["app"]}


@pytest.mark.parametrize("code", [401, 402, 403, 429])
async def test_no_schema_or_premium_retry_on_account_errors(code: int) -> None:
    sdk = _fake_sdk(_Err(code))
    client = GeminiLLMClient(_settings(gemini_model="main", gemini_navigation_model="lite",
                                      gemini_use_enterprise=False, action_step_model=""), sdk)
    assert await client.structured("go", SCHEMA, schema_name="action_navigation") is None
    assert sdk.aio.models.generate_content.await_count == 1


@pytest.mark.parametrize("first_error", [503, 404, 400])
async def test_navigation_falls_back_once_and_counts_attempts(first_error: int) -> None:
    from app.llm.groq import get_turn_usage, reset_turn_usage

    reset_turn_usage()
    sdk = _fake_sdk(_Err(first_error), _resp('{"app":"Search"}'))
    client = GeminiLLMClient(_settings(gemini_model="main", gemini_navigation_model="lite",
                                      gemini_use_enterprise=False, action_step_model=""), sdk)
    assert await client.structured("go", SCHEMA, schema_name="action_navigation") == {
        "app": "Search",
    }
    assert [c.kwargs["model"] for c in sdk.aio.models.generate_content.await_args_list] == [
        "lite", "main",
    ]
    usage = get_turn_usage()
    assert usage["gemini.lite.attempts"] == usage["gemini.main.attempts"] == 1
    assert usage["gemini.main.input_tokens"] == 11
    assert usage["gemini.main.output_tokens"] == 7
    assert "gemini.lite.input_tokens" not in usage


@pytest.mark.parametrize(("schema", "lite", "pin", "expected"), [
    ("action_navigation", "lite", "", "lite"),
    ("action_navigation", "", "", "main"),
    ("action_navigation", "lite", "main", "main"),
    ("action_decision", "lite", "", "main"),
    ("action_understanding", "lite", "", "main"),
])
async def test_navigation_is_scoped(schema: str, lite: str, pin: str, expected: str) -> None:
    sdk = _fake_sdk(_resp('{"app":"Search"}'))
    client = GeminiLLMClient(_settings(gemini_model="main", gemini_navigation_model=lite,
                                      gemini_use_enterprise=False, action_step_model=pin), sdk)
    await client.structured("go", SCHEMA, schema_name=schema)
    assert sdk.aio.models.generate_content.await_args.kwargs["model"] == expected
    assert sdk.aio.models.generate_content.await_count == 1


@pytest.mark.asyncio
async def test_structured_returns_parsed_json_and_uses_schema() -> None:
    sdk = _fake_sdk(_resp('{"app": "Settings"}'))
    client = GeminiLLMClient(settings=_settings(), client=sdk)
    out = await client.structured("turn on flashlight", SCHEMA)
    assert out == {"app": "Settings"}
    call = sdk.aio.models.generate_content.await_args
    assert call.kwargs["model"] == _settings().gemini_model
    assert call.kwargs["config"].response_json_schema == SCHEMA


@pytest.mark.asyncio
async def test_bad_request_retries_once_with_schema_in_prompt() -> None:
    sdk = _fake_sdk(_Err(400), _resp('{"app": "WhatsApp"}'))
    client = GeminiLLMClient(settings=_settings(), client=sdk)
    out = await client.structured("message amma", SCHEMA)
    assert out == {"app": "WhatsApp"}
    assert sdk.aio.models.generate_content.await_count == 2
    second = sdk.aio.models.generate_content.await_args
    assert "JSON Schema" in second.kwargs["contents"]
    assert second.kwargs["config"].response_json_schema is None


@pytest.mark.asyncio
async def test_failure_returns_none_and_never_calls_groq(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []

    async def _no_groq(*a: Any, **k: Any) -> None:
        called.append("groq")

    monkeypatch.setattr(GroqLLMClient, "structured", _no_groq)
    monkeypatch.setattr(GroqLLMClient, "text", _no_groq)
    sdk = _fake_sdk(_Err(503))
    client = GeminiLLMClient(settings=_settings(), client=sdk)
    assert await client.structured("x", SCHEMA) is None
    assert called == []
    assert client.failures == 1


@pytest.mark.asyncio
async def test_malformed_json_is_none_not_a_guess() -> None:
    sdk = _fake_sdk(_resp("sure! the app is Settings"))
    client = GeminiLLMClient(settings=_settings(), client=sdk)
    assert await client.structured("x", SCHEMA) is None


@pytest.mark.asyncio
async def test_missing_key_makes_no_call() -> None:
    sdk = _fake_sdk(_resp("{}"))
    client = GeminiLLMClient(settings=_settings(gemini_api_key=""), client=sdk)
    assert await client.structured("x", SCHEMA) is None
    assert await client.text("x") == ""
    assert sdk.aio.models.generate_content.await_count == 0
    assert client.health_state().status == "missing_key"


@pytest.mark.asyncio
async def test_timeout_floor_is_applied() -> None:
    s = _settings(gemini_text_min_timeout_seconds=8.0)
    client = GeminiLLMClient(settings=s, client=_fake_sdk())
    assert client._timeout(2.5) == 8.0
    assert client._timeout(12.0) == 12.0


@pytest.mark.asyncio
async def test_vision_is_not_offered_on_the_text_client() -> None:
    client = GeminiLLMClient(settings=_settings(), client=_fake_sdk())
    assert await client.vision("p", b"\xff\xd8\xff", {}) is None


def test_factory_picks_provider_without_substitution(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("SAARTHI_MOCK", "false")
    app_config._settings = None
    assert factory.llm_provider() == "gemini"
    assert isinstance(factory.get_llm_client(), GeminiLLMClient)
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    app_config._settings = None
    assert factory.llm_provider() == "groq"
    assert isinstance(factory.get_llm_client(), GroqLLMClient)


def test_llm_configured_is_provider_aware() -> None:
    assert factory.llm_configured(_settings()) is True
    assert factory.llm_configured(_settings(gemini_api_key="")) is False
    groq = _settings(llm_provider="groq", groq_api_key="dev-placeholder")
    assert factory.llm_configured(groq) is False
