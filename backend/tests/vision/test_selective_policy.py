"""Selective Cloud Vision: the server side of the per-screen policy (16-case matrix, server half).

The phone classifies each screen; the server never takes that on trust. These tests pin:
- ordinary screens (Settings, Wi-Fi, browser, social, shopping, banking dashboard) are accepted
  whatever the app package: there is no app-level block on the server;
- BLOCK_CLOUD / LOCAL_ONLY_UNCERTAIN / inconsistent policies are refused before any provider call;
- the redaction report must be an exact registered engine token, bound to this observation and
  these bytes, and its declared fills must be dark in the decoded JPEG pixels;
- no state carries between screens: a refused sensitive screen does not stop the next one.

Images are SYNTHETIC (drawn with Pillow); the Gemini provider is mocked; no test reaches Google.
"""

from __future__ import annotations

import base64
import hashlib
import io
from typing import Any

import pytest
from httpx import AsyncClient
from PIL import Image, ImageDraw

from app.core.config import get_settings
from app.vision import policy, redaction_verify
from app.vision.gemini.client import MockGroundingProvider, MockGroundMode
from app.vision.provider import MockMode, MockVisionProvider, set_vision_provider
from app.vision.schemas import RedactionAttestation, ScreenPolicy
from tests.vision import test_vision_ground as base
from tests.vision.test_vision_ground import (
    ALLOW_POLICY,
    ENGINE,
    ENGINE_ID,
    FOUND,
    REDACTION,
    body,
    ground,
    ready,
)

# Shared fixtures, re-exported so pytest finds them by name in this module.
client = base.client
settings = base.settings

W, H = 360, 768
AFTER_POLICY: dict[str, Any] = {
    "policy_version": "2026-12-13",
    "decision": "ALLOW_AFTER_REDACTION",
    "reasons": ["private_values_redacted", "content_text_redacted"],
    "private_value_lines": 2,
    "content_lines": 1,
    "kept_label_lines": 3,
}
FILLS = [(40, 200, 220, 236), (40, 300, 260, 336)]


def screen_jpeg(
    fills: list[tuple[int, int, int, int]] | None = None,
    marks: list[tuple[int, int, int, int]] | None = None,
    quality: int = 40,
) -> bytes:
    """A SYNTHETIC redacted crop: a button, an icon, solid-filled value lines, optional marks."""
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((30, 80, 230, 140), fill=(200, 200, 200))
    d.rectangle((50, 100, 120, 120), fill=(32, 32, 32))  # "Accounts" label stays readable
    d.rectangle((280, 600, 330, 650), fill=(32, 32, 32))  # icon
    for left, top, right, bottom in FILLS if fills is None else fills:
        d.rectangle((left, top, right - 1, bottom - 1), fill=(0, 0, 0))
    for left, top, right, bottom in marks or []:
        d.rectangle((left, top, right - 1, bottom - 1), outline=(212, 155, 40), width=3)
        d.rectangle((left, top, left + 30, top + 26), fill=(212, 155, 40))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def bound(jpeg: bytes, **over: Any) -> dict[str, Any]:
    """Request overrides for [jpeg] with provenance bound to its bytes."""
    red = {
        **REDACTION,
        "image_sha256": hashlib.sha256(jpeg).hexdigest(),
        "regions": [list(r) for r in FILLS],
        **over.pop("redaction", {}),
    }
    return {
        "image_jpeg_base64": base64.b64encode(jpeg).decode(),
        "image_width": W,
        "image_height": H,
        "redaction": red,
        "screen_policy": over.pop("screen_policy", AFTER_POLICY),
        **over,
    }


def found_mock(candidate_id: str = "c1-v0") -> MockGroundingProvider:
    target = {**FOUND["target"], "candidate_id": candidate_id}  # type: ignore[dict-item]
    return MockGroundingProvider(MockGroundMode.REPLY, {**FOUND, "target": target})


# ---- 1-6: ordinary screens are accepted; the app package never decides ---------------------------

ORDINARY = [
    ("com.android.settings", "turn on wifi", ["Network & internet", "Passwords & accounts"]),
    ("com.android.settings", "connect to wifi", ["Wi-Fi", "Add network"]),
    ("com.android.chrome", "open the news", ["Top stories", "Sign in"]),
    ("com.instagram.android", "see my profile", ["Home", "Profile"]),
    ("in.amazon.mShop.android.shopping", "find earbuds", ["Add to Cart", "Buy Now"]),
    ("com.snapwork.hdfc", "check my balance", ["Accounts", "View statement"]),
]


