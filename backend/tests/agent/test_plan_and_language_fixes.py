"""Milestone 1 tests: clean goals, recipe priority, nav-chrome rejection, and 6-language clarifications."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.agent.nodes.intent import answer_node, clarify_node, intent_node
from app.agent.nodes.plan import plan_node
from app.agent.schemas import Preferences
from app.agent.state import SessionState
from app.nav import app_map as am


def _has_non_ascii(text: str) -> bool:
    return any(ord(ch) > 127 for ch in text)


def test_app_map_controls_exclude_navigation_chrome_while_file_keeps_it() -> None:
    whatsapp_map = json.loads(
        (
            Path(__file__).resolve().parent.parent.parent
            / "app"
            / "nav"
            / "app_maps"
            / "com.whatsapp.json"
        ).read_text(encoding="utf-8")
    )
    raw_labels = {
        str(c.get("label") or "").split(",")[0].strip().lower()
        for page in whatsapp_map.get("pages", {}).values()
        for c in page.get("controls", [])
    }
    assert any(lbl in raw_labels for lbl in ("back", "navigate up"))

    controls = am._controls(whatsapp_map)
    filtered_labels = {c.label.split(",")[0].strip().lower() for c in controls}
    for chrome in ("back", "navigate up", "close", "cancel"):
        assert chrome not in filtered_labels


@pytest.mark.asyncio
async def test_plan_from_app_map_rejects_weak_section_pick_for_font_size() -> None:
    mock_client = AsyncMock()
    # Suppose the LLM picks "Chats" (p10#1) for "increase font size"
    mock_client.structured = AsyncMock(return_value={"target_id": "p10#1", "confidence": 0.85})
    with patch.object(am, "get_llm_client", return_value=mock_client):
        res = await am.plan_from_app_map(
            package="com.whatsapp",
            goal="increase font size",
            current_package="ai.saarthi",
        )
    assert res is None


@pytest.mark.asyncio
async def test_plan_node_rejects_plan_ending_in_back_or_cancel() -> None:
    from types import SimpleNamespace
    from app.agent.schemas import Plan

    back_plan = Plan.model_validate({
        "plan_id": "plan_bad",
        "plan_version": 2,
        "goal": "increase font size",
        "app_package": "com.custom.app",
        "steps": [
            {
                "step_id": "s1",
                "instruction_key": "tap_appearance",
                "target_spec": {"labels": ["Appearance"]},
                "action": "TAP",
                "expected_after": {"package": "com.custom.app"},
                "speech_text": "Tap Appearance.",
                "caption_text": "Tap Appearance",
                "risk": "none",
            },
            {
                "step_id": "s2",
                "instruction_key": "tap_back",
                "target_spec": {"labels": ["Back"]},
                "action": "TAP",
                "expected_after": {"package": "com.custom.app"},
                "speech_text": "Tap Back.",
                "caption_text": "Tap Back",
                "risk": "none",
            },
        ],
        "completion_check": {"package": "com.custom.app"},
    })
    state = SessionState(
        transcript="make letters bigger in custom app",
        app="CustomApp",
        goal="increase font size",
    )
    with (
        patch("app.agent.nodes.plan._resolve_installed_package", return_value="com.custom.app"),
        patch(
            "app.agent.nodes.plan.plan_from_nav_kb",
            new=AsyncMock(return_value=(back_plan, SimpleNamespace(id="dest_1"))),
        ),
        patch("app.agent.nodes.plan.call_groq_structured", new=AsyncMock(return_value=None)),
        patch("app.agent.nodes.plan.fetch_grounded_high_level_plan", new=AsyncMock(return_value=([], []))),
        patch("app.agent.nodes.plan.plan_intent_with_llm", new=AsyncMock(return_value=None)),
    ):
        out = await plan_node(state)
    assert out.get("plan") is None


@pytest.mark.asyncio
async def test_two_whatsapp_font_phrasings_produce_same_recipe_plan() -> None:
    utterances = [
        "Help me make the text of font size, increase the font size in WhatsApp maybe.",
        "Help me turn increase the font size in WhatsApp.",
    ]
    plans = []
    for text in utterances:
        state = SessionState(
            transcript=text,
            app="WhatsApp",
            goal="increase font size",
        )
        with (
            patch("app.agent.nodes.plan_candidates.search_task_memory", new=AsyncMock(return_value=[])),
            patch("app.agent.nodes.plan.plan_from_nav_kb", new=AsyncMock(return_value=None)),
            patch("app.agent.plan_choice.call_choice", new=AsyncMock(return_value="1")),
            patch("app.agent.nodes.plan.plan_from_app_map", new=AsyncMock()) as mock_map,
        ):
            out = await plan_node(state)
            mock_map.assert_not_awaited()
        assert out["plan_layer"] == "recipe"
        assert out["plan"]["recipe_id"] == "whatsapp.font_size.v2"
        plans.append((out["plan"]["recipe_id"], [s["step_id"] for s in out["plan"]["steps"]]))
    assert plans[0] == plans[1]


@pytest.mark.asyncio
@pytest.mark.parametrize("lang", ["en", "ta", "hi", "kn", "te", "ml"])
async def test_clarifications_and_no_branch_are_localized_with_matching_speech_and_caption(
    lang: str,
) -> None:
    prefs = Preferences(language=lang)  # type: ignore[arg-type]

    # 1. Empty transcript -> localized ASK with matching speech and caption
    empty_out = await intent_node(SessionState(transcript="", prefs=prefs))
    d_empty = empty_out["directive"]
    assert d_empty["type"] == "ASK"
    assert d_empty["speech_text"] == d_empty["caption_text"]
    if lang != "en":
        assert _has_non_ascii(d_empty["speech_text"])

    # 2. NO quick reply -> localized "What would you like instead?" and no fixed WhatsApp/Settings chips
    no_out = await intent_node(SessionState(transcript="no", prefs=prefs))
    d_no = no_out["directive"]
    assert d_no["type"] == "ASK"
    assert d_no["chips"] == []
    assert d_no["speech_text"] == d_no["caption_text"]
    if lang != "en":
        assert _has_non_ascii(d_no["speech_text"])

    # 3. clarify_node -> localized ASK
    clarify_out = await clarify_node(SessionState(prefs=prefs))
    d_clarify = clarify_out["directive"]
    assert d_clarify["type"] == "ASK"
    assert d_clarify["speech_text"] == d_clarify["caption_text"]
    if lang != "en":
        assert _has_non_ascii(d_clarify["speech_text"])

    # 4. answer_node fallback / unsupported -> localized SPEAK
    ans_out = await answer_node(
        SessionState(intent_class="unsupported_sensitive", prefs=prefs)
    )
    d_ans = ans_out["directive"]
    assert d_ans["type"] == "SPEAK"
    assert d_ans["speech_text"] == d_ans["caption_text"]
    if lang != "en":
        assert _has_non_ascii(d_ans["speech_text"])
