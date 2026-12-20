"""Plan generation and intent-confirmation nodes (P6)."""
from __future__ import annotations

import asyncio
import re
import uuid
from typing import Any

from app.agent.contact_guides import contact_guide_plan, guide_goal, match_contact_guide
from app.agent.intent_fidelity import (
    extract_direction,
    is_candidate_compatible,
    resolve_literal_package,
    resolve_priority_override_package,
    strip_leading_correction,
)
from app.agent.nodes.grounded_plan import (
    build_grounded_confirm_chips,
    build_grounded_confirm_speech,
    fetch_grounded_high_level_plan,
)
from app.agent.nodes.intent_plan import IntentPlanOutcome, plan_intent_with_llm
from app.agent.prompts.system_v1 import SYSTEM_PROMPT_V1
from app.agent.prompts.teaching import synthesize_why_text
from app.agent.schemas import (
    AppVersionRange,
    AskDirective,
    AssistSpec,
    ConfirmIntentDirective,
    GuideStepDirective,
    Plan,
    PostconditionPackage,
    ProposeActionDirective,
    SpeakDirective,
    StepSpec,
    TargetSpec,
)
from app.agent.state import SessionState
from app.agent.understanding_policy import is_risky_action_text
from app.core.config import get_settings
from app.db.database import get_session_factory
from app.integrations.groq_client import GroqRateLimitedError, call_groq_structured
from app.nav.app_map import has_app_map, is_nav_chrome_label, plan_from_app_map
from app.nav.fallbacks import (
    get_quick_settings_tile_hints,
    get_seed_hints_for_live_agent,
    get_settings_search_fallback_hints,
)
from app.nav.memory import (
    SubtaskPlanOutcome,
    build_compact_graph_summary,
    plan_from_subtask_graph,
    search_task_memory,
    task_memory_to_plan,
)
from app.nav.planner import plan_from_nav_kb
from app.recipes.loader import find_recipe, upgrade_legacy_recipe

_SYSTEM_SETTING_KEYWORDS: tuple[str, ...] = (
    "bluetooth",
    "wi-fi",
    "wifi",
    "hotspot",
    "tether",
    "airplane",
    "flight mode",
    "brightness",
    "dark mode",
    "night light",
    "battery",
    "volume",
    "sound",
    "ringtone",
    "vibrate",
    "do not disturb",
    "dnd",
    "storage",
    "location",
    "gps",
    "accessibility",
    "talkback",
    "privacy",
    "security",
    "fingerprint",
    "screen lock",
    "mobile data",
    "sim",
    "date",
    "time zone",
    "language",
    "keyboard",
    "font size",
    "text size",
    "display size",
    "screen timeout",
    "sleep",
    "auto rotate",
    "rotation",
    "wallpaper",
    "theme",
    "data usage",
    "data saver",
    "roaming",
    "notification",
    "permissions",
    "app info",
    "clear cache",
    "default app",
    "developer options",
    "cast",
    "flashlight",
    "torch",
    "eye comfort",
    "blue light",
)

_IMPLICIT_APP_ALIASES: tuple[tuple[tuple[str, ...], list[str], str], ...] = (
    (
        (
            "selfie",
            "take a photo",
            "take photo",
            "take a picture",
            "take picture",
            "record video",
            "record a video",
        ),
        ["Camera"],
        "com.android.camera2",
    ),
    (
        ("gallery", "my photos", "view photos", "see photos"),
        ["Gallery", "Photos"],
        "com.google.android.apps.photos",
    ),
    (
        ("alarm", "timer", "stopwatch", "wake me up"),
        ["Clock"],
        "com.google.android.deskclock",
    ),
    (
        ("calculator", "calculate"),
        ["Calculator"],
        "com.google.android.calculator",
    ),
    (
        ("my files", "file manager", "downloads", "downloaded file"),
        ["My Files", "Files"],
        "com.google.android.apps.nbu.files",
    ),
    (
        ("contacts", "save a contact", "save contact", "add contact", "add a contact"),
        ["Contacts"],
        "com.google.android.contacts",
    ),
)


def _has_system_setting_keyword(text: str | None) -> bool:
    lower = (text or "").lower()
    if not lower:
        return False
    return any(
        re.search(rf"(^|[^a-z0-9]){re.escape(kw)}([^a-z0-9]|$)", lower)
        for kw in _SYSTEM_SETTING_KEYWORDS
    )


def _match_implicit_device_app(
    candidates: list[str],
    device_apps: list[dict[str, str]] | None,
) -> str | None:
    for triggers, preferred_labels, default_pkg in _IMPLICIT_APP_ALIASES:
        if any(
            re.search(rf"(^|[^a-z0-9]){re.escape(trig)}([^a-z0-9]|$)", cand)
            for cand in candidates
            for trig in triggers
        ):
            if device_apps:
                for pref in preferred_labels:
                    for item in device_apps:
                        lbl = str(item.get("label", "")).strip().lower()
                        pkg = str(item.get("package_name", "")).strip()
                        if lbl == pref.lower() and pkg:
                            return pkg
            return default_pkg
    return None