@pytest.mark.parametrize(("package", "task", "labels"), ORDINARY)
async def test_ordinary_screens_are_sent_whatever_the_app(
    client: AsyncClient, settings: Any, package: str, task: str, labels: list[str]
) -> None:
    mock = found_mock("c0")
    headers, sid = await ready(client, settings, mock)
    cands = [
        {"id": f"c{i}", "mark": i + 1, "kind": "accessibility", "label": label}
        for i, label in enumerate(labels)
    ]
    r = await ground(
        client,
        headers,
        sid,
        app_package=package,
        task=task,
        candidates=cands,
        **bound(screen_jpeg()),
    )
    assert r["status"] == "target_found", r
    assert mock.calls == 1


async def test_allow_cloud_without_regions_is_sent(client: AsyncClient, settings: Any) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, screen_policy=ALLOW_POLICY)
    assert r["status"] == "target_found" and mock.calls == 1


# ---- 7-12: sensitive, uncertain or inconsistent screens are refused before the provider ----------

BLOCKED = [
    ({"decision": "BLOCK_CLOUD", "reasons": ["password_field"]}, "screen_blocked"),
    ({"decision": "BLOCK_CLOUD", "reasons": ["otp_entry"]}, "screen_blocked"),
    ({"decision": "BLOCK_CLOUD", "reasons": ["pin_entry"]}, "screen_blocked"),
    ({"decision": "BLOCK_CLOUD", "reasons": ["payment_authorisation"]}, "screen_blocked"),
    ({"decision": "BLOCK_CLOUD", "reasons": ["auth_entry"]}, "screen_blocked"),
    ({"decision": "LOCAL_ONLY_UNCERTAIN", "reasons": ["ocr_failed"]}, "screen_uncertain"),
    # The phone said ALLOW but listed a blocking or unknown reason: not trusted.
    ({"decision": "ALLOW_CLOUD", "reasons": ["password_field"]}, "screen_policy_inconsistent"),
    ({"decision": "ALLOW_CLOUD", "reasons": ["made_up_reason"]}, "screen_policy_inconsistent"),
    ({"decision": "ALLOW_CLOUD", "private_value_lines": 2}, "screen_policy_inconsistent"),
    ({"decision": "ALLOW_AFTER_REDACTION"}, "screen_policy_inconsistent"),
    ({"policy_version": "1999-01-01"}, "screen_policy_version"),
]


@pytest.mark.parametrize(("change", "reason"), BLOCKED)
async def test_sensitive_or_inconsistent_screens_never_reach_the_provider(
    client: AsyncClient, settings: Any, change: dict[str, Any], reason: str
) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, screen_policy={**ALLOW_POLICY, **change})
    assert (r["status"], r["reason"]) == ("refused", reason)
    assert mock.calls == 0


async def test_missing_screen_policy_is_refused(client: AsyncClient, settings: Any) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, screen_policy=None)
    assert r["reason"] == "screen_policy_missing" and mock.calls == 0


def _label(text: str) -> dict[str, Any]:
    return {"candidates": [{"id": "c1", "mark": 1, "kind": "accessibility", "label": text}]}


@pytest.mark.parametrize(
    "over",
    [
        _label("Enter OTP"),
        _label("Password"),
        {"step_goal": "Enter UPI PIN"},
        {"step_goal": "Pay now"},
    ],
)
async def test_server_screens_labels_itself(
    client: AsyncClient, settings: Any, over: dict[str, Any]
) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, **over)
    assert r["reason"] == "screen_sensitive_context" and mock.calls == 0


async def test_users_own_words_are_not_screened(client: AsyncClient, settings: Any) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, task="help me change my wifi password")
    assert r["status"] == "target_found" and mock.calls == 1


# ---- 13: redaction provenance and pixels ---------------------------------------------------------


@pytest.mark.parametrize(
    ("jpeg_kwargs", "red_over", "reason"),
    [
        ({"fills": []}, {}, "redaction_not_applied"),  # declared but never filled
        ({"marks": [(30, 190, 240, 250)]}, {}, "redaction_not_applied"),  # mark over a fill
        ({}, {"image_sha256": "0" * 64}, "redaction_binding_mismatch"),
        ({}, {"observation_id": "obs-other"}, "redaction_binding_mismatch"),
        ({}, {"regions": [[0, 0, W + 10, 20]]}, "redaction_regions_invalid"),
        ({}, {"regions": [[40, 200, 43, 203]]}, "redaction_unverifiable"),  # too thin to read
        ({}, {"regions": []}, "redaction_regions_missing"),  # private values, no fills
        ({}, {"mode": "all_text"}, "redaction_mode_mismatch"),
        ({}, {"redactor_version": "1"}, "redactor_version_not_allowed"),
        ({}, {"engine_version": "2"}, "redaction_engine_not_allowed"),
        ({}, {"model_sha256": "b" * 64}, "redaction_engine_not_allowed"),
        ({}, {"verified": False}, "redaction_unverified"),
    ],
)
async def test_redaction_failures_block_the_screenshot(
    client: AsyncClient,
    settings: Any,
    jpeg_kwargs: dict[str, Any],
    red_over: dict[str, Any],
    reason: str,
) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, **bound(screen_jpeg(**jpeg_kwargs), redaction=red_over))
    assert (r["status"], r["reason"]) == ("refused", reason)
    assert mock.calls == 0


