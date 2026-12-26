"""Numbers and addresses of people on a screen, masked before a prompt is built.

The phone masks them first (Redactor.redactText). The server does it again, so an older phone, or a
way of writing a number that the phone does not know, still shows the model nothing.
"""
from __future__ import annotations

import re

from app.safety.addresses import mask_address

_S = r"[\s\u00a0-]?"
# Written as people write them. "999 1299 799" are prices and "7 8 9 10 11 12" are days.
PHONE = re.compile(
    rf"(?<!\d)(?:(?:\+|00)?91{_S}|0)?(?=[6-9])"
    rf"(?:\d{{5}}{_S}\d{{5}}|\d{{4}}{_S}\d{{3}}{_S}\d{{3}}|\d{{3}}{_S}\d{{3}}{_S}\d{{4}}"
    rf"|\d{{2}}{_S}\d{{4}}{_S}\d{{4}}|\d{{4}}{_S}\d{{6}}|\d{{2}}(?:{_S}\d{{2}}){{4}})(?!\d)")
_EMAIL = re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)+")
_LONG_ID = re.compile(rf"(?<!\d)\d{{4}}{_S}\d{{4}}{_S}\d{{4}}(?:{_S}\d{{4}})?(?!\d)")


def mask_private(text: str, goal: str = "") -> str:
    """[goal] keeps the place that the task is about ("Central Station, ...")."""
    text = mask_address(text, goal)
    text = _EMAIL.sub("[email]", text)
    text = PHONE.sub("[phone]", text)
    return _LONG_ID.sub("[number]", text)
