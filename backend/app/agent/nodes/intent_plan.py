"""Intent-aware structured Gemini planner when no verified route exists (RC1–RC3)."""
from __future__ import annotations

import contextlib
import re
import uuid
from dataclasses import dataclass
from typing import Any

from app.agent.intent_fidelity import is_candidate_compatible
from app.agent.schemas import (
    AssistSpec,
    Plan,
    Postcondition,
    PostconditionAnyOf,
    PostconditionAnyOfLabels,
    PostconditionPackage,
    PostconditionTextEntered,
    StepAction,
    StepSpec,
    TargetSpec,
)
from app.agent.spoken_language import language_label
from app.core.config import get_settings
from app.core.logging import get_logger
from app.integrations.groq_client import GroqRateLimitedError
from app.llm import get_llm_client
from app.nav.goal_post import goal_post_for
from app.safety.policy import veto_step_reason

log = get_logger(__name__)

_OPEN_APP_PREFIX_RE = re.compile(
    r"^\s*(tap on |tap |open |launch |start )",
    re.IGNORECASE,
)

_INTENT_PLAN_SYSTEM_PREFIX = (
    "You are Saarthi, a calm smartphone guide for elderly users in India.\n"
    "Produce a short, concrete, step-by-step Android UI plan in the requested JSON schema.\n"
    "Rules:\n"
    "1. Return 2 to 5 in-app steps only. Do NOT add an 'Open <app>' step.\n"
    "2. If the user's request mentions ANY specific detail (search query, video/song/channel name, "
    "contact name, message text, item, or place), you MUST carry that exact detail verbatim in "
    "`type_text`, `caption`, and `speech`. Never replace it with placeholders like "
    "'your query' or '[Contact Name]'.\n"
    "3. If the user did NOT name a specific phrase to type (e.g. 'help me search a video'), "
    "still use action='type' with type_text=null and tell them to type what they want.\n"
    "4. Use action='tap' for tapping controls and action='type' for typing text into a field.\n"
    "5. Put realistic Android UI labels in `target_label` and 1-3 synonyms in `alt_labels`.\n"
    "6. Treat any Known app memory or Suggested route prior as non-binding hints only.\n"
    "7. Never output steps that pay money, enter OTP/PIN/passwords, sign out, delete accounts, "
    "or factory reset.\n"
    "8. Put 1-3 visible labels that appear when the task is complete in `done_when`."
)

_INTENT_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "confidence": {"type": "number"},
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["tap", "type"]},
                    "target_label": {"type": "string"},
                    "alt_labels": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "type_text": {"type": ["string", "null"]},
                    "caption": {"type": "string"},
                    "speech": {"type": "string"},
                    "why": {"type": "string"},
                },
                "required": [
                    "action",
                    "target_label",
                    "alt_labels",
                    "type_text",
                    "caption",
                    "speech",
                    "why",
                ],
                "additionalProperties": False,
            },
        },
        "done_when": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": ["confidence", "steps", "done_when"],
    "additionalProperties": False,
}

_KNOWN_APP_NAMES: dict[str, str] = {
    "com.google.android.youtube": "YouTube",
    "com.google.android.apps.youtube.music": "YouTube Music",
    "com.whatsapp": "WhatsApp",
    "com.whatsapp.w4b": "WhatsApp Business",
    "com.android.settings": "Settings",
    "com.android.chrome": "Chrome",
    "com.google.android.gm": "Gmail",
    "com.google.android.apps.maps": "Maps",
    "com.instagram.android": "Instagram",
    "org.telegram.messenger": "Telegram",
    "com.spotify.music": "Spotify",
    "com.google.android.apps.messaging": "Messages",
    "com.google.android.dialer": "Phone",
    "com.google.android.contacts": "Contacts",
}


@dataclass
class IntentPlanOutcome:
    plan: Plan
    confidence: float = 0.0


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", value.lower()).strip("_") or "app"


