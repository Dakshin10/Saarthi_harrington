"""Gemini as the primary target locator (D15): the server half.

The phone sends the whole redacted frame, with or without device candidates. Gemini answers with
a named target (name, type, description, normalized box, confidence) or named alternatives. Every
answer echoes the observation id and the SHA-256 of the analysed image. The provider is mocked:
nothing here reaches Google, and nothing here proves live Gemini behaviour.
"""

from __future__ import annotations

import base64
import hashlib
from typing import Any

from httpx import AsyncClient

from app.vision.gemini.client import MockGroundingProvider, MockGroundMode
from tests.vision import test_vision_ground as base
from tests.vision.test_vision_ground import FOUND, IMAGE_B64, ground, ready

client = base.client
settings = base.settings

IMAGE_SHA = hashlib.sha256(base64.b64decode(IMAGE_B64)).hexdigest()


def target(name: str, box: tuple[int, int, int, int], conf: float, **over: Any) -> dict[str, Any]:
    y0, x0, y1, x1 = box
    return {
        "name": name,
        "element_type": "icon_button",
        "description": f"{name} control",
        "box_2d": {"y_min": y0, "x_min": x0, "y_max": y1, "x_max": x1},
        "candidate_id": None,
        "confidence": conf,
        **over,
    }


async def test_unlabelled_icon_without_device_candidates_returns_name_and_box(
    client: AsyncClient, settings: Any
) -> None:
    reply = {**FOUND, "target": target("Wi-Fi icon", (120, 340, 210, 430), 0.96)}
    mock = MockGroundingProvider(MockGroundMode.REPLY, reply)
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, candidates=[])  # Gemini needs no device candidate
    assert r["status"] == "target_found" and mock.calls == 1
    t = r["target"]
    assert (t["name"], t["element_type"], t["description"]) == (
        "Wi-Fi icon",
        "icon_button",
        "Wi-Fi icon control",
    )
    assert t["bounding_box"] == {"y_min": 120, "x_min": 340, "y_max": 210, "x_max": 430}
    assert t["coordinate_space"] == "normalized_0_1000"
    assert t["confidence"] == 0.96
    assert t["candidate_id"] is None
    px = t["box_px_in_image"]  # over THIS image (360x768)
    assert px["left"] <= 122 and px["right"] >= 154 and px["top"] <= 93 and px["bottom"] >= 161
    assert r["requires_verification"] is True


async def test_every_answer_is_bound_to_observation_and_image(
    client: AsyncClient, settings: Any
) -> None:
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.REPLY, FOUND))
    r = await ground(client, headers, sid)
    assert r["observation_id"] == "obs-1"
    assert r["image_sha256"] == IMAGE_SHA
    # A refusal analysed no image, so it echoes no hash.
    refused = await ground(client, headers, sid, screen_policy=None)
    assert refused["status"] == "refused" and refused["image_sha256"] is None


async def test_runner_up_candidates_are_returned_and_validated(
    client: AsyncClient, settings: Any
) -> None:
    reply = {
        **FOUND,
        "alternatives": [
            target("Bluetooth icon", (120, 450, 210, 540), 0.4),
            target("Broken", (300, 0, 100, 50), 0.3),  # misordered: dropped, not repaired
        ],
    }
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.REPLY, reply))
    r = await ground(client, headers, sid)
    assert r["status"] == "target_found"
    assert [a["name"] for a in r["alternatives"]] == ["Bluetooth icon"]


async def test_ambiguous_answer_lists_named_alternatives(
    client: AsyncClient, settings: Any
) -> None:
    reply = {
        "status": "ambiguous",
        "screen_summary": "Two share buttons",
        "target": None,
        "alternatives": [
            target("Share icon (post)", (100, 800, 150, 860), 0.55),
            target("Share icon (story)", (600, 800, 650, 860), 0.52),
        ],
    }
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.REPLY, reply))
    r = await ground(client, headers, sid)
    assert r["status"] == "ambiguous" and r["target"] is None
    assert len(r["alternatives"]) == 2
    assert all(a["bounding_box"]["x_max"] == 860 for a in r["alternatives"])


async def test_invalid_coordinates_are_rejected_not_repaired(
    client: AsyncClient, settings: Any
) -> None:
    settings.vision_ground_cache_seconds = 0
    for bad in [(30, 850, 80, 1200), (80, 850, 30, 960), (0, 0, 1000, 1000), (30, 850, 32, 960)]:
        reply = {**FOUND, "target": target("Bad", bad, 0.95)}
        headers, sid = await ready(
            client, settings, MockGroundingProvider(MockGroundMode.REPLY, reply)
        )
        r = await ground(client, headers, sid)
        assert r["status"] == "analysis_failed", bad
        assert r["target"] is None


async def test_gemini_timeout_is_reported_for_local_fallback(
    client: AsyncClient, settings: Any
) -> None:
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.TIMEOUT))
    r = await ground(client, headers, sid, candidates=[])
    assert (r["status"], r["reason"]) == ("analysis_failed", "timeout")
    assert r["target"] is None  # never a fabricated box
