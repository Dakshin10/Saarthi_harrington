"""The plan for a request is an exact match or Gemini's pick by title, never merely the best score.

Device run 2026-12-23: "change the screen timeout" got the font size plan. It was the only verified
Settings plan that shared any words ("change", "screen"), and its 0.446 cleared the 0.40 cutoff.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from app.agent.nodes.intent_plan import IntentPlanOutcome, build_plan_from_intent_response
from app.agent.nodes.plan import plan_node
from app.agent.plan_choice import PlanCandidate
from app.agent.schemas import Preferences
from app.agent.state import SessionState
from app.db.database import get_session_factory
from app.nav.importer import import_all_recipes
from app.nav.seed_importer import import_kb_seed

FONT = "settings.display.font_size"
WIFI = "settings.network.wifi"
WA_FONT = "wa.settings.chats.font_size"
WA_WALLPAPER = "wa.settings.chats.wallpaper"
WA_NOTIFY = "wa.settings.notifications"

# (what the user says, app, the plan Gemini should pick or None when no title fits)
# A "seed." plan is unverified: picking it gives the planner route hints, never a ready plan.
ASKED: list[tuple[str, str, str | None]] = [
    ("change the screen timeout", "Settings", "seed.sys.screen_timeout"),
    ("make the screen stay on longer", "Settings", "seed.sys.screen_timeout"),
    ("my screen turns off too fast", "Settings", "seed.sys.screen_timeout"),
    ("make the words on my phone bigger", "Settings", FONT),
    ("the text on this screen is too tiny for me", "Settings", FONT),
    ("make the screen brighter for me", "Settings", "seed.sys.brightness"),
    ("switch on the wifi please now", "Settings", WIFI),
    ("turn on wifi hotspot", "Settings", None),
    ("share my internet using hotspot", "Settings", None),
    ("turn on bluetooth for my earphones", "Settings", "seed.sys.bluetooth_on"),
    ("pair my bluetooth speaker", "Settings", "seed.sys.bluetooth_on"),
    ("rename my bluetooth", "Settings", None),
    ("forget this wifi network", "Settings", None),
    ("change the wifi password", "Settings", None),
    ("change my ringtone to a song", "Settings", "seed.sys.ringtone_change"),
    ("make the ringing sound louder", "Settings", "seed.sys.volume_ring"),
    ("change phone language to Tamil", "Settings", "seed.sys.language"),
    ("change the screen lock pin", "Settings", None),
    ("change the screen saver", "Settings", None),
    ("change the display colours", "Settings", None),
    ("make the letters in my chats bigger", "WhatsApp", WA_FONT),
    ("change the picture behind my chats", "WhatsApp", WA_WALLPAPER),
    ("change my whatsapp profile photo", "WhatsApp", "seed.wa.profile_photo"),
    ("change my whatsapp about text", "WhatsApp", None),
]
# Said in a plan's own words: used directly, no model call.
EXACT: list[tuple[str, str, str]] = [
    ("Turn on Wi-Fi", "Settings", WIFI),
    ("please enable wifi", "Settings", WIFI),
    ("increase phone text size", "Settings", FONT),
    ("how to increase the font size in WhatsApp", "WhatsApp", WA_FONT),
    ("turn off WhatsApp notifications", "WhatsApp", WA_NOTIFY),
    ("change wallpaper", "WhatsApp", WA_WALLPAPER),
]


@pytest.fixture(autouse=True)
async def kb(clean_db: None) -> None:
    async with get_session_factory()() as db:
        await import_all_recipes(db, compute_embeddings=False)
        await import_kb_seed(db, compute_embeddings=False)
        await db.commit()


def _state(text: str, app: str) -> SessionState:
    return SessionState(
        session_id="s_choice",
        install_id="i1",
        prefs=Preferences(language="en"),
        transcript=text,
        app=app,
        goal=text,
        oem="samsung",
    )


def _planned(**kwargs: Any) -> IntentPlanOutcome | None:
    return build_plan_from_intent_response(
        {
            "confidence": 0.9,
            "steps": [
                {"action": "tap", "target_label": "Planner step", "caption": "Tap Planner step"}
            ],
            "done_when": ["Done"],
        },
        transcript=kwargs["transcript"],
        goal=kwargs["goal"],
        app_package=kwargs["app_package"],
    )


async def _run(text: str, app: str, chooser: AsyncMock) -> tuple[dict[str, Any], AsyncMock]:
    planner = AsyncMock(side_effect=_planned)
    with (
        patch("app.agent.plan_choice.call_choice", new=chooser),
        patch("app.agent.nodes.plan.plan_intent_with_llm", new=planner),
        patch("app.agent.nodes.plan.has_app_map", return_value=False),
        patch("app.agent.nodes.plan.build_compact_graph_summary", new=AsyncMock(return_value="")),
    ):
        return await plan_node(_state(text, app)), planner


def _choose(wanted: str | None) -> AsyncMock:
    """A model that picks [wanted] when it is offered and says "none" otherwise."""

    async def reply(_prompt: str, offered: list[PlanCandidate]) -> str | None:
        assert 1 <= len(offered) <= 5
        hit = [i for i, c in enumerate(offered, 1) if wanted and c.plan_id.startswith(wanted)]
        return str(hit[0]) if hit else "none"

    return AsyncMock(side_effect=reply)


def test_thirty_requests() -> None:
    assert len(ASKED) + len(EXACT) == 30


# The requests of a group share one database: filling it takes longer than planning.
@pytest.mark.asyncio
async def test_inexact_requests_use_the_pick_or_the_planner() -> None:
    for text, app, wanted in ASKED:
        chooser = _choose(wanted)
        out, planner = await _run(text, app, chooser)

        if chooser.await_count:
            prompt, offered = chooser.await_args.args
            assert text in prompt, "the model must see the user's own words"
            assert wanted is None or any(c.plan_id.startswith(wanted) for c in offered), text
        if wanted is None:
            assert out["plan_layer"] == "intent_planner", text
            assert planner.await_args.kwargs["seed_hints"] == [], text
        elif wanted.startswith("seed."):
            assert out["plan_layer"] == "intent_planner", text
            assert planner.await_args.kwargs["seed_hints"], f"{text}: the route becomes a hint"
        else:
            assert chooser.await_count == 1, text
            assert out["nav_destination_id"] == wanted, text
            planner.assert_not_awaited()


@pytest.mark.asyncio
async def test_exact_requests_need_no_model_call() -> None:
    for text, app, wanted in EXACT:
        chooser = AsyncMock(side_effect=AssertionError("exact match must not ask"))
        out, planner = await _run(text, app, chooser)
        assert out["nav_destination_id"] == wanted, text
        assert out["gemini_calls"] == 0, text
        planner.assert_not_awaited()


@pytest.mark.asyncio
async def test_no_usable_answer_never_falls_back_to_the_weak_match() -> None:
    choosers = {
        "none": AsyncMock(return_value="none"),
        "no reply": AsyncMock(return_value=None),
        "out of range": AsyncMock(return_value="9"),
        "not a number": AsyncMock(return_value="Display size and text"),
        "timeout": AsyncMock(side_effect=TimeoutError()),
        "error": AsyncMock(side_effect=RuntimeError("503")),
    }
    for name, chooser in choosers.items():
        out, planner = await _run("change the screen timeout", "Settings", chooser)
        assert chooser.await_count == 1, name
        assert out["plan_layer"] == "intent_planner", name
        labels = [lb for st in out["plan"]["steps"] for lb in st["target_spec"]["labels"]]
        assert "Planner step" in labels, name
        assert not any("size" in lb.lower() for lb in labels), name
        assert planner.await_args.kwargs["seed_hints"] == [], name


@pytest.mark.asyncio
async def test_planner_failure_after_none_still_does_not_use_the_weak_match() -> None:
    with (
        patch("app.agent.plan_choice.call_choice", new=AsyncMock(return_value="none")),
        patch("app.agent.nodes.plan.plan_intent_with_llm", new=AsyncMock(return_value=None)),
        patch(
            "app.agent.nodes.plan.fetch_grounded_high_level_plan",
            new=AsyncMock(return_value=([], [])),
        ),
    ):
        out = await plan_node(_state("change the screen timeout", "Settings"))
    assert out["plan"] is None
    assert not any("size" in hint.lower() for hint in out["high_level_plan"])
