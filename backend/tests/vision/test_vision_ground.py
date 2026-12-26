"""POST /v1/sessions/{id}/vision/ground and /vision/research with a mocked Gemini provider.

Covers the privacy gate (provider never called on refusal), budgets, dedupe cache, provider
failures, missing configuration, and that /vision/select (local fallback path) is unaffected.
Images are SYNTHETIC minimal JPEG headers; no test reaches Google.
"""

from __future__ import annotations

import base64
import hashlib
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.db.database import init_db
from app.main import app
from app.vision.gemini import service as gemini_service
from app.vision.gemini.client import MockGroundingProvider, MockGroundMode, set_grounding_provider
from app.vision.provider import MockMode, MockVisionProvider, set_vision_provider

ENGINE_ID = "test-redactor"
ENGINE = f"{ENGINE_ID}@1#{'a' * 64}"


def jpeg(width: int, height: int) -> bytes:
    sof = (
        b"\xff\xc0\x00\x11\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    )
    return b"\xff\xd8" + sof + b"\xff\xd9"


IMAGE_B64 = base64.b64encode(jpeg(360, 768)).decode()
REDACTION: dict[str, Any] = {
    "engine_id": ENGINE_ID,
    "engine_version": "1",
    "model_sha256": "a" * 64,
    "verified": True,
    "ocr_lines_redacted": 3,
    "uncovered_text_ratio": 0.0,
    "redactor_version": "2",
    "mode": "private_values",
    "regions": [],
    "image_sha256": hashlib.sha256(base64.b64decode(IMAGE_B64)).hexdigest(),
    "observation_id": "obs-1",
}
ALLOW_POLICY: dict[str, Any] = {
    "policy_version": "2026-12-13",
    "decision": "ALLOW_CLOUD",
    "reasons": [],
    "private_value_lines": 0,
    "content_lines": 0,
    "kept_label_lines": 4,
}


def body(**over: Any) -> dict[str, Any]:
    b: dict[str, Any] = {
        "observation_id": "obs-1",
        "task_key": "task1",
        "task": "turn on captions",
        "step_goal": "Open the profile menu",
        "language": "en",
        "app_package": "com.example.video",
        "completed_steps": ["Opened the app"],
        "candidates": [{"id": "c1-v0", "mark": 1, "kind": "visual", "label": None}],
        "image_jpeg_base64": IMAGE_B64,
        "image_width": 360,
        "image_height": 768,
        "redaction": REDACTION,
        "screen_policy": ALLOW_POLICY,
    }
    b.update(over)
    return b


FOUND = {
    "status": "target_found",
    "screen_summary": "Video app home",
    "target": {
        "name": "Profile",
        "element_type": "icon_button",
        "description": "Profile picture, top right",
        "box_2d": {"y_min": 30, "x_min": 850, "y_max": 80, "x_max": 960},
        "candidate_id": "c1-v0",
        "confidence": 0.93,
    },
    "instruction": "Tap your picture at the top right.",
    "expected_next_state": "Account menu",
}


@pytest.fixture
def settings() -> Iterator[Any]:
    s = get_settings()
    keys = [
        "vision_cloud_enabled",
        "vision_redaction_engines_allowed",
        "vision_per_task",
        "vision_daily_per_install",
        "gemini_api_key",
        "gemini_search_enabled",
        "vision_ground_cache_seconds",
        "vision_groq_fallback_enabled",
    ]
    saved = {k: getattr(s, k) for k in keys}
    s.vision_groq_fallback_enabled = True  # these tests cover the stand-in; it is off by default
    s.vision_per_task = 50
    s.vision_daily_per_install = 500
    gemini_service.clear_cache()
    yield s
    for k, v in saved.items():
        setattr(s, k, v)
    set_grounding_provider(None)
    set_vision_provider(None)
    gemini_service.clear_cache()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def device(client: AsyncClient) -> tuple[dict[str, str], str]:
    reg = await client.post(
        "/v1/devices/register",
        json={
            "app_version": "0.1.0",
            "android_sdk": 34,
            "device_model": "Pixel 7",
            "locale": "en-IN",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}
    sess = await client.post(
        "/v1/sessions", headers=headers, json={"entry_point": "overlay_bubble"}
    )
    assert sess.status_code == 201
    return headers, sess.json()["session_id"]


async def consent(
    client: AsyncClient, headers: dict[str, str], granted: bool = True, version: str = "2026-12-13"
) -> None:
    r = await client.put(
        "/v1/vision/consent",
        headers=headers,
        json={"granted": granted, "disclosure_version": version},
    )
    assert r.status_code == 200


def enable(s: Any) -> None:
    s.vision_cloud_enabled = True
    s.vision_redaction_engines_allowed = ENGINE


async def ground(
    client: AsyncClient, headers: dict[str, str], sid: str, **over: Any
) -> dict[str, Any]:
    r = await client.post(f"/v1/sessions/{sid}/vision/ground", headers=headers, json=body(**over))
    assert r.status_code == 200, r.text
    return r.json()


async def ready(
    client: AsyncClient, settings: Any, mock: MockGroundingProvider
) -> tuple[dict[str, str], str]:
    set_grounding_provider(mock)
    enable(settings)
    headers, sid = await device(client)
    await consent(client, headers)
    return headers, sid


# ---- privacy gate --------------------------------------------------------------------------


async def test_refusals_never_reach_gemini(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, FOUND)
    set_grounding_provider(mock)
    headers, sid = await device(client)

    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"]) == ("refused", "cloud_vision_disabled")
    enable(settings)
    assert (await ground(client, headers, sid))["reason"] == "consent_required"
    await consent(client, headers)
    assert (await ground(client, headers, sid, sensitive_screen=True))[
        "reason"
    ] == "sensitive_screen"
    assert (await ground(client, headers, sid, secure_window=True))["reason"] == "sensitive_screen"
    unverified = {**REDACTION, "verified": False}
    assert (await ground(client, headers, sid, redaction=unverified))[
        "reason"
    ] == "redaction_unverified"
    settings.vision_redaction_engines_allowed = ""
    assert (await ground(client, headers, sid))["reason"] == "redaction_engine_not_allowed"
    settings.vision_redaction_engines_allowed = ENGINE
    bad = base64.b64encode(b"notjpeg").decode()
    assert (await ground(client, headers, sid, image_jpeg_base64=bad))["reason"] == "image_invalid"
    assert (await ground(client, headers, sid, image_width=361))["reason"] == "image_dimensions"
    assert mock.calls == 0


async def test_consent_to_older_disclosure_does_not_cover_gemini(
    client: AsyncClient, settings: Any
) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, FOUND)
    set_grounding_provider(mock)
    enable(settings)
    settings.gemini_search_enabled = True
    headers, sid = await device(client)
    await consent(client, headers, version="2026-12-09")  # text named Groq only
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"]) == ("refused", "consent_outdated")
    rr = await client.post(
        f"/v1/sessions/{sid}/vision/research",
        headers=headers,
        json={"task_key": "task1", "task": "captions", "app_name": "Video app"},
    )
    assert rr.json()["reason"] == "consent_outdated"
    assert mock.calls == 0 and mock.research_calls == 0
    await consent(client, headers)  # agrees to the current text
    assert (await ground(client, headers, sid))["status"] == "target_found"


async def test_unknown_session_and_bad_body(client: AsyncClient, settings: Any) -> None:
    headers, _ = await device(client)
    r = await client.post("/v1/sessions/nope/vision/ground", headers=headers, json=body())
    assert r.status_code == 404
    _, sid = await device(client)
    r = await client.post(f"/v1/sessions/{sid}/vision/ground", headers=headers, json=body(extra=1))
    assert r.status_code in (400, 404, 422)


# ---- happy path and validation ---------------------------------------------------------------


async def test_target_found_returns_validated_box(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, FOUND)
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid)
    assert r["status"] == "target_found" and r["observation_id"] == "obs-1"
    t = r["target"]
    assert t["coordinate_space"] == "normalized_0_1000"
    assert t["bounding_box"] == {"y_min": 30, "x_min": 850, "y_max": 80, "x_max": 960}
    assert t["box_px_in_image"] == {"left": 306, "top": 23, "right": 346, "bottom": 62}
    assert t["candidate_id"] == "c1-v0"
    assert r["instruction"] and r["requires_verification"] is True
    assert r["model"] == "mock-grounding" and r["image_width"] == 360
    assert "turn on captions" in mock.last_prompt


