"""Visual grounding and visual research orchestration.

ground():   policy -> provider configured -> image check -> dedupe cache -> budget -> Gemini
            -> strict analysis. Gemini is the primary target locator (D15): one named target, or
            named alternatives when ambiguous. Every answer echoes the observation id and the
            SHA-256 of the analysed image; the phone drops any other, then validates before drawing.
research(): text-only Google Search grounding; external context, never proof of the screen.

Logs carry ids, counts, statuses and reason codes only: never the image, task text, labels or
model text. Image bytes live only for the duration of the call.
"""

from __future__ import annotations

import hashlib
import time
from collections import OrderedDict
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import debug_trace
from app.core.config import Settings, get_settings
from app.core.latency import record_stage_latency
from app.core.logging import get_logger
from app.vision import budget, policy, redaction_verify
from app.vision.gemini import analyzer, prompts
from app.vision.gemini.client import GroundingProviderError, get_grounding_provider
from app.vision.gemini.schemas import (
    GroundRequest,
    GroundResponse,
    ResearchRequest,
    ResearchResponse,
    ResearchSource,
)

log = get_logger(__name__)

_CACHE_MAX = 256
_CACHEABLE = {"target_found", "target_not_found", "ambiguous", "unsafe_screen"}
_cache: OrderedDict[str, tuple[float, GroundResponse]] = OrderedDict()


def clear_cache() -> None:
    _cache.clear()


def cache_key(install_id: str, req: GroundRequest) -> str:
    # The observation is part of the key: a reply (and its coordinates) is only ever reused for
    # the same observation, e.g. a phone retry, never for a new screen observation.
    h = hashlib.sha256()
    for part in (
        install_id,
        req.observation_id,
        req.image_jpeg_base64,
        req.task,
        req.step_goal or "",
        req.language,
        "|".join(req.completed_steps),
        "|".join(f"{c.id}:{c.mark}" for c in req.candidates),
        req.success_criteria or "",
        req.last_instruction or "",
        req.last_target or "",
        "acted" if req.user_acted else "",
        prompts.PROMPT_VERSION,
    ):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _cache_get(key: str, ttl: float) -> GroundResponse | None:
    # ttl <= 0 disables the cache. Checked first: on a coarse clock (Windows, ~15 ms ticks) two
    # calls in one tick see zero elapsed time, and "0 > 0" would still return the old reply.
    if ttl <= 0:
        return None
    hit = _cache.get(key)
    if hit is None:
        return None
    stored_at, resp = hit
    if time.monotonic() - stored_at > ttl:
        _cache.pop(key, None)
        return None
    return resp


def _cache_put(key: str, resp: GroundResponse) -> None:
    _cache[key] = (time.monotonic(), resp)
    _cache.move_to_end(key)
    while len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)