def _resolve_installed_package(
    app: str | None,
    transcript: str | None = None,
    device_apps: list[dict[str, str]] | None = None,
) -> str | None:
    """Resolve package from priority literal overrides, installed apps, aliases, or Settings."""
    priority = resolve_priority_override_package(app) or resolve_priority_override_package(
        transcript
    )
    if priority is not None:
        return priority
    candidates = [
        strip_leading_correction(c).lower()
        for c in (app, transcript)
        if c and c.strip()
    ]
    if device_apps and candidates:
        sorted_apps = sorted(
            device_apps,
            key=lambda item: len(str(item.get("label", ""))),
            reverse=True,
        )
        for app_item in sorted_apps:
            lbl = str(app_item.get("label", "")).strip().lower()
            pkg = str(
                app_item.get("package_name") or app_item.get("packageName") or ""
            ).strip()
            if len(lbl) < 2 or not pkg:
                continue
            pat = re.compile(rf"(^|[^\w]){re.escape(lbl)}([^\w]|$)")
            if any(cand == lbl or pat.search(cand) for cand in candidates):
                return pkg

    implicit = _match_implicit_device_app(candidates, device_apps)
    if implicit is not None:
        return implicit
    if app:
        known = _app_to_package(app)
        if known is not None:
            return known
    if transcript:
        known_from_text = _app_to_package(transcript)
        if known_from_text is not None:
            return known_from_text
    if any(_has_system_setting_keyword(c) for c in candidates):
        return "com.android.settings"
    return None


def _app_to_package(app: str | None) -> str | None:
    if not app:
        return None
    literal = resolve_literal_package(app)
    if literal is not None:
        return literal
    lower = app.lower()
    if "whatsapp business" in lower or "wa business" in lower:
        return "com.whatsapp.w4b"
    if "whatsapp" in lower or re.search(r"\bwa\b", lower):
        return "com.whatsapp"
    if "youtube music" in lower or "yt music" in lower:
        return "com.google.android.apps.youtube.music"
    if "instagram" in lower or re.search(r"\binsta\b", lower):
        return "com.instagram.android"
    if "threads" in lower:
        return "com.instagram.barcelona"
    if "spotify" in lower:
        return "com.spotify.music"
    if "telegram" in lower:
        return "org.telegram.messenger"
    if "flipkart" in lower:
        return "com.flipkart.android"
    if "amazon" in lower:
        return "in.amazon.mShop.android.shopping"
    if "swiggy" in lower:
        return "in.swiggy.android"
    if "zomato" in lower:
        return "com.application.zomato"
    if re.search(r"\buber\b", lower):
        return "com.ubercab"
    if "rapido" in lower:
        return "com.rapido.passenger"
    if "linkedin" in lower:
        return "com.linkedin.android"
    if "discord" in lower:
        return "com.discord"
    if "reddit" in lower:
        return "com.reddit.frontpage"
    if "notion" in lower:
        return "notion.id"
    if "twitter" in lower or lower.strip() == "x" or re.search(r"\bon x\b|\bin x\b", lower):
        return "com.twitter.android"
    if "setting" in lower:
        return "com.android.settings"
    if "chrome" in lower or "browser" in lower:
        return "com.android.chrome"
    if "youtube" in lower:
        return "com.google.android.youtube"
    if "gmail" in lower or "mail" in lower or "email" in lower:
        return "com.google.android.gm"
    if "map" in lower:
        return "com.google.android.apps.maps"
    if "camera" in lower or "selfie" in lower or "take a photo" in lower:
        return "com.android.camera2"
    if "photo" in lower or "gallery" in lower:
        return "com.google.android.apps.photos"
    if "phone" in lower or "dialer" in lower or "call" in lower:
        return "com.google.android.dialer"
    if re.search(r"\bsms\b", lower) or "messages app" in lower or lower.strip() == "messages":
        return "com.google.android.apps.messaging"
    if "clock" in lower or "alarm" in lower or "timer" in lower or "stopwatch" in lower:
        return "com.google.android.deskclock"
    if "calculator" in lower or "calculate" in lower:
        return "com.google.android.calculator"
    if "my files" in lower or "file manager" in lower:
        return "com.google.android.apps.nbu.files"
    if "contact" in lower:
        return "com.google.android.contacts"
    if "calendar" in lower:
        return "com.google.android.calendar"
    if "play store" in lower or "playstore" in lower:
        return "com.android.vending"
    return None


_DEVICE_SHORTCUT_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("app info", "clear cache", "app permissions", "force stop"), "Apps & App info"),
    (("bluetooth",), "Bluetooth settings"),
    (("wi-fi", "wifi"), "Wi-Fi settings"),
    (("hotspot", "tether"), "Hotspot & tethering"),
    (("airplane", "flight mode"), "Airplane mode settings"),
    (("battery saver", "battery usage"), "Battery settings"),
    (("storage",), "Storage settings"),
    (("location", "gps"), "Location settings"),
    (("accessibility", "talkback"), "Accessibility settings"),
    (("date", "time zone"), "Date & time settings"),
)