@pytest.mark.parametrize(
    ("payload", "status", "reason"),
    [
        ("not json at all", "analysis_failed", "malformed_response"),
        ({"status": "target_found", "screen_summary": "x"}, "analysis_failed", "missing_target"),
        (
            {
                **FOUND,
                "target": {
                    **FOUND["target"],
                    "box_2d": {"y_min": 0, "x_min": 0, "y_max": 5, "x_max": 2000},
                },
            },
            "analysis_failed",
            "box_out_of_range",
        ),
        (
            {**FOUND, "target": {**FOUND["target"], "confidence": 0.1}},
            "target_not_found",
            "low_confidence",
        ),
        ({"status": "ambiguous", "screen_summary": "two gears"}, "ambiguous", "model_ambiguous"),
        (
            {"status": "target_not_found", "screen_summary": "x"},
            "target_not_found",
            "model_not_found",
        ),
        (
            {"status": "unsafe_screen", "screen_summary": "x"},
            "unsafe_screen",
            "model_flagged_sensitive",
        ),
    ],
)
async def test_model_outcomes(
    client: AsyncClient, settings: Any, payload: Any, status: str, reason: str
) -> None:
    headers, sid = await ready(
        client, settings, MockGroundingProvider(MockGroundMode.REPLY, payload)
    )
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"]) == (status, reason)
    if status != "target_found":
        assert r["target"] is None


