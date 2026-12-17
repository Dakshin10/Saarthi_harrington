"""Normalized-box checks and conversion: 0-1000 `[y_min, x_min, y_max, x_max]` to image pixels.

Server side stops at the submitted image's pixels. Mapping image pixels to screen pixels (crop
origin, scale, rotation, insets) happens on the phone, which owns display geometry.
"""

from __future__ import annotations

from app.vision.gemini.schemas import NORMALIZED_MAX, ModelBox, NormalizedBox, PixelBox

# Smallest side, in normalized units, that still reads as a real control (~0.6% of the image).
MIN_SIDE_UNITS = 6
# A target covering more than this share of the image is a region, not a control.
MAX_AREA_FRACTION = 0.6


def box_refusal(box: ModelBox) -> str | None:
    """None if [box] is a usable target box; else a reason code. Never repairs a bad box."""
    values = (box.y_min, box.x_min, box.y_max, box.x_max)
    if any(v < 0 or v > NORMALIZED_MAX for v in values):
        return "box_out_of_range"
    if box.y_min >= box.y_max or box.x_min >= box.x_max:
        return "box_misordered"
    h = box.y_max - box.y_min
    w = box.x_max - box.x_min
    if h < MIN_SIDE_UNITS or w < MIN_SIDE_UNITS:
        return "box_too_small"
    if (h * w) / float(NORMALIZED_MAX * NORMALIZED_MAX) > MAX_AREA_FRACTION:
        return "box_too_large"
    return None


def to_normalized(box: ModelBox) -> NormalizedBox:
    return NormalizedBox(y_min=box.y_min, x_min=box.x_min, y_max=box.y_max, x_max=box.x_max)


def to_pixels(box: NormalizedBox, width: int, height: int) -> PixelBox:
    """Normalized box over an image of [width] x [height] px to that image's pixels.

    Edges round outward (floor / ceil) so the box never shrinks below what the model marked,
    and are clamped to the image.
    """
    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")

    def floor_px(v: int, size: int) -> int:
        return max(0, min(size, (v * size) // NORMALIZED_MAX))

    def ceil_px(v: int, size: int) -> int:
        return max(0, min(size, -((-v * size) // NORMALIZED_MAX)))

    return PixelBox(
        left=floor_px(box.x_min, width),
        top=floor_px(box.y_min, height),
        right=ceil_px(box.x_max, width),
        bottom=ceil_px(box.y_max, height),
    )


def iou(a: NormalizedBox, b: NormalizedBox) -> float:
    iw = max(0, min(a.x_max, b.x_max) - max(a.x_min, b.x_min))
    ih = max(0, min(a.y_max, b.y_max) - max(a.y_min, b.y_min))
    inter = iw * ih
    if inter == 0:
        return 0.0
    area_a = (a.x_max - a.x_min) * (a.y_max - a.y_min)
    area_b = (b.x_max - b.x_min) * (b.y_max - b.y_min)
    return inter / float(area_a + area_b - inter)