def _plan_from_recipe(recipe: dict[str, Any], goal_text: str) -> Plan | None:
    """Build a schema-validated Plan deterministically from a local YAML/JSON recipe."""
    try:
        upgraded = upgrade_legacy_recipe(recipe)
        return Plan(
            plan_id=f"plan_{uuid.uuid4().hex[:12]}",
            recipe_id=str(upgraded.get("recipe_id") or "recipe.local"),
            plan_version=int(upgraded.get("plan_version") or 1),
            goal=goal_text or str(upgraded.get("recipe_id") or "Task"),
            app_package=str(upgraded["app_package"]),
            app_version_range=AppVersionRange.from_legacy(upgraded.get("app_version_range")),
            steps=upgraded["steps"],
            completion_check=upgraded["completion_check"],
            goal_post=upgraded.get("goal_post") or upgraded["completion_check"],
            nav_graph_ref=upgraded.get("nav_graph_ref") or str(upgraded["app_package"]),
        )
    except Exception:
        return None


def _resolve_device_shortcut(
    queries: list[str],
    app_pkg: str | None,
    goal_text: str,
) -> Plan | None:
    """Layer 1: Direct OS Settings / App Info shortcut (zero LLM calls)."""
    if app_pkg not in (None, "com.android.settings"):
        return None
    joined = " ".join(queries).lower()
    if not joined:
        return None
    req_dir = extract_direction(joined)
    if req_dir in ("on", "off"):
        # A state change needs the real switch, not just the Settings app (baseline J1).
        return None
    for kws, label in _DEVICE_SHORTCUT_RULES:
        if any(
            re.search(rf"(^|[^a-z0-9]){re.escape(kw)}([^a-z0-9]|$)", joined)
            for kw in kws
        ):
            # NEEDS NATIVE REVIEW: ta / hi / kn / te / ml wording.
            instructions = {
                "en": f"Open {label}.",
                "ta": f"{label} ஐத் திறக்கவும்.",
                "hi": f"{label} खोलें।",
                "kn": f"{label} ತೆರೆಯಿರಿ.",
                "te": f"{label} తెరవండి.",
                "ml": f"{label} തുറക്കൂ.",
            }
            step = StepSpec(
                step_id="l1_settings",
                instruction_key="open_settings_shortcut",
                target_spec=TargetSpec(labels=["Settings"], package="com.android.settings"),
                speech_text=f"Opening {label}.",
                caption_text=f"Open {label}",
                instructions=instructions,
                instructions_by_lang=dict(instructions),
                expected_after=PostconditionPackage(package="com.android.settings"),
                assist=AssistSpec(type="OPEN_APP", package="com.android.settings"),
            )
            return Plan(
                plan_id=f"plan_{uuid.uuid4().hex[:12]}",
                recipe_id="device_shortcut.settings",
                plan_version=1,
                goal=goal_text or label,
                app_package="com.android.settings",
                steps=[step],
                completion_check=PostconditionPackage(package="com.android.settings"),
            )
    return None


def _enrich_plan_why_text(plan: Plan, language: str) -> Plan:
    """Attach concise 0-LLM T1 teaching rationale to steps lacking why_text."""
    new_steps = []
    changed = False
    for st in plan.steps:
        if st.why_text:
            new_steps.append(st)
            continue
        changed = True
        lbl = (st.target_spec.labels[0] if st.target_spec.labels else st.caption_text) or None
        why = synthesize_why_text(
            action=st.action.value.lower(),
            target_label=lbl,
            language=language,
        )
        new_steps.append(st.model_copy(update={"why_text": why}))
    return plan.model_copy(update={"steps": new_steps}) if changed else plan


def _plan_ends_with_nav_chrome(plan: Plan | None) -> bool:
    if plan is None or not plan.steps:
        return False
    last = plan.steps[-1]
    candidates = [
        last.caption_text,
        *last.target_spec.labels,
        *last.target_spec.text_any,
        *(last.target_spec.desc_any or []),
    ]
    for raw in candidates:
        cleaned = re.sub(r"^(?:tap|press|click|select|choose|open)\s+", "", raw.strip(), flags=re.IGNORECASE)
        if is_nav_chrome_label(cleaned) or is_nav_chrome_label(raw):
            return True
    return False


