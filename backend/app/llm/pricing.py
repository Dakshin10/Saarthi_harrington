"""What a Gemini call costs. Rates are USD per 1M tokens of the standard paid tier.

Output rates already include thinking tokens. `AI_PRICING_PATH` may name a JSON file of the same
shape ({"version": ..., "models": {id: {"input": .., "cached": .., "output": ..}}}) to change
rates without a code change. The version is written beside every cost, so old rows stay readable.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)

_PER = 1_000_000


@dataclass(frozen=True)
class Rate:
    input: float
    cached: float
    output: float


@dataclass(frozen=True)
class Pricing:
    version: str
    models: dict[str, Rate]

    def knows(self, model: str) -> bool:
        return model in self.models

    def rate(self, model: str) -> Rate:
        """An unknown model is priced like the dearest known one, never as free."""
        known = self.models.get(model)
        if known is not None:
            return known
        rates = self.models.values()
        return Rate(max(r.input for r in rates), max(r.input for r in rates),
                    max(r.output for r in rates))

    def cost(self, model: str, *, input_tokens: int, cached_tokens: int = 0,
             output_tokens: int = 0, thinking_tokens: int = 0) -> float:
        """[input_tokens] includes the cached ones, as the API reports them."""
        rate = self.rate(model)
        cached = min(cached_tokens, input_tokens)
        return ((input_tokens - cached) * rate.input + cached * rate.cached
                + (output_tokens + thinking_tokens) * rate.output) / _PER


# Read on 2026-12-26 from the official pricing page (standard tier, text).
BUILT_IN = Pricing("google-standard-2026-12-26", {
    "gemini-3.1-flash-lite": Rate(0.25, 0.025, 1.50),
    "gemini-3.5-flash-lite": Rate(0.30, 0.03, 2.50),
    "gemini-4-hydrogen": Rate(1.50, 0.075, 7.50),
    "gemini-helium": Rate(1.50, 0.075, 7.50),
})


@lru_cache(maxsize=4)
def _load(path: str) -> Pricing:
    if not path:
        return BUILT_IN
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        models = {str(name): Rate(float(r["input"]), float(r["cached"]), float(r["output"]))
                  for name, r in raw["models"].items()}
        if not models:
            raise ValueError("no models")
        return Pricing(str(raw["version"]), models)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        log.warning("ai_pricing_file_unusable", error=type(exc).__name__)
        return BUILT_IN


def current() -> Pricing:
    return _load(get_settings().ai_pricing_path.strip())
