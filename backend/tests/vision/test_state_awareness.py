"""State-aware Gemini grounding: desired state vs observed state, outcomes, gestures, image proof.

Model replies are SYNTHETIC (mocked). These tests prove the server's contract and safety gate,
not live Gemini quality. No test reaches Google.
"""

from __future__ import annotations

import base64
import hashlib
import json
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import AsyncClient

from app.core.config import Settings
from app.vision.gemini import analyzer, prompts
from app.vision.gemini.client import (
    GeminiHydrogenProvider,
    GroundingProviderError,
    MockGroundingProvider,
    MockGroundMode,
)
from app.vision.gemini.schemas import GroundRequest
from tests.vision import test_vision_ground as base
from tests.vision.test_vision_ground import IMAGE_B64, REDACTION, body, ground, ready

# Shared fixtures, re-exported so pytest finds them by name in this module.
client = base.client
settings = base.settings

JPEG = bytes.fromhex("ffd8ffe0") + b"synthetic-jpeg"
TILE = {"y_min": 120, "x_min": 340, "y_max": 210, "x_max": 430}


def target(name: str = "Flashlight", element_type: str = "toggle", **over: Any) -> dict[str, Any]:
    t = {
        "name": name,
        "element_type": element_type,
        "description": f"{name} control in Quick Settings",
        "box_2d": TILE,
        "candidate_id": None,
        "confidence": 0.96,
    }
    t.update(over)
    return t


def state(observed: str, conf: float = 0.95, evidence: list[str] | None = None, holds: bool = True):
    return {
        "subject": "Flashlight",
        "target_holds_state": holds,
        "observed_state": observed,
        "state_confidence": conf,
        "evidence": ["Tile is highlighted", "Label reads On"] if evidence is None else evidence,
    }


def reply(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "status": "target_found",
        "screen_summary": "Expanded Quick Settings panel",
        "understood_goal": "Turn on flashlight",
        "desired_state": "ON",
        "next_action": "TAP",
        "outcome": "ACTION_REQUIRED",
        "target": target(),
        "state_assessment": state("OFF"),
        "instruction": "Tap the flashlight tile near the top.",
        "expected_next_state": "Flashlight tile lit",
    }
    data.update(over)
    return data


def already(observed: str, desired: str, **over: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "status": "target_not_found",
        "desired_state": desired,
        "next_action": "NONE",
        "outcome": "ALREADY_SATISFIED",
        "task_complete": True,
        "state_assessment": state(observed),
        "instruction": "Your flashlight is already switched on.",
    }
    fields.update(over)
    return reply(**fields)


def run(payload: dict[str, Any]) -> analyzer.Analysis:
    return analyzer.analyze(
        json.dumps(payload),
        submitted_ids=set(),
        image_width=720,
        image_height=1600,
        min_confidence=0.5,
        min_state_confidence=0.8,
    )


def no_tap(r: analyzer.Analysis) -> None:
    assert r.target is None and r.alternatives == [] and r.next_action != "TAP"
    assert r.status != "target_found"


# ---- state awareness (24-34) ---------------------------------------------------------------


def test_flashlight_already_on_is_satisfied_without_a_tap() -> None:
    r = run(already("ON", "ON"))
    no_tap(r)
    assert (r.status, r.reason, r.outcome) == (
        "target_not_found",
        "already_satisfied",
        "ALREADY_SATISFIED",
    )
    assert r.task_complete and not r.requires_user_action
    assert r.instruction == "Your flashlight is already switched on."
    # The control that was read is reported for evidence only, never as a tap target.
    assert r.state_target is not None and r.state_target.name == "Flashlight"
    assert r.state_assessment is not None and r.state_assessment.observed_state == "ON"


def test_flashlight_off_returns_the_tile_to_tap() -> None:
    r = run(reply())
    assert (r.status, r.outcome, r.next_action) == ("target_found", "ACTION_REQUIRED", "TAP")
    assert r.requires_user_action and not r.task_complete
    assert r.target is not None and r.target.name == "Flashlight"
    assert (r.target.bounding_box.y_min, r.target.bounding_box.x_max) == (120, 430)
    assert r.desired_state == "ON" and r.state_assessment.observed_state == "OFF"  # type: ignore[union-attr]


def test_off_request_when_already_off_is_satisfied() -> None:
    r = run(already("OFF", "OFF", understood_goal="Turn off flashlight"))
    no_tap(r)
    assert r.outcome == "ALREADY_SATISFIED" and r.desired_state == "OFF"


@pytest.mark.parametrize(
    ("subject", "desired", "observed"),
    [
        ("Wi-Fi", "ON", "ON"),
        ("Bluetooth", "ON", "ON"),
        ("Battery Saver", "ON", "ON"),
        ("Bluetooth", "OFF", "OFF"),
    ],
)
def test_settings_already_in_wanted_state(subject: str, desired: str, observed: str) -> None:
    r = run(already(observed, desired, target=target(subject)))
    no_tap(r)
    assert r.outcome == "ALREADY_SATISFIED" and r.state_target.name == subject  # type: ignore[union-attr]