async def plan_node(state: SessionState) -> dict[str, Any]:
    """
    Generate a validated Plan via 5-layer cascade:
    1. Device shortcuts -> 2. Task Memory + Nav KB -> 3. Sub-task Graph ->
    4. Live Agent / Grounded Plan -> 5. Opt-in Vision Fallback.
    """
    if state.directive is not None:
        return {}

    app_pkg = _resolve_installed_package(
        state.app, state.transcript, state.device_apps
    )
    snap = state.snapshot or {}
    raw_transcript = strip_leading_correction((state.transcript or "").strip())
    raw_goal = state.goal.replace("_", " ").strip() if state.goal else ""
    query_candidates = [q for q in dict.fromkeys([raw_goal, raw_transcript]) if q]
    goal_text = (raw_goal or raw_transcript or "Task").strip()

    # A WhatsApp call, photo or block for one person: always the same steps (zero LLM calls).
    contact_guide = match_contact_guide(state.transcript or "")
    if contact_guide is not None:
        contact_plan = contact_guide_plan(contact_guide, guide_goal(state.transcript or ""))
        contact_plan = _enrich_plan_why_text(contact_plan, state.prefs.language)
        return {
            "plan": contact_plan.model_dump(),
            "plan_version": contact_plan.plan_version,
            "plan_ahead": True,
            "plan_confidence": 1.0,
            "plan_layer": "contact_guide",
            "live_agent_active": False,
            "high_level_plan": [],
            "current_step": 0,
            "gemini_calls": state.gemini_calls,
        }

    # Layer 1a: a state change ("turn on Wi-Fi") with a matching local recipe uses that recipe
    # (zero LLM calls). Its stored steps stay hints: the phone grounds each one on the live screen.
    # Same scope as the Layer 1 shortcut it replaces: phone Settings only.
    if app_pkg == "com.android.settings" and extract_direction(" ".join(query_candidates)) in (
        "on",
        "off",
    ):
        local_recipe = find_recipe(query_candidates, app_package=app_pkg)
        if local_recipe is not None and is_candidate_compatible(
            transcript=raw_transcript,
            goal=raw_goal,
            candidate_goal=str(local_recipe.get("goal") or local_recipe.get("recipe_id") or ""),
            candidate_package=str(local_recipe.get("app_package") or ""),
            recipe_id=str(local_recipe.get("recipe_id") or ""),
        ):
            recipe_plan = _plan_from_recipe(local_recipe, goal_text)
            if recipe_plan is not None and not _plan_ends_with_nav_chrome(recipe_plan):
                recipe_plan = _enrich_plan_why_text(recipe_plan, state.prefs.language)
                return {
                    "plan": recipe_plan.model_dump(),
                    "plan_version": recipe_plan.plan_version,
                    "plan_ahead": True,
                    "plan_confidence": 1.0,
                    "plan_layer": "recipe",
                    "live_agent_active": False,
                    "high_level_plan": [],
                    "current_step": 0,
                    "gemini_calls": state.gemini_calls,
                }

    # Layer 1: Device shortcuts (zero LLM calls)
    shortcut_plan = _resolve_device_shortcut(query_candidates, app_pkg, goal_text)
    if shortcut_plan is not None and not _plan_ends_with_nav_chrome(shortcut_plan):
        shortcut_plan = _enrich_plan_why_text(shortcut_plan, state.prefs.language)
        return {
            "plan": shortcut_plan.model_dump(),
            "plan_version": shortcut_plan.plan_version,
            "plan_ahead": True,
            "plan_confidence": 1.0,
            "plan_layer": "device_shortcut",
            "live_agent_active": False,
            "high_level_plan": [],
            "current_step": 0,
            "gemini_calls": state.gemini_calls,
        }

    # A curated local recipe outranks the crawled app map, but the verified Nav KB and task
    # memory (Layer 2) still go first: they know the OEM, app version and current screen.
    keywords = query_candidates + (state.transcript or "").split() + ([state.goal] if state.goal else [])
    recipe = find_recipe(keywords, app_package=app_pkg) if app_pkg is not None else None
    if recipe is not None and not is_candidate_compatible(
        transcript=raw_transcript,
        goal=raw_goal,
        candidate_goal=str(recipe.get("goal") or recipe.get("recipe_id") or ""),
        candidate_package=str(recipe.get("app_package") or ""),
        recipe_id=str(recipe.get("recipe_id") or ""),
    ):
        recipe = None

    # Layer 1.5: Crawled app map (real controls of the real app; route computed, not guessed)
    if recipe is None and app_pkg is not None and goal_text and has_app_map(app_pkg):
        map_result = await plan_from_app_map(
            package=app_pkg,
            goal=goal_text,
            current_package=snap.get("package"),
        )
        if map_result is not None:
            map_plan, map_conf = map_result
            if not _plan_ends_with_nav_chrome(map_plan):
                map_plan = _enrich_plan_why_text(map_plan, state.prefs.language)
                return {
                    "plan": map_plan.model_dump(),
                    "plan_version": map_plan.plan_version,
                    "plan_ahead": True,
                    "plan_confidence": map_conf,
                    "plan_layer": "app_map",
                    "live_agent_active": False,
                    "high_level_plan": [],
                    "current_step": 0,
                    "nav_destination_id": map_plan.recipe_id,
                    "gemini_calls": state.gemini_calls + 1,
                }

    # Layer 2: Task Memory + Nav KB (calibrated thresholds)
    kb_result = None
    kb_score = 0.0
    mem_hit = None
    settings = get_settings()
    if query_candidates:
        try:
            from app.nav.search import normalize_search_lang, search_destinations

            async with get_session_factory()() as db:
                for q_text in query_candidates:
                    mem_hits = await search_task_memory(
                        db,
                        query=q_text,
                        app_package=app_pkg,
                        language=state.prefs.language,
                        oem=state.oem,
                        app_version=state.app_version,
                        top_k=1,
                        fallback_on_rate_limit=True,
                        install_id=state.install_id or None,
                    )
                    if (
                        mem_hits
                        and mem_hits[0].score >= settings.confirm_threshold
                        and (mem_hit is None or mem_hits[0].score > mem_hit.score)
                    ):
                        mem_hit = mem_hits[0]

                    kb_result = await plan_from_nav_kb(
                        db,
                        query=q_text,
                        app_package=app_pkg,
                        from_signature=snap.get("screen_signature"),
                        current_package=snap.get("package"),
                        language=state.prefs.language,
                        oem=state.oem,
                        system_lang=state.ui_locale,
                        min_score=settings.confirm_threshold,
                    )
                    if kb_result is not None:
                        hits = await search_destinations(
                            db,
                            q_text,
                            app_package=app_pkg,
                            language=normalize_search_lang(state.prefs.language, q_text),
                            oem=state.oem,
                            top_k=1,
                            fallback_on_rate_limit=True,
                        )
                        if hits:
                            kb_score = hits[0].score
                        break
        except GroqRateLimitedError:
            raise
        except Exception:
            kb_result = None
            mem_hit = None

    if mem_hit is not None and not is_candidate_compatible(
        transcript=raw_transcript,
        goal=raw_goal,
        candidate_goal=mem_hit.task.goal,
        candidate_package=mem_hit.task.package,
        recipe_id=mem_hit.task.task_id,
    ):
        mem_hit = None

    if kb_result is not None and not is_candidate_compatible(
        transcript=raw_transcript,
        goal=raw_goal,
        candidate_goal=kb_result[0].goal,
        candidate_package=kb_result[0].app_package,
        recipe_id=kb_result[0].recipe_id,
    ):
        kb_result = None

    if mem_hit is not None and (kb_result is None or mem_hit.score >= kb_score):
        candidate_mem_plan = task_memory_to_plan(mem_hit, current_package=snap.get("package"))
        if not _plan_ends_with_nav_chrome(candidate_mem_plan):
            mem_plan = _enrich_plan_why_text(candidate_mem_plan, state.prefs.language)
            return {
                "plan": mem_plan.model_dump(),
                "plan_version": mem_plan.plan_version,
                "plan_ahead": True,
                "plan_confidence": mem_hit.score,
                "plan_layer": "task_memory",
                "live_agent_active": False,
                "high_level_plan": [],
                "current_step": 0,
                "nav_destination_id": mem_hit.task.task_id,
                "gemini_calls": state.gemini_calls,
            }

    if kb_result is not None:
        kb_plan, kb_dest = kb_result
        if not _plan_ends_with_nav_chrome(kb_plan):
            kb_plan = _enrich_plan_why_text(kb_plan, state.prefs.language)
            return {
                "plan": kb_plan.model_dump(),
                "plan_version": kb_plan.plan_version,
                "plan_ahead": True,
                "plan_confidence": kb_score,
                "plan_layer": "nav_kb_auto"
                if kb_score >= settings.auto_plan_threshold
                else "nav_kb_confirm",
                "live_agent_active": False,
                "high_level_plan": [],
                "current_step": 0,
                "nav_destination_id": kb_dest.id,
                "gemini_calls": state.gemini_calls,
            }

    # Layer 2b: the curated recipe itself, so the same goal always gives the same plan.
    if recipe is not None:
        recipe_plan = _plan_from_recipe(recipe, goal_text)
        if recipe_plan is not None and not _plan_ends_with_nav_chrome(recipe_plan):
            recipe_plan = _enrich_plan_why_text(recipe_plan, state.prefs.language)
            return {
                "plan": recipe_plan.model_dump(),
                "plan_version": recipe_plan.plan_version,
                "plan_ahead": True,
                "plan_confidence": 1.0,
                "plan_layer": "recipe",
                "live_agent_active": False,
                "high_level_plan": [],
                "current_step": 0,
                "gemini_calls": state.gemini_calls,
            }

    if app_pkg is None:
        keywords = (state.transcript or "").split() + ([state.goal] if state.goal else [])
        recipe = find_recipe(keywords, app_package=app_pkg)
        if recipe is not None and not is_candidate_compatible(
            transcript=raw_transcript,
            goal=raw_goal,
            candidate_goal=str(recipe.get("goal") or recipe.get("recipe_id") or ""),
            candidate_package=str(recipe.get("app_package") or ""),
            recipe_id=str(recipe.get("recipe_id") or ""),
        ):
            recipe = None

    # Layer 3 + Intent Planner:
    # Read the compact app graph summary and non-binding seed route once, then run
    # Layer 3 (grounded graph planner) and the Gemini intent planner in parallel when
    # no verified local recipe matched. Seed hints serve as a non-binding prior and
    # never replace the intent planner.
    subtask_hints: list[str] = []
    if app_pkg is not None and goal_text:
        graph_summary = ""
        seed_hints: list[str] = []
        try:
            async with get_session_factory()() as db:
                graph_summary = await build_compact_graph_summary(db, package=app_pkg)
                seed_hints = await get_seed_hints_for_live_agent(
                    db,
                    query=goal_text,
                    app_package=app_pkg,
                    language=state.prefs.language,
                    oem=state.oem,
                )
        except GroqRateLimitedError:
            raise
        except Exception:
            graph_summary = ""
            seed_hints = []

        run_subtask = bool(graph_summary)
        run_intent = recipe is None

        async def _empty_subtask() -> SubtaskPlanOutcome:
            return SubtaskPlanOutcome(plan=None)

        async def _empty_intent() -> IntentPlanOutcome | None:
            return None

        sg_coro = (
            plan_from_subtask_graph(
                None,
                package=app_pkg,
                goal=goal_text,
                language=state.prefs.language,
                current_package=snap.get("package"),
                summary=graph_summary,
            )
            if run_subtask
            else _empty_subtask()
        )
        intent_coro = (
            plan_intent_with_llm(
                transcript=raw_transcript or goal_text,
                goal=raw_goal or goal_text,
                app_package=app_pkg,
                app_name=state.app,
                language=state.prefs.language,
                current_package=snap.get("package"),
                graph_summary=graph_summary,
                seed_hints=seed_hints,
            )
            if run_intent
            else _empty_intent()
        )

        sg_res, intent_res = await asyncio.gather(
            sg_coro,
            intent_coro,
            return_exceptions=True,
        )
        if isinstance(sg_res, GroqRateLimitedError):
            raise sg_res
        if isinstance(intent_res, GroqRateLimitedError):
            raise intent_res

        sg_outcome = (
            sg_res if isinstance(sg_res, SubtaskPlanOutcome) else SubtaskPlanOutcome(plan=None)
        )
        intent_outcome = intent_res if isinstance(intent_res, IntentPlanOutcome) else None
        extra_calls = (1 if run_subtask else 0) + (1 if intent_outcome is not None else 0)

        if (
            sg_outcome.plan is not None
            and not _plan_ends_with_nav_chrome(sg_outcome.plan)
            and is_candidate_compatible(
                transcript=raw_transcript,
                goal=raw_goal,
                candidate_goal=sg_outcome.plan.goal,
                candidate_package=sg_outcome.plan.app_package,
                recipe_id=sg_outcome.plan.recipe_id,
            )
        ):
            sg_plan = _enrich_plan_why_text(sg_outcome.plan, state.prefs.language)
            return {
                "plan": sg_plan.model_dump(),
                "plan_version": sg_plan.plan_version,
                "plan_ahead": True,
                "plan_confidence": sg_outcome.confidence,
                "plan_layer": "subtask_graph",
                "live_agent_active": False,
                "high_level_plan": [],
                "current_step": 0,
                "nav_destination_id": sg_plan.recipe_id,
                "gemini_calls": state.gemini_calls + max(1, extra_calls),
            }

        if intent_outcome is not None and not _plan_ends_with_nav_chrome(intent_outcome.plan):
            intent_plan = _enrich_plan_why_text(intent_outcome.plan, state.prefs.language)
            return {
                "plan": intent_plan.model_dump(),
                "plan_version": intent_plan.plan_version,
                "plan_ahead": False,
                "plan_confidence": intent_outcome.confidence,
                "plan_layer": "intent_planner",
                "live_agent_active": False,
                "high_level_plan": [],
                "current_step": 0,
                "nav_destination_id": intent_plan.recipe_id,
                "gemini_calls": state.gemini_calls + max(1, extra_calls),
            }

        if sg_outcome.high_level_hints:
            subtask_hints = sg_outcome.high_level_hints
        elif seed_hints:
            subtask_hints = seed_hints

    if not subtask_hints:
        tile_hints = get_quick_settings_tile_hints(goal_text, oem=state.oem)
        if tile_hints and all(
            is_candidate_compatible(
                transcript=raw_transcript,
                goal=raw_goal,
                candidate_goal=h,
                candidate_package=app_pkg,
            )
            for h in tile_hints
        ):
            subtask_hints = tile_hints
        elif app_pkg == "com.android.settings":
            subtask_hints = get_settings_search_fallback_hints(goal_text)

    if recipe is None:
        combined_hints = list(state.high_level_plan) or subtask_hints
        if state.snapshot is not None:
            return {
                "live_agent_active": True,
                "plan": None,
                "plan_layer": "live_agent",
                "high_level_plan": combined_hints,
                "grounding_source_urls": list(state.grounding_source_urls),
                "gemini_calls": state.gemini_calls,
            }

        grounded_steps = combined_hints
        grounded_urls = list(state.grounding_source_urls)
        gemini_calls = state.gemini_calls
        if not grounded_steps:
            grounded_steps, grounded_urls = await fetch_grounded_high_level_plan(
                goal_text,
                state.app,
                state.prefs.language,
                transcript=raw_transcript,
            )
            if grounded_steps or grounded_urls:
                gemini_calls += 1

        if grounded_steps:
            speech_txt, cap_txt = build_grounded_confirm_speech(
                goal_text, len(grounded_steps), state.prefs.language
            )
            return {
                "phase": "confirming",
                "live_agent_active": True,
                "plan": None,
                "plan_layer": "live_agent",
                "high_level_plan": grounded_steps,
                "grounding_source_urls": grounded_urls,
                "gemini_calls": gemini_calls,
                "directive": ConfirmIntentDirective(
                    speech_text=speech_txt,
                    caption_text=cap_txt,
                    chips=build_grounded_confirm_chips(state.prefs.language),
                ).model_dump(),
            }

        # When the target app/Settings package is known and no recipe/LLM plan came back,
        # start live screen mode right away instead of burning a second timeout call.
        goal_text = (state.goal or state.transcript or "").strip()
        if state.current_step == 0 and app_pkg is not None and goal_text:
            target_label = state.app or (
                "Settings" if app_pkg == "com.android.settings" else "the app"
            )
            dynamic_steps = [
                f"Open {target_label}",
                f"Look for {goal_text}",
            ]
            speech_txt, cap_txt = build_grounded_confirm_speech(
                goal_text, len(dynamic_steps), state.prefs.language
            )
            return {
                "phase": "confirming",
                "live_agent_active": True,
                "plan": None,
                "high_level_plan": dynamic_steps,
                "gemini_calls": gemini_calls,
                "directive": ConfirmIntentDirective(
                    speech_text=speech_txt,
                    caption_text=cap_txt,
                    chips=build_grounded_confirm_chips(state.prefs.language),
                ).model_dump(),
            }

    prompt = (
        f"Create a step-by-step Plan JSON for the user's task.\n"
        f"Goal: {state.goal or state.transcript}\n"
        f"App package: {app_pkg or 'unknown'}\n"
        f"Current screen snapshot: {state.snapshot}\n"
        f"Recipe prior (if any, live screen wins): {recipe}\n"
        f"Return valid Plan JSON."
    )

    raw = await call_groq_structured(
        prompt,
        Plan.model_json_schema(),
        timeout_seconds=settings.llm_plan_timeout_seconds,
        tier="reasoning",
        reasoning_effort="medium",
        system_prefix=SYSTEM_PROMPT_V1,
        schema_name="plan",
    )
    gemini_calls = state.gemini_calls + 1

    if raw is None:
        if recipe is not None:
            fallback_plan = _plan_from_recipe(recipe, goal_text)
            if fallback_plan is not None:
                return {
                    "plan": fallback_plan.model_dump(),
                    "plan_version": fallback_plan.plan_version,
                    "plan_ahead": True,
                    "plan_layer": "recipe_fallback",
                    "live_agent_active": False,
                    "high_level_plan": [],
                    "current_step": 0,
                    "gemini_calls": gemini_calls,
                }
        # If target app/Settings is known before opening, enter live screen mode immediately
        # so the live agent reads the actual UI once opened instead of failing blind.
        goal_text = (state.goal or state.transcript or "").strip()
        if (
            state.current_step == 0
            and not state.plan
            and state.snapshot is None
            and app_pkg is not None
            and goal_text
        ):
            target_label = state.app or (
                "Settings" if app_pkg == "com.android.settings" else "the app"
            )
            dynamic_steps = [
                f"Open {target_label}",
                f"Look for {goal_text}",
            ]
            speech_txt, cap_txt = build_grounded_confirm_speech(
                goal_text, len(dynamic_steps), state.prefs.language
            )
            return {
                "phase": "confirming",
                "live_agent_active": True,
                "high_level_plan": dynamic_steps,
                "gemini_calls": gemini_calls,
                "directive": ConfirmIntentDirective(
                    speech_text=speech_txt,
                    caption_text=cap_txt,
                    chips=build_grounded_confirm_chips(state.prefs.language),
                ).model_dump(),
            }

        # Timeout / invalid JSON fallback (H3/H4) — preserve state
        return {
            "gemini_calls": gemini_calls,
            "directive": SpeakDirective(
                speech_text=(
                    "Mannikkavum, ippo plan panna mudiyala. "
                    "Konjam kalichu muyarchi pannunga."
                ),
                caption_text="Sorry, I couldn't plan that right now. Please try again.",
            ).model_dump(),
        }

    try:
        plan = Plan.model_validate(raw)
        if not plan.plan_id:
            plan.plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        if _plan_ends_with_nav_chrome(plan):
            raise ValueError("plan_ends_with_nav_chrome")
    except Exception:
        if recipe is not None:
            fallback_plan = _plan_from_recipe(recipe, goal_text)
            if fallback_plan is not None:
                return {
                    "plan": fallback_plan.model_dump(),
                    "plan_version": fallback_plan.plan_version,
                    "plan_ahead": True,
                    "plan_layer": "recipe_fallback",
                    "live_agent_active": False,
                    "high_level_plan": [],
                    "current_step": 0,
                    "gemini_calls": gemini_calls,
                }
        return {
            "gemini_calls": gemini_calls,
            "directive": AskDirective(
                speech_text="Idha sariya purinjikala. Konjam theliva sollunga.",
                caption_text="I didn't quite catch that. Could you rephrase?",
                chips=["Open Settings", "Help with an app"],
            ).model_dump(),
        }

    return {
        "plan": plan.model_dump(),
        "plan_version": plan.plan_version,
        "current_step": 0,
        "gemini_calls": gemini_calls,
    }


