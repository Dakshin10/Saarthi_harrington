"""Process-wide factory for the active LLMClient.

`LLM_PROVIDER` picks the provider for every text reasoning call: "gemini" (default), "groq", or
"ollama" (experiment: a local model that only picks items, app/llm/pick_model.py).
There is no automatic substitution between them: with "gemini", Groq is never called.
"""
from __future__ import annotations

from typing import Any

from app.core.config import Settings, get_settings
from app.llm.client import LLMClient
from app.llm.gemini import GeminiLLMClient
from app.llm.groq import GroqLLMClient, has_usable_groq_key
from app.llm.ollama import OllamaLLMClient
from app.llm.sico import SicoLLMClient
from app.llm.stub import StubGroqClient

_override_client: LLMClient | None = None
_cached_client: LLMClient | None = None
_cached_key: tuple[Any, ...] | None = None


def set_llm_client(client: LLMClient | None) -> None:
    """Override the process-wide LLMClient (for tests or alternate providers)."""
    global _override_client
    _override_client = client


def llm_provider(settings: Settings | None = None) -> str:
    """"gemini", "ollama", "sico" or "groq" (anything else counts as groq). "stub" under SAARTHI_MOCK."""
    s = settings or get_settings()
    if s.saarthi_mock:
        return "stub"
    name = s.llm_provider.strip().lower()
    return name if name in ("gemini", "ollama", "sico") else "groq"


def llm_configured(settings: Settings | None = None) -> bool:
    """True when the active provider has credentials (placeholders do not count)."""
    s = settings or get_settings()
    provider = llm_provider(s)
    if provider == "stub":
        return True
    if provider == "ollama":  # no key: an address and a model are all it needs
        return bool(s.ollama_base_url.strip() and s.ollama_model.strip())
    if provider == "sico":
        return bool(s.sico_base_url.strip())
    if provider == "gemini":
        if s.gemini_use_enterprise:
            return bool(s.gemini_api_key or s.gemini_project)
        return bool(s.gemini_api_key.strip())
    return has_usable_groq_key(s.groq_api_key) and s.groq_api_key not in (
        "ci-placeholder",
        "dev-placeholder",
    )


def get_llm_client() -> LLMClient:
    """Return the active LLMClient instance configured from application settings."""
    global _cached_client, _cached_key
    if _override_client is not None:
        return _override_client

    settings = get_settings()
    provider = llm_provider(settings)
    key = (
        provider,
        settings.groq_api_key,
        settings.groq_base_url,
        settings.llm_fast_model,
        settings.llm_reasoning_model,
        settings.llm_vision_model,
        settings.gemini_api_key,
        settings.gemini_model,
        settings.ollama_base_url,
        settings.ollama_model,
        settings.sico_base_url,
    )
    if _cached_client is None or _cached_key != key:
        if provider == "stub":
            _cached_client = StubGroqClient()
        elif provider == "gemini":
            _cached_client = GeminiLLMClient()
        elif provider == "ollama":
            _cached_client = OllamaLLMClient()
        elif provider == "sico":
            _cached_client = SicoLLMClient()
        else:
            _cached_client = GroqLLMClient()
        _cached_key = key
    return _cached_client
