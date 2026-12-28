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


def forbid_cloud_model(name: str, purpose: str = "") -> None:
    """[purpose] "route" is the one exception, and only when `SICO_PLANNER=gemini` asks for it:
    the usual way through an app, from the words of the request (app/agent/route_hint.py)."""
    s = get_settings()
    provider = s.llm_provider.strip().lower()
    if purpose == "route" and provider == "sico" and s.sico_planner == "gemini":
        return
    if local_only():
        provider = get_settings().llm_provider
        raise CloudModelForbiddenError(f"{name} is switched off: LLM_PROVIDER is {provider}")
