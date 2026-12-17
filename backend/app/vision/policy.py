"""Server-side privacy gate for cloud vision. Every check fails closed.

Order: master switch → consent → legacy sensitivity flags → screen policy → candidate count →
screen context → redaction provenance → (caller) image checks → image binding and pixel re-check.
A refusal happens before any provider call; the image bytes are discarded by the caller.

Selective Cloud Vision: the phone classifies each SCREEN (never the app). Only ALLOW_CLOUD and
ALLOW_AFTER_REDACTION screens may be sent, and the server does not take the phone's word for it:
the policy must be internally consistent (no blocking reason under an ALLOW decision, redaction
regions present when private values were found), the engine must be an exact registered token,
the report must be bound to this observation and these bytes, and the candidate labels and step
goal must not name a credential or payment-authorisation step.
"""

from __future__ import annotations

import base64
import binascii
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import VisionConsent
from app.vision.schemas import RedactionAttestation, ScreenPolicy, VisionSelectRequest

# Phone reason codes (ScreenRiskClassifier.Reason, lowercased).
BLOCKING_REASONS = frozenset(
    {
        "secure_window",
        "password_field",
        "otp_entry",
        "pin_entry",
        "card_security_entry",
        "payment_card_entry",
        "gov_id_entry",
        "auth_entry",
        "payment_authorisation",
        "sensitive_input",
    }
)
UNCERTAIN_REASONS = frozenset(
    {
        "ocr_unavailable",
        "ocr_failed",
        "ocr_stale",
        "no_screen_evidence",
        "unclassified_input_in_financial_app",
    }
)
ALLOW_REASONS = frozenset(
    {"private_values_redacted", "content_text_redacted", "editable_content_redacted"}
)
UPLOADABLE = frozenset({"ALLOW_CLOUD", "ALLOW_AFTER_REDACTION"})

# Credential / payment-authorisation steps named in labels the phone sends (server's own check).
_SENSITIVE_CONTEXT = re.compile(
    r"\b(enter (the |your )?(otp|pin|mpin|password|passcode|code)|upi pin|atm pin|mpin|cvv2?|cvc"
    r"|verification code|one[- ]time (password|code)|confirm (payment|transaction)"
    r"|authori[sz]e (payment|transaction)|pay now|card number)\b",
    re.IGNORECASE,
)
_SENSITIVE_LABEL = re.compile(
    r"^\s*(password|passcode|otp|pin|mpin|cvv|cvc)\s*:?\s*$", re.IGNORECASE
)


@dataclass(frozen=True)
class ImageCheck:
    jpeg: bytes | None
    refusal: str | None


async def consent_granted(db: AsyncSession, install_id: str) -> bool:
    row = (
        await db.execute(select(VisionConsent).where(VisionConsent.install_id == install_id))
    ).scalar_one_or_none()
    return bool(row is not None and row.granted and row.granted_at is not None)


async def consent_disclosure_version(db: AsyncSession, install_id: str) -> str | None:
    """Disclosure version of a currently granted consent, else None."""
    row = (
        await db.execute(select(VisionConsent).where(VisionConsent.install_id == install_id))
    ).scalar_one_or_none()
    if row is None or not row.granted or row.granted_at is None:
        return None
    return row.disclosure_version


async def consent_outdated(db: AsyncSession, install_id: str, min_version: str) -> bool:
    """True when the granted consent predates [min_version] (ISO dates compare as strings)."""
    version = await consent_disclosure_version(db, install_id)
    return version is not None and version < min_version


def _csv(raw: str) -> set[str]:
    return {e.strip() for e in raw.split(",") if e.strip()}


def allowed_redaction_engines(settings: Settings) -> set[str]:
    """Exact `<engine_id>@<engine_version>#<model_sha256>` tokens; a bare id never matches."""
    return {e for e in _csv(settings.vision_redaction_engines_allowed) if "@" in e and "#" in e}


def redaction_refusal(
    att: RedactionAttestation | None,
    settings: Settings,
    observation_id: str | None = None,
    screen: ScreenPolicy | None = None,
) -> str | None:
    """None when the phone's redaction report is acceptable; else a reason code."""
    if att is None:
        return "redaction_missing"
    if not att.verified:
        return "redaction_unverified"
    token = att.engine_token
    if token is None or att.mode is None or att.image_sha256 is None:
        return "redaction_provenance_missing"
    if token not in allowed_redaction_engines(settings):
        # Empty allowlist = no engine has passed the privacy acceptance tests yet.
        return "redaction_engine_not_allowed"
    if att.redactor_version not in _csv(settings.vision_redactor_versions_allowed):
        return "redactor_version_not_allowed"
    if att.uncovered_text_ratio > settings.vision_max_uncovered_text_ratio:
        return "redaction_uncertain"
    if observation_id is not None and att.observation_id != observation_id:
        return "redaction_binding_mismatch"
    if screen is not None:
        if att.mode != "private_values":
            return "redaction_mode_mismatch"
        if screen.decision == "ALLOW_AFTER_REDACTION" and not att.regions:
            return "redaction_regions_missing"
    return None


