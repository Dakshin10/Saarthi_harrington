"""Server-side re-check that the phone's redaction is real pixels, bound to this upload.

Runs after `policy.check_image` (size, JPEG magic, dimensions <= cap) and before any provider
call. Fails closed:
- the attestation must carry the SHA-256 of the exact JPEG bytes received;
- every declared filled region must lie inside the image;
- every declared region with an interior (2 px inset for JPEG ringing) must be dark in the
  decoded pixels. A region that is drawn over, missing or merely claimed is refused.

This proves the declared fills exist. It cannot prove the phone declared every private value:
that rests on the registered on-device engine (engine token allowlist) and the screen policy.
"""

from __future__ import annotations

import hashlib
import io

from app.core.config import Settings
from app.vision.schemas import RedactionAttestation

INSET_PX = 2


def binding_refusal(
    jpeg: bytes, att: RedactionAttestation, width: int, height: int, settings: Settings
) -> str | None:
    """None when the image matches its provenance; else a reason code."""
    if att.image_sha256 is None:
        return "redaction_provenance_missing"
    if hashlib.sha256(jpeg).hexdigest() != att.image_sha256:
        return "redaction_binding_mismatch"
    if any(r > width or b > height for _, _, r, b in att.regions):
        return "redaction_regions_invalid"
    if not att.regions:
        return None
    return _pixels_refusal(jpeg, att.regions, width, height, settings)


def _pixels_refusal(
    jpeg: bytes,
    regions: list[tuple[int, int, int, int]],
    width: int,
    height: int,
    settings: Settings,
) -> str | None:
    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - Pillow is a declared dependency
        return "redaction_unverifiable"
    try:
        with Image.open(io.BytesIO(jpeg)) as img:
            if img.format != "JPEG" or img.size != (width, height):
                return "redaction_unverifiable"
            gray = img.convert("L")
    except Exception:  # noqa: BLE001 - any decode failure is a refusal, message never logged
        return "redaction_unverifiable"
    checked = 0
    for left, top, right, bottom in regions:
        box = (left + INSET_PX, top + INSET_PX, right - INSET_PX, bottom - INSET_PX)
        if box[2] <= box[0] or box[3] <= box[1]:
            continue  # too thin to read through JPEG ringing; others must carry the proof
        hist = gray.crop(box).histogram()
        total = sum(hist)
        dark = sum(hist[: settings.vision_redaction_dark_max + 1])
        if total == 0 or dark / total < settings.vision_redaction_dark_ratio:
            return "redaction_not_applied"
        checked += 1
    return None if checked else "redaction_unverifiable"