def test_wifi_disabled_points_at_the_switch() -> None:
    r = run(
        reply(
            understood_goal="Turn on Wi-Fi",
            target=target("Wi-Fi switch", "toggle"),
            state_assessment=state("OFF", evidence=["Switch knob on the left", "Text says Off"]),
        )
    )
    assert r.status == "target_found" and r.target.name == "Wi-Fi switch"  # type: ignore[union-attr]


def test_font_size_already_satisfies_request() -> None:
    r = run(
        already(
            "UNKNOWN",
            "NONE",
            understood_goal="Make the text bigger",
            target=target("Font size slider", "other"),
            state_assessment={
                "subject": "Font size",
                "observed_state": "UNKNOWN",
                "state_confidence": 0.9,
                "evidence": ["Slider is at the right end", "Preview text is largest"],
            },
        )
    )
    no_tap(r)
    assert r.outcome == "ALREADY_SATISFIED" and r.task_complete


def test_conflicting_state_evidence_becomes_unknown_and_never_a_tap() -> None:
    # The model asks for a tap on a switch it also says is already ON: self-contradiction.
    r = run(reply(state_assessment=state("ON")))
    no_tap(r)
    assert (r.reason, r.outcome) == ("state_conflict", "NEEDS_CLARIFICATION")
    assert r.state_assessment is not None and r.state_assessment.observed_state == "UNKNOWN"
    assert not r.task_complete


@pytest.mark.parametrize("element_type", ["toggle", "checkbox", "icon_button", "button"])
@pytest.mark.parametrize("desired", ["ON", "OFF"])
def test_tap_never_suggested_when_requested_state_already_holds(
    element_type: str, desired: str
) -> None:
    # A QS tile is often a plain button: target_holds_state marks it as the stateful control.
    r = run(
        reply(
            desired_state=desired,
            target=target(element_type=element_type),
            state_assessment=state(desired, holds=True),
        )
    )
    no_tap(r)


def test_navigation_target_is_not_blocked_by_the_settings_state() -> None:
    # A "Settings" icon on the way to Wi-Fi does not hold the Wi-Fi state.
    r = run(
        reply(
            target=target("Settings icon", "icon_button"),
            state_assessment=state("OFF", holds=False),
        )
    )
    assert r.status == "target_found"


@pytest.mark.parametrize(
    "assessment",
    [
        state("ON", conf=0.5),  # not confident
        state("ON", evidence=[]),  # no evidence
        state("UNKNOWN"),
        None,
    ],
)
def test_completion_requires_observed_evidence(assessment: dict[str, Any] | None) -> None:
    r = run(already("ON", "ON", state_assessment=assessment))
    no_tap(r)
    assert not r.task_complete
    assert (r.reason, r.outcome) == ("state_unverified", "NEEDS_CLARIFICATION")


def test_unconfident_reading_is_reported_as_unknown() -> None:
    r = run(reply(state_assessment=state("OFF", conf=0.4)))
    assert r.state_assessment is not None and r.state_assessment.observed_state == "UNKNOWN"
    assert r.state_assessment.state_confidence == 0.4


def test_verified_complete_after_the_user_acted() -> None:
    r = run(already("ON", "ON", outcome="VERIFIED_COMPLETE"))
    assert (r.reason, r.outcome, r.task_complete) == ("task_complete", "VERIFIED_COMPLETE", True)


def test_greyed_out_control_is_blocked() -> None:
    r = run(reply(state_assessment=state("DISABLED", evidence=["Tile is greyed out"])))
    no_tap(r)
    assert r.outcome == "BLOCKED" and r.reason == "control_unavailable"


def test_clarification_question_is_passed_on() -> None:
    r = run(
        reply(
            status="target_not_found",
            target=None,
            outcome="NEEDS_CLARIFICATION",
            next_action="NONE",
            instruction="Do you mean the torch, or the camera flash?",
        )
    )
    no_tap(r)
    assert r.outcome == "NEEDS_CLARIFICATION"
    assert r.instruction == "Do you mean the torch, or the camera flash?"


# ---- navigation (13-16) ------------------------------------------------------------------


def test_closed_quick_settings_asks_for_a_swipe_not_a_box() -> None:
    r = run(
        reply(
            status="target_not_found",
            screen_summary="Home screen",
            next_action="SWIPE_DOWN_FROM_TOP",
            target=None,
            state_assessment=state("UNKNOWN"),
            instruction="Swipe down from the top of the screen.",
        )
    )
    no_tap(r)
    assert (r.reason, r.next_action, r.outcome) == (
        "gesture_required",
        "SWIPE_DOWN_FROM_TOP",
        "ACTION_REQUIRED",
    )
    assert r.requires_user_action and r.instruction == "Swipe down from the top of the screen."


def test_gesture_reply_never_carries_a_box_even_if_the_model_sent_one() -> None:
    r = run(reply(next_action="SWIPE_LEFT", target=target("Next page")))
    no_tap(r)
    assert r.next_action == "SWIPE_LEFT"