async def test_old_client_report_without_provenance_is_refused(
    client: AsyncClient, settings: Any
) -> None:
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    keys = ("engine_id", "verified", "ocr_lines_redacted", "uncovered_text_ratio")
    v1 = {k: REDACTION[k] for k in keys}
    r = await ground(client, headers, sid, redaction={**v1, "redactor_version": "1"})
    assert r["reason"] == "redaction_provenance_missing" and mock.calls == 0


def test_allowlist_needs_the_exact_token() -> None:
    s = get_settings()
    saved = s.vision_redaction_engines_allowed
    try:
        att = RedactionAttestation.model_validate(REDACTION)
        s.vision_redaction_engines_allowed = ENGINE_ID  # a bare id is never enough
        assert policy.redaction_refusal(att, s) == "redaction_engine_not_allowed"
        s.vision_redaction_engines_allowed = f" junk , {ENGINE} "
        assert policy.redaction_refusal(att, s) is None
        s.vision_redaction_engines_allowed = ""
        assert policy.redaction_refusal(att, s) == "redaction_engine_not_allowed"
    finally:
        s.vision_redaction_engines_allowed = saved


def test_pixel_check_tolerates_jpeg_at_every_phone_quality_step() -> None:
    s = get_settings()
    for q in (80, 65, 50, 40):
        jpeg = screen_jpeg(quality=q)
        att = RedactionAttestation.model_validate(
            {**REDACTION, "image_sha256": hashlib.sha256(jpeg).hexdigest(), "regions": FILLS}
        )
        assert redaction_verify.binding_refusal(jpeg, att, W, H, s) is None, q


def test_screen_policy_rules_directly() -> None:
    s = get_settings()
    assert policy.screen_policy_refusal(ScreenPolicy.model_validate(AFTER_POLICY), s) is None
    no_reason = ScreenPolicy.model_validate({**AFTER_POLICY, "reasons": []})
    assert policy.screen_policy_refusal(no_reason, s) == "screen_policy_inconsistent"
    assert policy.context_refusal(["Passwords & accounts", "Network & internet"]) is None
    assert policy.context_refusal(["Enter the OTP"]) == "screen_sensitive_context"


# ---- 14: Gemini timeout -> the phone falls back to Groq selection --------------------------------


async def test_gemini_timeout_reports_timeout_and_select_still_serves(
    client: AsyncClient, settings: Any
) -> None:
    headers, sid = await ready(client, settings, MockGroundingProvider(MockGroundMode.TIMEOUT))
    r = await ground(client, headers, sid)
    assert (r["status"], r["reason"]) == ("analysis_failed", "timeout")  # phone FALLBACK_REASONS
    set_vision_provider(MockVisionProvider(MockMode.FIRST))
    keep = {
        "observation_id",
        "task_key",
        "language",
        "image_jpeg_base64",
        "image_width",
        "image_height",
        "redaction",
        "screen_policy",
    }
    sel = {k: v for k, v in body().items() if k in keep}
    sel.update(goal="Settings", candidates=[{"id": "c1-v0", "mark": 1, "kind": "visual"}])
    resp = await client.post(f"/v1/sessions/{sid}/vision/select", headers=headers, json=sel)
    assert resp.json()["status"] == "selected"


# ---- 15-16: no state carries between screens -----------------------------------------------


async def test_sensitive_screen_after_normal_then_normal_again(
    client: AsyncClient, settings: Any
) -> None:
    settings.vision_ground_cache_seconds = 0
    mock = found_mock()
    headers, sid = await ready(client, settings, mock)
    assert (await ground(client, headers, sid))["status"] == "target_found"
    login = {**ALLOW_POLICY, "decision": "BLOCK_CLOUD", "reasons": ["auth_entry"]}
    obs2 = {**REDACTION, "observation_id": "obs-2"}
    r = await ground(
        client, headers, sid, observation_id="obs-2", redaction=obs2, screen_policy=login
    )
    assert r["reason"] == "screen_blocked"
    assert mock.calls == 1
    obs3 = {**REDACTION, "observation_id": "obs-3"}
    r = await ground(client, headers, sid, observation_id="obs-3", redaction=obs3)
    assert r["status"] == "target_found"
    assert mock.calls == 2
