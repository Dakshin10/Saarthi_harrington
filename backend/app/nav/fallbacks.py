"""Seed live-agent hints and universal fallbacks (Settings search + OEM quick tiles)."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import NavDestinationRow, NavEdgeRow
from app.nav.seed_importer import load_kb_seed
from app.nav.seed_schema import runtime_param_caption


def get_quick_settings_tile_hints(
    query: str,
    oem: str | None = None,
) -> list[str] | None:
    """
    If query matches a quick-settings tile task in the seed JSON, return universal
    2-step swipe + tile hint strings enriched with the OEM-specific swipe cue.
    """
    q = query.strip().lower()
    if not q:
        return None
    seed = load_kb_seed()
    oem_key = (oem or "pixel").strip().lower()
    if oem_key == "generic":
        oem_key = "pixel"
    profile = seed.oem_profiles.get(oem_key) or seed.oem_profiles.get("pixel")
    swipe_hint = profile.quick_settings if profile else "Swipe down from the top twice"

    for task in seed.tasks:
        if not task.quick_tile and (
            task.fast_path is None or task.fast_path.type != "quick_settings"
        ):
            continue
        keywords = [
            *task.utterances.en,
            *task.utterances.tanglish,
            *task.utterances.hinglish,
            *task.utterances.kanglish,
            *task.utterances.tenglish,
            *task.utterances.manglish,
            *(task.quick_tile or []),
        ]
        if any(kw.lower() in q or q in kw.lower() for kw in keywords if len(kw) >= 4):
            variant_labels = [
                lbl
                for v in task.variants
                for st in v.steps
                for lbl in st.labels
                if lbl.strip()
            ]
            tile_choices = task.quick_tile[:3] or variant_labels[:3]
            tile_str = " / ".join(dict.fromkeys(tile_choices)) or (
                task.fast_path.control if task.fast_path else task.goal_en
            )
            return [
                f"Swipe down to open Quick Settings ({swipe_hint})",
                f"Tap {tile_str}",
            ]
    return None


def get_settings_search_fallback_hints(goal: str) -> list[str]:
    """Universal Layer-1 Settings-search guidance when no verified OEM path exists."""
    clean = goal.strip() or "the setting"
    return [
        "Open Settings",
        "Tap Search settings",
        f"Type '{clean}' and tap the best match",
    ]


async def seed_route_hints(db: AsyncSession, destination_id: str) -> list[str]:
    """
    Non-binding route hints from one unverified (`status='seed'`) destination that was chosen for
    the request. Never emits a Plan-Ahead Plan.
    """
    dest_row = (
        await db.execute(
            select(NavDestinationRow).where(
                NavDestinationRow.id == destination_id, NavDestinationRow.status == "seed"
            )
        )
    ).scalar_one_or_none()
    if dest_row is None:
        return []

    edges = list(
        (
            await db.execute(
                select(NavEdgeRow)
                .where(
                    NavEdgeRow.app_id == dest_row.app_id,
                    NavEdgeRow.status == "seed",
                    NavEdgeRow.from_signature.like(f"seed:{dest_row.seed_task_id}:%"),
                )
                .order_by(NavEdgeRow.id.asc())
            )
        )
        .scalars()
        .all()
    )
    hints: list[str] = []
    for edge in edges:
        target: dict[str, Any] = json.loads(edge.target_json)
        labels = [str(x) for x in target.get("labels", []) if str(x).strip()]
        if edge.step_type == "user_types":
            hints.append("Type your query yourself")
        elif edge.step_type == "swipe":
            hints.append(edge.step_caption or "Swipe down for Quick Settings")
        elif labels:
            hints.append(f"Tap {' / '.join(labels[:2])}")
        elif runtime_param_caption(target.get("runtime_params")):
            hints.append(str(runtime_param_caption(target.get("runtime_params"))))
        elif edge.step_caption:
            hints.append(edge.step_caption)
    return hints