def test_open_quick_settings_goes_straight_to_the_tile() -> None:
    r = run(reply(screen_summary="Quick Settings already expanded"))
    assert r.status == "target_found" and r.next_action == "TAP"


def test_missing_tile_replans_to_another_page() -> None:
    r = run(
        reply(
            status="target_not_found",
            target=None,
            next_action="SWIPE_LEFT",
            state_assessment=state("UNKNOWN"),
            instruction="Swipe left on the tiles to see more.",
        )
    )
    assert (r.reason, r.next_action) == ("gesture_required", "SWIPE_LEFT")


# ---- intent and task context (10, 12) ------------------------------------------------------


def _req(**over: Any) -> GroundRequest:
    data: dict[str, Any] = {
        "observation_id": "obs-1",
        "task_key": "t1",
        "task": "Help me turn on my flashlight",
        "step_goal": "Flashlight",
        "completed_steps": ["Opened Quick Settings"],
        "image_jpeg_base64": IMAGE_B64,
        "image_width": 360,
        "image_height": 768,
        "redaction": REDACTION,
    }
    data.update(over)
    return GroundRequest.model_validate(data)


def test_prompt_carries_goal_step_context_and_state_rules() -> None:
    p = prompts.ground_prompt(_req())
    assert "Help me turn on my flashlight" in p
    assert "Current step: Flashlight" in p
    assert "Already done: Opened Quick Settings" in p
    # Outcome over keywords: flashlight is the torch, never the Camera app.
    assert "does not mean opening the Camera app" in p
    assert "NEVER ask them to tap a switch or tile that is already in the" in p
    assert "Colour alone is not proof" in p


# ---- image transmission (1-6) --------------------------------------------------------------


class _Models:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        usage = SimpleNamespace(
            prompt_token_count=1, candidates_token_count=1, thoughts_token_count=0
        )
        return SimpleNamespace(text=json.dumps(reply()), usage_metadata=usage, candidates=[])


def _provider(model: str = "gemini-4-hydrogen") -> tuple[GeminiHydrogenProvider, _Models]:
    models = _Models()
    s = Settings(gemini_api_key="test-key-not-real", gemini_model=model)  # type: ignore[call-arg]
    return GeminiHydrogenProvider(s, SimpleNamespace(aio=SimpleNamespace(models=models))), models


async def test_provider_sends_the_actual_image_bytes_with_jpeg_mime() -> None:
    provider, models = _provider()
    await provider.ground("prompt", JPEG)
    contents = models.calls[0]["contents"]
    assert contents[0].inline_data.data == JPEG  # the exact bytes, not a description
    assert contents[0].inline_data.mime_type == "image/jpeg"
    assert contents[1] == "prompt"
    assert models.calls[0]["model"] == "gemini-4-hydrogen"


async def test_configured_model_is_used_without_substitution() -> None:
    provider, models = _provider("gemini-4-hydrogen-preview-test")
    r = await provider.ground("p", JPEG)
    assert models.calls[0]["model"] == "gemini-4-hydrogen-preview-test" == r.model


@pytest.mark.parametrize("image", [b"", b"not a jpeg", b"\x89PNG\r\n\x1a\n"])
async def test_missing_or_non_jpeg_image_never_reaches_gemini(image: bytes) -> None:
    provider, models = _provider()
    with pytest.raises(GroundingProviderError) as e:
        await provider.ground("p", image)
    assert e.value.reason == "image_missing"
    assert models.calls == []


async def test_route_forwards_the_exact_image_and_returns_state(
    client: AsyncClient, settings: Any
) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, already("ON", "ON"))
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, task="Help me turn on my flashlight")
    sent = base64.b64decode(IMAGE_B64)
    assert mock.calls == 1
    assert mock.last_image_sha256 == hashlib.sha256(sent).hexdigest() == r["image_sha256"]
    assert mock.last_image_bytes == len(sent)
    assert (r["image_width"], r["image_height"]) == (360, 768)
    assert "Help me turn on my flashlight" in mock.last_prompt
    assert (r["status"], r["outcome"], r["task_complete"]) == (
        "target_not_found",
        "ALREADY_SATISFIED",
        True,
    )
    assert r["target"] is None and r["state_target"]["name"] == "Flashlight"
    assert r["state_assessment"]["observed_state"] == "ON"
    assert r["requires_user_action"] is False and r["next_action"] == "NONE"


async def test_route_rejects_a_request_without_an_image(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, reply())
    headers, sid = await ready(client, settings, mock)
    for bad in ({"image_jpeg_base64": ""}, {"image_jpeg_base64": None}):
        resp = await client.post(
            f"/v1/sessions/{sid}/vision/ground", headers=headers, json=body(**bad)
        )
        assert resp.status_code == 400  # request validation error, before any provider call
    assert mock.calls == 0


async def test_gemini_failure_is_reported_never_a_fabricated_analysis(
    client: AsyncClient, settings: Any
) -> None:
    mock = MockGroundingProvider(MockGroundMode.TIMEOUT)
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"]) == ("analysis_failed", "timeout")
    assert r["target"] is None and r["state_assessment"] is None and r["outcome"] is None
    assert r["model"] is None