def screen_policy_refusal(screen: ScreenPolicy | None, settings: Settings) -> str | None:
    """None for an internally consistent ALLOW decision from a known policy version."""
    if screen is None:
        return "screen_policy_missing"
    if screen.policy_version not in _csv(settings.vision_screen_policy_versions_allowed):
        return "screen_policy_version"
    reasons = set(screen.reasons)
    if screen.decision == "BLOCK_CLOUD":
        return "screen_blocked"
    if screen.decision not in UPLOADABLE:
        return "screen_uncertain"
    if not reasons <= ALLOW_REASONS:
        # An ALLOW decision that carries a blocking, uncertain or unknown reason is not trusted.
        return "screen_policy_inconsistent"
    has_private = screen.private_value_lines > 0
    if (screen.decision == "ALLOW_AFTER_REDACTION") != has_private:
        return "screen_policy_inconsistent"
    if has_private != ("private_values_redacted" in reasons):
        return "screen_policy_inconsistent"
    return None


def context_refusal(labels: Sequence[str | None]) -> str | None:
    """The server's own look at the text it receives: a credential step is never sent on."""
    for raw in labels:
        if raw and (_SENSITIVE_CONTEXT.search(raw) or _SENSITIVE_LABEL.match(raw)):
            return "screen_sensitive_context"
    return None


class GatedImageRequest(Protocol):
    """What every cloud-vision request carries for the privacy gate (select and ground)."""

    @property
    def sensitive_screen(self) -> bool: ...
    @property
    def secure_window(self) -> bool: ...
    @property
    def candidates(self) -> Sequence[object]: ...
    @property
    def redaction(self) -> RedactionAttestation: ...
    @property
    def screen_policy(self) -> ScreenPolicy | None: ...
    @property
    def observation_id(self) -> str: ...


async def request_refusal(
    db: AsyncSession,
    install_id: str,
    req: VisionSelectRequest | GatedImageRequest,
    settings: Settings,
) -> str | None:
    if not settings.vision_cloud_enabled:
        return "cloud_vision_disabled"
    if not await consent_granted(db, install_id):
        return "consent_required"
    if req.sensitive_screen or req.secure_window:
        return "sensitive_screen"
    screen = req.screen_policy
    refusal = screen_policy_refusal(screen, settings)
    if refusal is not None:
        return refusal
    if len(req.candidates) > settings.vision_max_candidates:
        return "too_many_candidates"
    refusal = context_refusal(_context_texts(req))
    if refusal is not None:
        return refusal
    return redaction_refusal(req.redaction, settings, req.observation_id, screen)


def _context_texts(req: VisionSelectRequest | GatedImageRequest) -> list[str | None]:
    """Screen-derived text only (labels, step goal). The user's own task wording is not screened."""
    texts: list[str | None] = [getattr(c, "label", None) for c in req.candidates]
    texts.append(getattr(req, "goal", None))
    texts.append(getattr(req, "step_goal", None))
    return texts


async def circle_image_refusal(
    db: AsyncSession, install_id: str, att: RedactionAttestation | None, settings: Settings
) -> str | None:
    """Circle-to-Ask images obey the same gate as /vision/select.

    Master switch, consent and redaction report, in that order. Circle requests carry no
    screen-level policy yet, so even a valid redaction report is refused (Selective Cloud
    Vision: no screenshot leaves without a classification of its screen).
    """
    if not settings.vision_cloud_enabled:
        return "cloud_vision_disabled"
    if not await consent_granted(db, install_id):
        return "consent_required"
    refusal = redaction_refusal(att, settings)
    if refusal is not None:
        return refusal
    return "screen_policy_missing"


def check_image(b64: str, width: int, height: int, settings: Settings) -> ImageCheck:
    """Decode and validate a JPEG crop: size, magic bytes, real dimensions ≤ the long-edge cap."""
    # base64 is ~4/3 of the bytes; reject oversize before decoding.
    if len(b64) > (settings.vision_max_image_bytes * 4) // 3 + 8:
        return ImageCheck(None, "image_too_large")
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        return ImageCheck(None, "image_invalid")
    if len(raw) > settings.vision_max_image_bytes:
        return ImageCheck(None, "image_too_large")
    if not raw.startswith(b"\xff\xd8"):
        return ImageCheck(None, "image_invalid")
    dims = jpeg_dimensions(raw)
    if dims is None:
        return ImageCheck(None, "image_invalid")
    cap = settings.vision_max_image_long_edge_px
    if max(dims) > cap or max(width, height) > cap or dims != (width, height):
        return ImageCheck(None, "image_dimensions")
    return ImageCheck(raw, None)


def jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    """(width, height) from the first SOF marker, or None."""
    i = 2
    n = len(data)
    while i + 4 <= n:
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg_len = int.from_bytes(data[i + 2 : i + 4], "big")
        if seg_len < 2:
            return None
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 9 > n:
                return None
            h = int.from_bytes(data[i + 5 : i + 7], "big")
            w = int.from_bytes(data[i + 7 : i + 9], "big")
            return (w, h) if w > 0 and h > 0 else None
        i += 2 + seg_len
    return None