def _readable_goal(intent_goal: str | None, plan_goal: str) -> str:
    """User-facing goal: the intent's goal ('increase font size'), never a menu breadcrumb."""
    goal = (intent_goal or "").replace("_", " ").strip()
    if not goal or ">" in goal:
        if ">" in plan_goal:
            # Breadcrumb ("WhatsApp > Settings > Chats > Font size"): its last item is a noun.
            return f"change the {plan_goal.split('>')[-1].strip().lower()}"
        goal = plan_goal.strip()
    goal = goal.rstrip(" ?.!")
    for prefix in ("how to ", "how do i ", "how can i "):
        if goal.lower().startswith(prefix):
            goal = goal[len(prefix):]
    return goal[:1].lower() + goal[1:] if goal else "do this"


def _app_display_name(app: str | None, plan: Plan) -> str:
    if app:
        return app
    pkg = plan.app_package or ""
    return {"com.whatsapp": "WhatsApp", "com.android.settings": "Settings"}.get(
        pkg, pkg.rsplit(".", 1)[-1].title()
    )


def _natural_confirm_text(lang: str, goal: str, app: str, steps: int = 0) -> str:
    """A warm one-line confirmation: what we'll do and where (never speaks step counts)."""
    in_app = "" if app.lower() in goal.lower() or not app else f" in {app}"
    if lang == "ta":
        return f"சரி, {app}-ல் இதைச் செய்ய உதவுகிறேன்: {goal}." if app else f"சரி, இதைச் செய்ய உதவுகிறேன்: {goal}."
    if lang == "hi":
        return f"ठीक है, मैं {app} में यह करने में मदद करूँगी: {goal}।" if app else f"ठीक है, मैं यह करने में मदद करूँगी: {goal}।"
    if lang == "kn":
        return f"ಸರಿ, {app} ನಲ್ಲಿ ಇದನ್ನು ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ: {goal}." if app else f"ಸರಿ, ಇದನ್ನು ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ: {goal}."
    if lang == "te":
        return f"సరే, {app} లో ఇది చేయడానికి సహాయం చేస్తాను: {goal}." if app else f"సరే, ఇది చేయడానికి సహాయం చేస్తాను: {goal}."
    if lang == "ml":
        return f"ശരി, {app}-ൽ ഇത് ചെയ്യാൻ ഞാൻ സഹായിക്കാം: {goal}." if app else f"ശരി, ഇത് ചെയ്യാൻ ഞാൻ സഹായിക്കാം: {goal}."
    return f"Sure, I'll help you {goal}{in_app}."


