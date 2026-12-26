"""A new setup never uses Groq: neither the code's defaults nor the example file ask for it."""
from __future__ import annotations

from pathlib import Path

from app.core.config import Settings

EXAMPLE = Path(__file__).resolve().parents[3] / ".env.example"


def test_the_code_defaults_to_gemini_only() -> None:
    assert Settings.model_fields["llm_provider"].default == "gemini"
    assert Settings.model_fields["vision_groq_fallback_enabled"].default is False


def test_the_example_file_asks_for_gemini_only() -> None:
    lines = EXAMPLE.read_text(encoding="utf-8").splitlines()
    assert "LLM_PROVIDER=gemini" in lines
    assert "VISION_GROQ_FALLBACK_ENABLED=false" in lines
