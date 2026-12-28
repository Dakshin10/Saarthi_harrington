"""With `LLM_PROVIDER=ollama` or `sico` nothing may leave this computer for a cloud model.

Every place that builds a Gemini or Groq client asks here first. It raises, so a forgotten path is
seen at once instead of quietly answering with another model.
"""
from __future__ import annotations

from app.core.config import get_settings


class CloudModelForbiddenError(RuntimeError):
    """A cloud model was asked for although the local model is the only one allowed."""


def local_only() -> bool:
    return get_settings().llm_provider.strip().lower() in ("ollama", "sico")


def forbid_cloud_model(name: str) -> None:
    if local_only():
        provider = get_settings().llm_provider
        raise CloudModelForbiddenError(f"{name} is switched off: LLM_PROVIDER is {provider}")