async def confirm_node(state: SessionState) -> dict[str, Any]:
    """
    Emit CONFIRM_INTENT only when the understanding policy asks for it (or for risky actions).
    Legacy callers that do not set `needs_confirmation` keep echo_enabled + >=2 steps behavior.
    """
    if state.directive is not None or state.plan is None:
        return {}

    plan = Plan.model_validate(state.plan)
    clean_goal = _readable_goal(state.goal, plan.goal)
    if state.goal and clean_goal and plan.goal != clean_goal:
        plan = plan.model_copy(update={"goal": clean_goal})

    risky = (
        is_risky_action_text(state.transcript)
        or is_risky_action_text(state.goal)
        or is_risky_action_text(plan.goal)
    )
    if state.needs_confirmation is False and not risky:
        should_echo = False
    elif state.needs_confirmation is True or risky:
        should_echo = True
    else:
        should_echo = state.prefs.echo_enabled and len(plan.steps) >= 2

    if should_echo:
        # Intent echo <= 15 words, single active language
        lang = state.prefs.language
        echo_caption = (state.understood_text or "").strip() or _natural_confirm_text(
            lang,
            clean_goal,
            _app_display_name(state.app, plan),
            len(plan.steps),
        )
        echo_speech = echo_caption
        chips = {
            "ta": ["ஆம்", "இல்லை"],
            "hi": ["हाँ", "नहीं"],
            "ta_mixed": ["Aama", "Illa"],
            "kn": ["ಹೌದು", "ಇಲ್ಲ"],
            "te": ["అవును", "వద్దు"],
            "ml": ["അതെ", "വേണ്ട"],
        }.get(lang, ["Yes", "No"])
        return {
            "phase": "confirming",
            "plan": plan.model_dump(),
            "directive": ConfirmIntentDirective(
                speech_text=echo_speech,
                caption_text=echo_caption,
                chips=chips,
            ).model_dump(),
        }

    # Skip echo -> guide first step immediately
    step = plan.steps[0]
    if step.assist and step.assist.type == "OPEN_APP":
        return {
            "phase": "guiding",
            "plan": plan.model_dump(),
            "directive": ProposeActionDirective(
                action_type="OPEN_APP",
                package=step.assist.package,
                speech_text=step.speech_text,
                caption_text=step.caption_text,
            ).model_dump(),
        }

    snap_id = (state.snapshot or {}).get("snapshot_id", "snap_0")
    return {
        "phase": "guiding",
        "plan": plan.model_dump(),
        "directive": GuideStepDirective(
            snapshot_id=snap_id,
            step_id=step.step_id,
            step_index=1,
            step_total=len(plan.steps),
            target_id=None,
            speech_text=step.speech_text,
            caption_text=step.caption_text,
            plan_version=plan.plan_version,
        ).model_dump(),
    }