@pytest.mark.parametrize(
    ("mode", "reason"),
    [
        (MockGroundMode.TIMEOUT, "timeout"),
        (MockGroundMode.AUTH, "auth_failed"),
        (MockGroundMode.RATE_LIMIT, "rate_limited"),
        (MockGroundMode.SERVER, "provider_http_error"),
    ],
)
async def test_provider_failures_fail_safe(
    client: AsyncClient, settings: Any, mode: MockGroundMode, reason: str
) -> None:
    headers, sid = await ready(client, settings, MockGroundingProvider(mode))
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"], r["target"]) == ("analysis_failed", reason, None)


async def test_missing_api_key_reports_not_configured(client: AsyncClient, settings: Any) -> None:
    enable(settings)
    settings.gemini_api_key = ""
    set_grounding_provider(None)
    headers, sid = await device(client)
    await consent(client, headers)
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"]) == ("analysis_failed", "provider_not_configured")


async def test_identical_request_is_served_from_cache(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, FOUND)
    headers, sid = await ready(client, settings, mock)
    first = await ground(client, headers, sid)
    retry = await ground(client, headers, sid)  # the phone retries the same observation
    assert mock.calls == 1
    assert retry["cached"] is True and retry["observation_id"] == "obs-1"
    assert retry["target"] == first["target"]
    await ground(client, headers, sid, step_goal="Open settings")  # different step: new call
    assert mock.calls == 2


async def test_new_observation_never_reuses_cached_coordinates(
    client: AsyncClient, settings: Any
) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, FOUND)
    headers, sid = await ready(client, settings, mock)
    await ground(client, headers, sid)
    second = await ground(
        client,
        headers,
        sid,
        observation_id="obs-2",
        redaction={**REDACTION, "observation_id": "obs-2"},
    )
    # Same pixels, new observation: Gemini analyses it again; no cached box is replayed.
    assert mock.calls == 2
    assert second["cached"] is False and second["observation_id"] == "obs-2"


async def test_failures_are_not_cached(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.TIMEOUT)
    headers, sid = await ready(client, settings, mock)
    await ground(client, headers, sid)
    await ground(client, headers, sid)
    assert mock.calls == 2


