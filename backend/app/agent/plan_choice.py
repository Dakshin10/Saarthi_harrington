"""Choosing a known plan for a request: an exact match, or Gemini's pick by title, or none.

A search score only says that words overlap. "Change the screen timeout" shares "change" and
"screen" with the text size plan, and used to get it. So a plan is taken without asking only when
the request says the same thing as one of the plan's own phrases. Otherwise the model sees the
user's own words and the best few titles, and may answer "none".
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import get_llm_client

log = get_logger(__name__)

MAX_OFFERED = 5
_NONE = "none"

PlanKind = Literal["recipe", "device_shortcut", "task_memory", "nav_kb", "seed"]

# Politeness and grammar only. Words that change the meaning ("on", "off", "phone") stay.
_FILLER = frozenset(
    (  # noqa: SIM905 - a word list reads better as text
        "a an the my me i to in for of please kindly help can could would you want need like how "
        "do does with it is "
        # "do" / "please do" in the other languages, native and Roman script
        "பண்ணு பண்ணுங்க செய் செய்யவும் करो करें कीजिए ಮಾಡಿ ಮಾಡು చేయి చేయండి ചെയ്യുക ചെയ്യൂ "
        "pannu pannunga pannanum karo karna maadi cheyyi cheyyandi cheyyuka"
    ).split()
)
_LETTER = r"[\w\u0900-\u0D7F]"  # \w alone misses Indic vowel signs


@dataclass(frozen=True)
class PlanSource:
    """One place the plan can be built from. [ref] is a recipe, memory hit, plan or id set."""

    kind: PlanKind
    ref: Any
    query: str = ""


@dataclass(frozen=True)
class PlanCandidate:
    plan_id: str
    title: str
    score: float
    exact: bool
    sources: tuple[PlanSource, ...]

    @property
    def verified(self) -> bool:
        return self.sources[0].kind != "seed"


def meaning_words(text: str, app_words: frozenset[str] = frozenset()) -> frozenset[str]:
    """The words that carry the request. "Wi-Fi" and "wifi" are one word."""
    joined = re.sub(rf"(?<={_LETTER})[-\u2010-\u2015](?={_LETTER})", "", text.lower())
    tokens = re.findall(rf"{_LETTER}+", joined)
    return frozenset(t for t in tokens if t) - _FILLER - app_words


def is_exact(request: str, phrases: Iterable[str], app_words: frozenset[str]) -> bool:
    wanted = meaning_words(request, app_words)
    return bool(wanted) and any(meaning_words(p, app_words) == wanted for p in phrases)


def merge(candidates: Iterable[PlanCandidate]) -> list[PlanCandidate]:
    """One entry per plan, best first. The first source listed for a plan is tried first."""
    by_id: dict[str, PlanCandidate] = {}
    for cand in candidates:
        seen = by_id.get(cand.plan_id)
        by_id[cand.plan_id] = (
            cand
            if seen is None
            else replace(
                seen,
                score=max(seen.score, cand.score),
                exact=seen.exact or cand.exact,
                sources=(*seen.sources, *cand.sources),
            )
        )
    return sorted(
        by_id.values(), key=lambda c: (c.exact, c.exact and c.verified, c.score), reverse=True
    )


def build_choice_prompt(request: str, offered: Sequence[PlanCandidate]) -> str:
    titles = "\n".join(f"{i}. {c.title}" for i, c in enumerate(offered, 1))
    return (
        f"The phone user said (any language): {request}\n\n"
        f"Guides we have:\n{titles}\n\n"
        "Which ONE guide does exactly what the user asked for? Answer with its number. A guide "
        "about a different setting is wrong even when it shares words, sits on the same screen, "
        "or is the closest one listed. If no guide does exactly that, answer 'none'. If two "
        "guides do the same thing, answer the lower number."
    )


async def call_choice(prompt: str, offered: Sequence[PlanCandidate]) -> str | None:
    """The model's raw answer: a number as text, "none", or None when no reply came."""
    schema = {
        "type": "object",
        "properties": {
            "choice": {
                "type": "string",
                "enum": [*(str(i) for i in range(1, len(offered) + 1)), _NONE],
            }
        },
        "required": ["choice"],
        "additionalProperties": False,
    }
    raw = await get_llm_client().structured(
        prompt,
        schema,
        tier="fast",
        reasoning_effort="low",
        timeout_seconds=get_settings().llm_intent_timeout_seconds,
        schema_name="plan_choice",
    )
    return str(raw["choice"]) if raw and "choice" in raw else None


async def choose_plan(
    request: str, ranked: Sequence[PlanCandidate]
) -> tuple[PlanCandidate | None, int]:
    """The plan to use, and how many model calls it took. None means: use the normal planner."""
    offered = list(ranked[:MAX_OFFERED])
    if not offered:
        return None, 0
    top = [{"id": c.plan_id, "score": round(c.score, 3), "exact": c.exact} for c in offered]
    if offered[0].exact:
        log.info("plan_choice", how="exact", chosen=offered[0].plan_id, top=top)
        return offered[0], 0
    how = "model"
    answer: str | None = None
    try:
        answer = await call_choice(build_choice_prompt(request, offered), offered)
    except Exception as exc:  # a failed call must not bring the weak match back
        how = f"failed:{type(exc).__name__}"
    picked = (answer or "").strip()
    index = int(picked) if picked.isascii() and picked.isdigit() else 0
    chosen = offered[index - 1] if 1 <= index <= len(offered) else None
    if answer is None and how == "model":
        how = "no_reply"
    log.info("plan_choice", how=how, chosen=chosen.plan_id if chosen else _NONE, top=top)
    return chosen, 1
