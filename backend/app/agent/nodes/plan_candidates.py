"""Collects every known plan that might fit a request, with its score."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.agent.intent_fidelity import extract_direction, is_candidate_compatible
from app.agent.plan_choice import PlanCandidate, PlanSource, is_exact, meaning_words, merge
from app.agent.state import SessionState
from app.core.logging import get_logger
from app.db.database import get_session_factory
from app.nav.importer import recipe_meta
from app.nav.langs import all_descriptions
from app.nav.memory import search_task_memory
from app.nav.search import (
    DestinationSearchResult,
    _lexical_score,
    canonical_oem_candidates,
    normalize_search_lang,
    search_destinations,
)
from app.recipes.loader import load_all_recipes

log = get_logger(__name__)

_SEARCH_DEPTH = 40


@dataclass(frozen=True)
class PlanRequest:
    said: str  # the user's own words
    goal: str  # the understood goal, in English
    queries: tuple[str, ...]
    app_package: str | None
    app_words: frozenset[str]

    def fits(self, goal: str, package: str, plan_id: str) -> bool:
        return is_candidate_compatible(
            transcript=self.said,
            goal=self.goal,
            candidate_goal=goal,
            candidate_package=package,
            recipe_id=plan_id,
        )

    def exact(self, phrases: Iterable[str]) -> bool:
        return is_exact(self.said or self.goal, phrases, self.app_words)


def plan_request(state: SessionState, said: str, goal: str, app_package: str | None) -> PlanRequest:
    # The app is already fixed by [app_package], so naming it adds nothing to compare.
    named = f"{state.app or ''} settings"
    return PlanRequest(
        said=said,
        goal=goal,
        queries=tuple(q for q in dict.fromkeys([goal, said]) if q),
        app_package=app_package,
        app_words=meaning_words(named) if app_package else frozenset(),
    )


def _title(breadcrumb: str, phrases: Sequence[str]) -> str:
    return f"{breadcrumb} ({phrases[0]})" if phrases else breadcrumb


def _recipes(req: PlanRequest) -> list[PlanCandidate]:
    out = []
    for recipe_id, recipe in load_all_recipes().items():
        package = str(recipe.get("app_package") or "")
        if req.app_package and package != req.app_package:
            continue
        meta = recipe_meta(recipe_id)
        breadcrumb = str(meta.get("breadcrumb") or recipe.get("goal") or recipe_id)
        described: dict[str, list[str]] = meta.get("descriptions") or {}
        phrases = [
            *(p for group in described.values() for p in group),
            *(str(k) for k in recipe.get("intent_keywords", [])),
        ]
        if not req.fits(breadcrumb, package, recipe_id):
            continue
        score = max((_lexical_score(q, phrases, breadcrumb) for q in req.queries), default=0.0)
        if score <= 0.0:
            continue
        out.append(
            PlanCandidate(
                plan_id=str(meta.get("destination_id") or recipe_id),
                title=_title(breadcrumb, described.get("en", [])),
                score=score,
                exact=req.exact(phrases),
                sources=(PlanSource("recipe", recipe),),
            )
        )
    return out


def _for_this_phone(
    hits: list[DestinationSearchResult], oem: str | None
) -> list[DestinationSearchResult]:
    """Hint routes for other makes are dropped: their menus are named differently."""
    makes = {*canonical_oem_candidates(oem), "generic"}
    return [
        h
        for h in hits
        if h.destination.status != "seed"
        or not oem
        or makes & set((h.destination.app.oem or "generic").split("|"))
    ]


def _destination(
    req: PlanRequest, hit: DestinationSearchResult, query: str, ids: frozenset[str]
) -> PlanCandidate | None:
    dest = hit.destination
    seed = dest.status == "seed" or dest.source.value == "web_seed"
    if not seed and not req.fits(dest.breadcrumb, dest.app.package, dest.id):
        return None
    phrases = [dest.breadcrumb.split(" > ")[-1], *all_descriptions(dest.descriptions)]
    return PlanCandidate(
        plan_id=dest.id,
        title=_title(dest.breadcrumb, dest.descriptions.en),
        score=hit.score,
        exact=req.exact(phrases),
        sources=(PlanSource("seed" if seed else "nav_kb", ids, query),),
    )


async def _stored(state: SessionState, req: PlanRequest) -> list[PlanCandidate]:
    out: list[PlanCandidate] = []
    async with get_session_factory()() as db:
        for query in req.queries:
            memory = await search_task_memory(
                db,
                query=query,
                app_package=req.app_package,
                language=state.prefs.language,
                oem=state.oem,
                app_version=state.app_version,
                install_id=state.install_id or None,
            )
            out.extend(
                PlanCandidate(
                    plan_id=m.task.task_id,
                    title=m.task.goal,
                    score=m.score,
                    exact=req.exact([m.task.goal]),
                    sources=(PlanSource("task_memory", m, query),),
                )
                for m in memory
                if req.fits(m.task.goal, m.task.package, m.task.task_id)
            )
            hits = _for_this_phone(
                await search_destinations(
                    db,
                    query,
                    app_package=req.app_package,
                    language=normalize_search_lang(state.prefs.language, query),
                    top_k=_SEARCH_DEPTH,
                    include_seed=True,
                ),
                state.oem,
            )
            # The same screen crawled on several makes is one plan; the planner picks the make.
            groups: dict[tuple[str, str], list[DestinationSearchResult]] = {}
            for hit in hits:
                key = (hit.destination.status, hit.destination.breadcrumb.lower())
                groups.setdefault(key, []).append(hit)
            for same in groups.values():
                ids = frozenset(h.destination.id for h in same)
                best = max(same, key=lambda h: h.score)
                cand = _destination(req, best, query, ids)
                if cand is not None:
                    out.append(cand)
    return out


async def rank_known_plans(
    state: SessionState, req: PlanRequest, shortcut: PlanCandidate | None
) -> list[PlanCandidate]:
    """Every known plan that shares something with the request, best first."""
    if not req.queries:
        return []
    recipes = _recipes(req)
    stored: list[PlanCandidate] = []
    try:
        stored = await _stored(state, req)
    except Exception as exc:  # the local recipes still work without the database
        log.warning("plan_search_failed", error=type(exc).__name__)
    shortcuts = [shortcut] if shortcut is not None else []
    # "Turn on Wi-Fi" needs the real switch, which the local recipe names in every language.
    toggles = any(extract_direction(q) in ("on", "off") for q in req.queries)
    ordered = [*recipes, *stored] if toggles else [*shortcuts, *stored, *recipes]
    return merge(ordered)


def seed_id(source: PlanSource) -> str:
    ids: frozenset[str] = source.ref
    return min(ids)