def _dedupe_labels(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in values:
        clean = raw.strip()
        if not clean:
            continue
        key = clean.lower()
        if key not in seen:
            seen.add(key)
            out.append(clean)
    return out


def _display_app_name(app_name: str | None, package: str) -> str:
    if app_name and app_name.strip():
        return app_name.strip()
    if package in _KNOWN_APP_NAMES:
        return _KNOWN_APP_NAMES[package]
    skip = {"com", "org", "net", "android", "app", "apps"}
    parts = [p for p in package.split(".") if p and p.lower() not in skip]
    tail = parts[-1] if parts else package.rsplit(".", 1)[-1]
    return tail.title()


def _is_redundant_open_app_step(
    caption: str, target_label: str, app_name: str, package: str
) -> bool:
    app_words = {
        package.rsplit(".", 1)[-1].lower(),
        app_name.lower().strip(),
    }
    app_words = {w for w in app_words if len(w) >= 2}
    combined = f"{caption} {target_label}".lower()
    return any(w in combined for w in app_words) and bool(
        _OPEN_APP_PREFIX_RE.match((caption or target_label).strip())
    )


def build_intent_plan_prompt(
    *,
    transcript: str,
    goal: str,
    app_package: str,
    app_name: str | None,
    language: str,
    graph_summary: str = "",
    seed_hints: list[str] | None = None,
) -> str:
    display_app = _display_app_name(app_name, app_package)
    lines: list[str] = [
        f"User transcript: {transcript or goal}",
        f"Parsed goal: {goal or transcript}",
        f"App: {display_app} ({app_package})",
        f"Response language for caption, speech, and why: {language_label(language)}",
        "Keep target_label and alt_labels matching the app's visible Android UI controls.",
    ]
    if graph_summary.strip():
        lines.append(f"\nKnown app memory (non-binding prior):\n{graph_summary.strip()}")
    if seed_hints:
        rendered = "\n".join(f"- {h}" for h in seed_hints if h.strip())
        if rendered:
            lines.append(
                "\nSuggested route prior (non-binding; adapt to the user's exact request):\n"
                f"{rendered}"
            )
    lines.append(
        "\nReturn the structured JSON plan now. Remember: preserve any specific search phrase, "
        "contact name, or message from the user's transcript verbatim."
    )
    return "\n".join(lines)


def build_plan_from_intent_response(
    raw: dict[str, Any],
    *,
    transcript: str,
    goal: str,
    app_package: str,
    app_name: str | None = None,
    current_package: str | None = None,
) -> IntentPlanOutcome | None:
    """Validate structured LLM intent steps, enforce safety vetoes, and build a v2 Plan."""
    raw_steps = raw.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        return None

    display_app = _display_app_name(app_name, app_package)
    done_when = _dedupe_labels(
        [str(x) for x in (raw.get("done_when") or []) if isinstance(x, str)]
    )[:5]

    normalized: list[dict[str, Any]] = []
    for item in raw_steps:
        if not isinstance(item, dict):
            continue
        action_raw = str(item.get("action") or "tap").strip().lower()
        if action_raw not in ("tap", "type"):
            action_raw = "tap"
        target_label = str(item.get("target_label") or "").strip()
        alt_labels = [
            str(x).strip()
            for x in (item.get("alt_labels") or [])
            if isinstance(x, str) and x.strip()
        ]
        raw_type_text = item.get("type_text")
        type_text = str(raw_type_text).strip() if isinstance(raw_type_text, str) else ""
        caption = str(item.get("caption") or "").strip()
        speech = str(item.get("speech") or "").strip()
        why = str(item.get("why") or "").strip()

        if action_raw == "tap" and _is_redundant_open_app_step(
            caption, target_label, display_app, app_package
        ):
            continue

        labels = _dedupe_labels([target_label, *alt_labels])
        if not labels:
            fallback_lbl = caption or ("Search" if action_raw == "type" else "")
            if not fallback_lbl:
                continue
            labels = [fallback_lbl]

        if not caption:
            if action_raw == "type":
                caption = f"Type {type_text}" if type_text else f"Type in {labels[0]}"
            else:
                caption = f"Tap {labels[0]}"
        if not speech:
            speech = caption

        normalized.append(
            {
                "action": StepAction.TYPE_TEXT if action_raw == "type" else StepAction.TAP,
                "labels": labels,
                "type_text": type_text,
                "caption": caption,
                "speech": speech,
                "why": why or None,
            }
        )
        if len(normalized) >= 6:
            break

    if not normalized:
        return None

    # Safety veto on every generated step before emitting a Plan.
    for idx, st in enumerate(normalized):
        if (
            veto_step_reason(
                labels=st["labels"],
                caption_text=st["caption"],
                instruction_key=f"intent_{idx + 1}",
                package=app_package,
            )
            is not None
        ):
            log.info(
                "intent_plan_step_vetoed",
                package=app_package,
                step_index=idx,
            )
            return None

    plan_steps: list[StepSpec] = []
    if current_package != app_package:
        plan_steps.append(
            StepSpec(
                step_id="intent_open",
                instruction_key="open_app",
                target_spec=TargetSpec(labels=[display_app], package=app_package),
                speech_text=f"Let's open {display_app}.",
                caption_text=f"Open {display_app}",
                expected_after=PostconditionPackage(package=app_package),
                assist=AssistSpec(type="OPEN_APP", package=app_package),
            )
        )

    for idx, st in enumerate(normalized):
        action: StepAction = st["action"]
        labels: list[str] = st["labels"]
        type_text: str = st["type_text"]
        next_labels: list[str] = normalized[idx + 1]["labels"] if idx + 1 < len(normalized) else []

        expected_after: Postcondition
        if action == StepAction.TYPE_TEXT:
            if type_text:
                expected_after = PostconditionAnyOf(
                    any_of=[
                        PostconditionTextEntered(),
                        PostconditionAnyOfLabels(
                            any_of_labels=[type_text],
                            package=app_package,
                        ),
                    ]
                )
            elif next_labels:
                expected_after = PostconditionAnyOf(
                    any_of=[
                        PostconditionTextEntered(),
                        PostconditionAnyOfLabels(
                            any_of_labels=next_labels,
                            package=app_package,
                        ),
                    ]
                )
            else:
                expected_after = PostconditionTextEntered()
            target_spec = TargetSpec(
                labels=labels,
                roles=["edit_text"],
                package=app_package,
            )
        else:
            if next_labels:
                expected_after = PostconditionAnyOfLabels(
                    any_of_labels=next_labels,
                    package=app_package,
                )
            elif done_when:
                expected_after = PostconditionAnyOfLabels(
                    any_of_labels=done_when,
                    package=app_package,
                )
            else:
                expected_after = PostconditionPackage(package=app_package)
            target_spec = TargetSpec(
                labels=labels,
                package=app_package,
            )

        plan_steps.append(
            StepSpec(
                step_id=f"intent_{idx + 1}",
                instruction_key=f"intent_{idx + 1}",
                target_spec=target_spec,
                action=action,
                speech_text=st["speech"],
                caption_text=st["caption"],
                expected_after=expected_after,
                why_text=st["why"],
            )
        )

    goal_text = (transcript or goal or display_app).strip()
    completion_check: Postcondition = (
        PostconditionAnyOfLabels(any_of_labels=done_when, package=app_package)
        if done_when
        else PostconditionPackage(package=app_package)
    )
    plan = Plan(
        plan_id=f"plan_{uuid.uuid4().hex[:12]}",
        recipe_id=f"intent.{_slug(app_package)}",
        plan_version=1,
        goal=goal_text,
        app_package=app_package,
        steps=plan_steps,
        completion_check=completion_check,
        goal_post=goal_post_for(completion_check, transcript, goal),
    )

    if not is_candidate_compatible(
        transcript=transcript,
        goal=goal,
        candidate_goal=plan.goal,
        candidate_package=plan.app_package,
        recipe_id=plan.recipe_id,
    ):
        log.info("intent_plan_incompatible", package=app_package)
        return None

    raw_conf = raw.get("confidence")
    try:
        conf = max(0.0, min(1.0, float(raw_conf))) if raw_conf is not None else 0.75
    except (TypeError, ValueError):
        conf = 0.75
    return IntentPlanOutcome(plan=plan, confidence=conf)


async def plan_intent_with_llm(
    *,
    transcript: str,
    goal: str,
    app_package: str,
    app_name: str | None = None,
    language: str = "en",
    current_package: str | None = None,
    graph_summary: str = "",
    seed_hints: list[str] | None = None,
) -> IntentPlanOutcome | None:
    """Ask the configured LLM for structured intent-aware steps and convert them to a Plan."""
    if not app_package or not (transcript or goal).strip():
        return None

    prompt = build_intent_plan_prompt(
        transcript=transcript,
        goal=goal,
        app_package=app_package,
        app_name=app_name,
        language=language,
        graph_summary=graph_summary,
        seed_hints=seed_hints,
    )
    raw: dict[str, Any] | None = None
    try:
        raw = await get_llm_client().structured(
            prompt,
            _INTENT_PLAN_SCHEMA,
            tier="fast",
            reasoning_effort="low",
            timeout_seconds=get_settings().llm_plan_timeout_seconds,
            system_prefix=_INTENT_PLAN_SYSTEM_PREFIX,
            schema_name="intent_plan",
        )
    except GroqRateLimitedError:
        raise
    except Exception as exc:
        log.info("intent_plan_llm_failed", package=app_package, error=type(exc).__name__)
        return None

    if not raw:
        return None

    with contextlib.suppress(Exception):
        return build_plan_from_intent_response(
            raw,
            transcript=transcript,
            goal=goal,
            app_package=app_package,
            app_name=app_name,
            current_package=current_package,
        )
    return None