def _attr(obj: Any, name: str) -> Any:
    """A field of a model or of its dumped dict (cached replies are re-built from dicts)."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def gemini_cost_micro_usd(input_tokens: int, output_tokens: int, settings: Settings) -> int:
    usd = (
        input_tokens * settings.gemini_price_input_per_m_usd
        + output_tokens * settings.gemini_price_output_per_m_usd
    ) / 1_000_000
    return round(usd * 1_000_000)


async def ground(
    db: AsyncSession, install_id: str, session_id: str, req: GroundRequest
) -> GroundResponse:
    settings = get_settings()
    started = time.perf_counter()
    image_sha: str | None = None

    def done(status: str, reason: str, **fields: Any) -> GroundResponse:
        ms = (time.perf_counter() - started) * 1000
        record_stage_latency(
            "vision_ground", ms, session_id=session_id, outcome=f"{status}:{reason}"
        )
        if status == "analysis_failed":
            fields.setdefault("progress", "RECOVERABLE_ERROR")
        target = fields.get("target")
        state = fields.get("state_assessment")
        # Privacy-safe diagnostics: ids, sizes, hashes, labels and numbers only. Never image
        # bytes, never screen text beyond the model's short target name.
        log.info(
            "vision_ground",
            install_id=install_id,
            observation_id=req.observation_id,
            task_key=req.task_key,
            status=status,
            reason=reason,
            candidates=len(req.candidates),
            provider=fields.get("provider"),
            model=fields.get("model"),
            prompt_version=prompts.PROMPT_VERSION,
            image_attached=image_sha is not None,
            image_px=f"{req.image_width}x{req.image_height}",
            image_sha256=image_sha[:16] if image_sha else None,
            outcome=fields.get("outcome"),
            progress=fields.get("progress"),
            next_action=fields.get("next_action"),
            target_name=_attr(target, "name"),
            target_confidence=_attr(target, "confidence"),
            observed_state=_attr(state, "observed_state"),
            user_acted=req.user_acted,
            cached=bool(fields.get("cached")),
            ms=round(ms, 1),
        )
        return GroundResponse(
            status=status,  # type: ignore[arg-type]
            reason=reason,
            observation_id=req.observation_id,
            image_width=req.image_width,
            image_height=req.image_height,
            image_sha256=image_sha,
            latency_ms=round(ms, 1),
            fallback_allowed=settings.vision_groq_fallback_enabled,
            prompt_version=prompts.PROMPT_VERSION,
            **fields,
        )

    refusal = await policy.request_refusal(db, install_id, req, settings)
    if refusal is not None:
        return done("refused", refusal)
    if await policy.consent_outdated(db, install_id, settings.vision_ground_min_disclosure_version):
        return done("refused", "consent_outdated")
    provider = get_grounding_provider()
    if provider is None:
        return done("analysis_failed", "provider_not_configured")
    image = policy.check_image(req.image_jpeg_base64, req.image_width, req.image_height, settings)
    if image.refusal is not None or image.jpeg is None:
        return done("refused", image.refusal or "image_invalid")
    binding = redaction_verify.binding_refusal(
        image.jpeg, req.redaction, req.image_width, req.image_height, settings
    )
    if binding is not None:
        return done("refused", binding)
    image_sha = hashlib.sha256(image.jpeg).hexdigest()

    key = cache_key(install_id, req)
    cached = _cache_get(key, settings.vision_ground_cache_seconds)
    if cached is not None:
        reuse = cached.model_dump(exclude={"observation_id", "latency_ms", "cached", "status"})
        reuse.pop("reason", None)
        reuse.pop("image_width", None)
        reuse.pop("image_height", None)
        reuse.pop("image_sha256", None)
        reuse.pop("fallback_allowed", None)
        reuse.pop("prompt_version", None)
        return done(cached.status, cached.reason, cached=True, **reuse)

    try:
        day = await budget.reserve(db, install_id, req.task_key, settings)
    except budget.BudgetExceededError as exc:
        return done("refused", f"budget_exhausted_{exc.scope}")

    jpeg = image.jpeg
    try:
        prompt = prompts.ground_prompt(req)
        debug_trace.record(
            "gemini_vision_input",
            image=jpeg,
            prompt=prompt,
            prompt_version=prompts.PROMPT_VERSION,
            observation_id=req.observation_id,
            image_sha256=image_sha,
            image_px=[req.image_width, req.image_height],
            regions=req.redaction.regions,
        )
        reply = await provider.ground(prompt, jpeg)
        debug_trace.record("gemini_vision_reply", raw=reply.text, model=reply.model)
    except GroundingProviderError as exc:
        await budget.record_outcome(
            db,
            install_id,
            req.task_key,
            day,
            settings,
            failed=True,
            input_tokens=0,
            output_tokens=0,
            cost_micro_usd=0,
        )
        return done("analysis_failed", exc.reason)
    finally:
        del jpeg

    cost = await budget.record_outcome(
        db,
        install_id,
        req.task_key,
        day,
        settings,
        failed=False,
        input_tokens=reply.input_tokens,
        output_tokens=reply.output_tokens,
        cost_micro_usd=gemini_cost_micro_usd(reply.input_tokens, reply.output_tokens, settings),
    )
    log.info(
        "vision_ground_usage",
        install_id=install_id,
        provider=provider.name,
        model=reply.model,
        input_tokens=reply.input_tokens,
        output_tokens=reply.output_tokens,
        est_cost_micro_usd=cost,
    )
    result = analyzer.analyze(
        reply.text,
        submitted_ids={c.id for c in req.candidates},
        image_width=req.image_width,
        image_height=req.image_height,
        min_confidence=settings.vision_ground_min_confidence,
        min_state_confidence=settings.vision_state_min_confidence,
    )
    resp = done(
        result.status,
        result.reason,
        screen_summary=result.screen_summary,
        target=result.target,
        alternatives=result.alternatives,
        instruction=result.instruction,
        expected_next_state=result.expected_next_state,
        task_complete=result.task_complete,
        needs_research=result.needs_research,
        understood_goal=result.understood_goal,
        desired_state=result.desired_state,
        next_action=result.next_action,
        state_assessment=result.state_assessment,
        outcome=result.outcome,
        requires_user_action=result.requires_user_action,
        state_target=result.state_target,
        progress=result.progress,
        goal_evidence=result.goal_evidence,
        model=reply.model,
        provider=provider.name,
    )
    if resp.status in _CACHEABLE:
        _cache_put(key, resp)
    return resp


def _clean_sources(raw: list[tuple[str, str]]) -> list[ResearchSource]:
    out: list[ResearchSource] = []
    for title, uri in raw:
        if not uri.startswith(("https://", "http://")) or len(uri) > 500:
            continue
        out.append(ResearchSource(title=analyzer.clean_text(title, 200) or uri[:200], uri=uri))
        if len(out) == 5:
            break
    return out


async def research(
    db: AsyncSession, install_id: str, session_id: str, req: ResearchRequest
) -> ResearchResponse:
    settings = get_settings()
    started = time.perf_counter()

    def done(status: str, reason: str, **fields: Any) -> ResearchResponse:
        ms = (time.perf_counter() - started) * 1000
        record_stage_latency(
            "vision_research", ms, session_id=session_id, outcome=f"{status}:{reason}"
        )
        log.info(
            "vision_research", install_id=install_id, status=status, reason=reason, ms=round(ms, 1)
        )
        return ResearchResponse(status=status, reason=reason, latency_ms=round(ms, 1), **fields)  # type: ignore[arg-type]

    if not settings.gemini_search_enabled:
        return done("unavailable", "search_disabled")
    if not settings.vision_cloud_enabled:
        return done("refused", "cloud_vision_disabled")
    if not await policy.consent_granted(db, install_id):
        return done("refused", "consent_required")
    if await policy.consent_outdated(db, install_id, settings.vision_ground_min_disclosure_version):
        return done("refused", "consent_outdated")
    provider = get_grounding_provider()
    if provider is None:
        return done("unavailable", "provider_not_configured")
    try:
        day = await budget.reserve(db, install_id, req.task_key, settings)
    except budget.BudgetExceededError as exc:
        return done("refused", f"budget_exhausted_{exc.scope}")
    try:
        reply = await provider.research(prompts.research_prompt(req))
    except GroundingProviderError as exc:
        await budget.record_outcome(
            db,
            install_id,
            req.task_key,
            day,
            settings,
            failed=True,
            input_tokens=0,
            output_tokens=0,
            cost_micro_usd=0,
        )
        return done("failed", exc.reason)
    await budget.record_outcome(
        db,
        install_id,
        req.task_key,
        day,
        settings,
        failed=False,
        input_tokens=reply.input_tokens,
        output_tokens=reply.output_tokens,
        cost_micro_usd=gemini_cost_micro_usd(reply.input_tokens, reply.output_tokens, settings),
    )
    sources = _clean_sources(reply.sources)
    hint = analyzer.clean_text(reply.text, 300)
    if not sources or hint is None:
        # No unsourced claims: a hint without a citable source is dropped.
        return done("failed", "no_sources", model=reply.model)
    return done(
        "ok",
        "grounded",
        hint=hint,
        sources=sources,
        search_queries=[q[:120] for q in reply.queries[:5]],
        model=reply.model,
    )
