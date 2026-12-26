"""Tests for the intent-aware Gemini planner (RC1–RC3) and OCR flat-dir manifest helper."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.agent.nodes.intent_plan import (
    build_intent_plan_prompt,
    build_plan_from_intent_response,
    plan_intent_with_llm,
)
from app.agent.nodes.plan import plan_node
from app.agent.plan_choice import PlanCandidate
from app.agent.state import SessionState
from app.db.database import get_session_factory
from app.nav.memory import explore_page_now


@pytest.mark.asyncio
async def test_intent_planner_youtube_specific_query_replaces_generic_seed_route() -> None:
    """'Search MrBeast on YouTube' produces a structured Plan carrying 'MrBeast' with TYPE_TEXT."""
    async with get_session_factory()() as db:
        await explore_page_now(
            db,
            package="com.google.android.youtube",
            elements=[
                {"id": "e1", "role": "button", "text": "Home"},
                {"id": "e2", "role": "button", "text": "Shorts"},
            ],
            screen_signature="yt_home_thin",
            use_llm=False,
        )
        await db.commit()

    captured_prompts: list[str] = []

    fake_subtask_client = AsyncMock()
    fake_subtask_client.structured = AsyncMock(
        return_value={
            "has_unknown_gap": False,
            "confidence": 0.7,
            "steps": [
                {
                    "caption": "Tap Search",
                    "speech": "Tap Search.",
                    "target_label": "Search",
                    "action": "click",
                    "status": "KNOWN",
                },
                {
                    "caption": "Type MrBeast",
                    "speech": "Type MrBeast.",
                    "target_label": "MrBeast",
                    "action": "type",
                    "status": "KNOWN",
                },
            ],
        }
    )

    async def _fake_intent_structured(prompt: str, schema: dict, **kwargs):
        captured_prompts.append(prompt)
        return {
            "confidence": 0.91,
            "steps": [
                {
                    "action": "tap",
                    "target_label": "Search",
                    "alt_labels": ["Search YouTube"],
                    "type_text": None,
                    "caption": "Tap Search at the top",
                    "speech": "Tap the Search icon at the top.",
                    "why": "Opens the YouTube search bar.",
                },
                {
                    "action": "type",
                    "target_label": "Search YouTube",
                    "alt_labels": ["Search"],
                    "type_text": "MrBeast",
                    "caption": "Type MrBeast and tap search",
                    "speech": "Type MrBeast and tap search on the keyboard.",
                    "why": "Searches YouTube for MrBeast.",
                },
                {
                    "action": "tap",
                    "target_label": "MrBeast",
                    "alt_labels": ["Search"],
                    "type_text": None,
                    "caption": "Tap MrBeast in the results",
                    "speech": "Tap MrBeast from the results.",
                    "why": "Opens the MrBeast channel or video.",
                },
            ],
            "done_when": ["MrBeast", "Videos"],
        }

    fake_intent_client = AsyncMock()
    fake_intent_client.structured = AsyncMock(side_effect=_fake_intent_structured)

    seed_hints = [
        "Tap Search / Search YouTube",
        "Type your query yourself",
        "Tap the option you want",
    ]

    with (
        patch("app.nav.memory.get_llm_client", return_value=fake_subtask_client),
        patch("app.agent.nodes.intent_plan.get_llm_client", return_value=fake_intent_client),
        patch(
            "app.agent.nodes.plan.choose_plan",
            new=AsyncMock(
                return_value=(PlanCandidate("seed.yt.search", "Search", 0.5, False, ()), 1)
            ),
        ),
        patch(
            "app.agent.nodes.plan._route_hints",
            new=AsyncMock(return_value=seed_hints),
        ),
    ):
        out = await plan_node(
            SessionState(
                session_id="s_yt_mrbeast",
                transcript="Search MrBeast on YouTube",
                goal="search mrbeast on youtube",
                app="YouTube",
                device_apps=[
                    {"label": "YouTube", "package_name": "com.google.android.youtube"}
                ],
            )
        )

    assert out["plan_layer"] == "intent_planner"
    assert out["plan"] is not None
    assert out["high_level_plan"] == []
    # Seed route was passed as a non-binding prior, not returned verbatim.
    assert len(captured_prompts) == 1
    assert "Suggested route prior" in captured_prompts[0]
    assert "Type your query yourself" in captured_prompts[0]

    steps = out["plan"]["steps"]
    assert steps[0]["assist"]["type"] == "OPEN_APP"
    assert steps[0]["assist"]["package"] == "com.google.android.youtube"

    tap_search = steps[1]
    assert tap_search["action"] == "TAP"
    assert tap_search["target_spec"]["labels"] == ["Search", "Search YouTube"]
    # Tap step's expected_after carries the next step's target labels.
    assert tap_search["expected_after"]["any_of_labels"] == ["Search YouTube", "Search"]

    type_step = steps[2]
    assert type_step["action"] == "TYPE_TEXT"
    assert "MrBeast" in type_step["caption_text"]
    assert "MrBeast" in type_step["speech_text"]
    assert type_step["target_spec"]["roles"] == ["edit_text"]
    assert type_step["expected_after"]["type"] == "ANY_OF"
    post_options = type_step["expected_after"]["any_of"]
    assert post_options[0]["type"] == "TEXT_ENTERED"
    assert post_options[1]["any_of_labels"] == ["MrBeast"]

    last_step = steps[3]
    assert last_step["expected_after"]["any_of_labels"] == ["MrBeast", "Videos"]


@pytest.mark.asyncio
async def test_intent_planner_youtube_generic_search_without_phrase() -> None:
    """'help me search a video on YouTube' emits TYPE_TEXT with TEXT_ENTERED and no fake query."""
    fake_intent_client = AsyncMock()
    fake_intent_client.structured = AsyncMock(
        return_value={
            "confidence": 0.85,
            "steps": [
                {
                    "action": "tap",
                    "target_label": "Search",
                    "alt_labels": ["Search YouTube"],
                    "type_text": None,
                    "caption": "Tap Search at the top",
                    "speech": "Tap Search at the top.",
                    "why": "Opens the search bar.",
                },
                {
                    "action": "type",
                    "target_label": "Search YouTube",
                    "alt_labels": ["Search"],
                    "type_text": None,
                    "caption": "Type the video you want to watch",
                    "speech": "Type the name of the video you want to watch.",
                    "why": "Finds matching videos.",
                },
            ],
            "done_when": ["Search results"],
        }
    )

    with (
        patch("app.agent.nodes.intent_plan.get_llm_client", return_value=fake_intent_client),
        patch("app.agent.nodes.plan.plan_from_nav_kb", new=AsyncMock(return_value=None)),
        patch("app.agent.nodes.plan_candidates.search_task_memory", new=AsyncMock(return_value=[])),
    ):
        out = await plan_node(
            SessionState(
                session_id="s_yt_generic",
                transcript="help me search a video on YouTube",
                goal="search a video on youtube",
                app="YouTube",
                snapshot={"package": "com.google.android.youtube", "elements": []},
            )
        )

    assert out["plan_layer"] == "intent_planner"
    steps = out["plan"]["steps"]
    # Already inside YouTube -> no OPEN_APP step prepended.
    assert len(steps) == 2
    assert steps[0]["action"] == "TAP"
    assert steps[1]["action"] == "TYPE_TEXT"
    assert steps[1]["expected_after"]["type"] == "TEXT_ENTERED"
    assert "MrBeast" not in steps[1]["caption_text"]


@pytest.mark.asyncio
async def test_intent_planner_messaging_request_carries_contact_and_message() -> None:
    """Generic rule: messaging request preserves both recipient name and message text."""
    fake_intent_client = AsyncMock()
    fake_intent_client.structured = AsyncMock(
        return_value={
            "confidence": 0.9,
            "steps": [
                {
                    "action": "tap",
                    "target_label": "Search",
                    "alt_labels": ["Search chats"],
                    "type_text": None,
                    "caption": "Tap Search",
                    "speech": "Tap Search to find Ramesh.",
                    "why": "Finds Ramesh's chat.",
                },
                {
                    "action": "type",
                    "target_label": "Search",
                    "alt_labels": ["Search…"],
                    "type_text": "Ramesh",
                    "caption": "Type Ramesh",
                    "speech": "Type Ramesh.",
                    "why": "Shows Ramesh in the list.",
                },
                {
                    "action": "tap",
                    "target_label": "Ramesh",
                    "alt_labels": [],
                    "type_text": None,
                    "caption": "Tap Ramesh",
                    "speech": "Tap Ramesh to open the chat.",
                    "why": "Opens Ramesh's conversation.",
                },
                {
                    "action": "type",
                    "target_label": "Message",
                    "alt_labels": ["Type a message"],
                    "type_text": "I reached safely",
                    "caption": "Type I reached safely",
                    "speech": "Type I reached safely.",
                    "why": "Writes your message.",
                },
                {
                    "action": "tap",
                    "target_label": "Send",
                    "alt_labels": [],
                    "type_text": None,
                    "caption": "Tap Send",
                    "speech": "Tap Send to send the message.",
                    "why": "Sends your message to Ramesh.",
                },
            ],
            "done_when": ["I reached safely"],
        }
    )

    with (
        patch("app.agent.nodes.intent_plan.get_llm_client", return_value=fake_intent_client),
        patch("app.agent.nodes.plan.plan_from_nav_kb", new=AsyncMock(return_value=None)),
        patch("app.agent.nodes.plan_candidates.search_task_memory", new=AsyncMock(return_value=[])),
        patch("app.agent.nodes.plan.has_app_map", return_value=False),
        patch("app.agent.nodes.plan.rank_known_plans", return_value=[]),
    ):
        out = await plan_node(
            SessionState(
                session_id="s_wa_msg",
                transcript="Send I reached safely to Ramesh on WhatsApp",
                goal="send message to ramesh on whatsapp",
                app="WhatsApp",
            )
        )

    assert out["plan_layer"] == "intent_planner"
    steps = out["plan"]["steps"]
    type_steps = [s for s in steps if s["action"] == "TYPE_TEXT"]
    assert len(type_steps) == 2
    assert type_steps[0]["expected_after"]["any_of"][1]["any_of_labels"] == ["Ramesh"]
    assert type_steps[1]["expected_after"]["any_of"][1]["any_of_labels"] == ["I reached safely"]
    assert steps[-1]["target_spec"]["labels"] == ["Send"]
    assert steps[-1]["expected_after"]["any_of_labels"] == ["I reached safely"]


def test_intent_planner_vetoes_high_risk_step_and_checks_compatibility() -> None:
    """High-risk steps (payment / delete account) and incompatible apps are rejected."""
    vetoed = build_plan_from_intent_response(
        {
            "confidence": 0.9,
            "steps": [
                {
                    "action": "tap",
                    "target_label": "Delete account",
                    "alt_labels": [],
                    "type_text": None,
                    "caption": "Tap Delete account",
                    "speech": "Tap Delete account.",
                    "why": "Removes account.",
                }
            ],
            "done_when": ["Deleted"],
        },
        transcript="Delete my account on YouTube",
        goal="delete account",
        app_package="com.google.android.youtube",
    )
    assert vetoed is None

    incompatible = build_plan_from_intent_response(
        {
            "confidence": 0.9,
            "steps": [
                {
                    "action": "tap",
                    "target_label": "Search",
                    "alt_labels": [],
                    "type_text": None,
                    "caption": "Tap Search",
                    "speech": "Tap Search.",
                    "why": "Opens search.",
                }
            ],
            "done_when": ["Search"],
        },
        transcript="Search orders on WhatsApp Business",
        goal="search orders",
        app_package="com.whatsapp",
    )
    assert incompatible is None


def test_build_intent_plan_prompt_includes_priors() -> None:
    prompt = build_intent_plan_prompt(
        transcript="Search MrBeast on YouTube",
        goal="search mrbeast",
        app_package="com.google.android.youtube",
        app_name="YouTube",
        language="en",
        graph_summary="APP: com.google.android.youtube\nELEM [home] Shorts",
        seed_hints=["Tap Search / Search YouTube", "Type your query yourself"],
    )
    assert "Search MrBeast on YouTube" in prompt
    assert "Known app memory (non-binding prior)" in prompt
    assert "Suggested route prior" in prompt


@pytest.mark.asyncio
async def test_intent_planner_strips_redundant_open_app_step() -> None:
    fake_client = AsyncMock()
    fake_client.structured = AsyncMock(
        return_value={
            "confidence": 0.88,
            "steps": [
                {
                    "action": "tap",
                    "target_label": "YouTube",
                    "alt_labels": [],
                    "type_text": None,
                    "caption": "Open YouTube",
                    "speech": "Open YouTube.",
                    "why": "Opens the app.",
                },
                {
                    "action": "tap",
                    "target_label": "Search",
                    "alt_labels": [],
                    "type_text": None,
                    "caption": "Tap Search",
                    "speech": "Tap Search.",
                    "why": "Opens search.",
                },
            ],
            "done_when": ["Search"],
        }
    )
    with patch("app.agent.nodes.intent_plan.get_llm_client", return_value=fake_client):
        outcome = await plan_intent_with_llm(
            transcript="Search on YouTube",
            goal="search on youtube",
            app_package="com.google.android.youtube",
            app_name="YouTube",
            current_package="com.google.android.youtube",
        )
    assert outcome is not None
    assert len(outcome.plan.steps) == 1
    assert outcome.plan.steps[0].target_spec.labels == ["Search"]


def test_ocr_flat_dir_manifest_generator_matches_android_schema(tmp_path: Path) -> None:
    """Flat-dir manifest CLI emits schema_version=1, runtime='ncnn', sha256, bytes, and URL."""
    import importlib.util
    import sys

    repo_root = Path(__file__).resolve().parents[3]
    script_path = repo_root / "tools" / "ocr" / "convert_ppocrv5.py"
    spec = importlib.util.spec_from_file_location("convert_ppocrv5", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["convert_ppocrv5"] = mod
    spec.loader.exec_module(mod)

    staged = tmp_path / "paddle3.0.0-v5-fp16"
    staged.mkdir()
    (staged / "PP-OCRv5_mobile_det.param").write_bytes(b"det-param")
    (staged / "PP-OCRv5_mobile_det.bin").write_bytes(b"det-bin-bytes")
    (staged / "en_PP-OCRv5_mobile_rec.param").write_bytes(b"en-param")
    (staged / "en_PP-OCRv5_mobile_rec.bin").write_bytes(b"en-bin")
    (staged / "en_PP-OCRv5_mobile_rec.dict.txt").write_text("a\nb\n", encoding="utf-8")

    rc = mod.main(
        [
            "--from-flat-dir",
            str(staged),
            "--model-base-url",
            "http://127.0.0.1:8030",
            "--allow-localhost-http",
        ]
    )
    assert rc == 0

    manifest = json.loads((staged / "ocr_models.manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == 1
    assert manifest["runtime"] == "ncnn"
    assert len(manifest["files"]) == 5
    ids = {f["id"] for f in manifest["files"]}
    assert ids == {
        "PP-OCRv5_mobile_det.param",
        "PP-OCRv5_mobile_det.bin",
        "en_PP-OCRv5_mobile_rec.param",
        "en_PP-OCRv5_mobile_rec.bin",
        "en_PP-OCRv5_mobile_rec.dict",
    }
    for entry in manifest["files"]:
        assert entry["version"] == "paddle3.0.0-v5-fp16"
        assert entry["url"].startswith("http://127.0.0.1:8030/")
        assert len(entry["sha256"]) == 64
        assert entry["bytes"] > 0