async def test_budget_caps_calls(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, FOUND)
    headers, sid = await ready(client, settings, mock)
    settings.vision_per_task = 1
    settings.vision_ground_cache_seconds = 0
    await ground(client, headers, sid)
    obs2 = {**REDACTION, "observation_id": "obs-2"}
    r = await ground(client, headers, sid, observation_id="obs-2", redaction=obs2)
    assert (r["status"], r["reason"]) == ("refused", "budget_exhausted_task")
    assert mock.calls == 1


async def test_api_key_never_in_response(client: AsyncClient, settings: Any) -> None:
    settings.gemini_api_key = "test-key-SENTINEL-123"
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.AUTH))
    r = await client.post(f"/v1/sessions/{sid}/vision/ground", headers=headers, json=body())
    assert "SENTINEL" not in r.text


async def test_select_path_still_works_without_gemini(client: AsyncClient, settings: Any) -> None:
    set_grounding_provider(None)
    settings.gemini_api_key = ""
    set_vision_provider(MockVisionProvider(MockMode.FIRST))
    enable(settings)
    headers, sid = await device(client)
    await consent(client, headers)
    sel = {
        k: v
        for k, v in body().items()
        if k
        in {
            "observation_id",
            "task_key",
            "language",
            "image_jpeg_base64",
            "image_width",
            "image_height",
            "redaction",
            "screen_policy",
        }
    }
    sel.update(
        goal="Settings", candidates=[{"id": "c1-v0", "mark": 1, "kind": "visual", "label": None}]
    )
    r = await client.post(f"/v1/sessions/{sid}/vision/select", headers=headers, json=sel)
    assert r.status_code == 200 and r.json()["status"] == "selected"


# ---- research (Search grounding) -----------------------------------------------------------


RESEARCH = {
    "task_key": "task1",
    "task": "turn on captions",
    "app_name": "Video app",
    "language": "en",
}


async def research(client: AsyncClient, headers: dict[str, str], sid: str) -> dict[str, Any]:
    r = await client.post(f"/v1/sessions/{sid}/vision/research", headers=headers, json=RESEARCH)
    assert r.status_code == 200, r.text
    return r.json()


async def test_research_is_off_by_default_and_gated(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(
        research_text="Settings > Captions", research_sources=[("Help", "https://x.example")]
    )
    set_grounding_provider(mock)
    headers, sid = await device(client)
    assert (await research(client, headers, sid))["reason"] == "search_disabled"
    settings.gemini_search_enabled = True
    assert (await research(client, headers, sid))["reason"] == "cloud_vision_disabled"
    enable(settings)
    assert (await research(client, headers, sid))["reason"] == "consent_required"
    assert mock.research_calls == 0


async def test_research_returns_sourced_hint_only(client: AsyncClient, settings: Any) -> None:
    settings.gemini_search_enabled = True
    mock = MockGroundingProvider(
        research_text="Open Settings, then Captions.",
        research_sources=[
            ("Help centre", "https://support.example/captions"),
            ("bad", "javascript:alert(1)"),
        ],
    )
    headers, sid = await ready(client, settings, mock)
    r = await research(client, headers, sid)
    assert r["status"] == "ok" and r["hint"] == "Open Settings, then Captions."
    assert r["sources"] == [{"title": "Help centre", "uri": "https://support.example/captions"}]
    assert mock.calls == 0  # research never sends the screenshot


async def test_research_without_sources_is_dropped(client: AsyncClient, settings: Any) -> None:
    settings.gemini_search_enabled = True
    headers, sid = await ready(
        client, settings, MockGroundingProvider(research_text="Probably in settings.")
    )
    r = await research(client, headers, sid)
    assert (r["status"], r["reason"], r["hint"]) == ("failed", "no_sources", None)


async def test_research_provider_failure(client: AsyncClient, settings: Any) -> None:
    settings.gemini_search_enabled = True
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.RATE_LIMIT))
    r = await research(client, headers, sid)
    assert (r["status"], r["reason"]) == ("failed", "rate_limited")
