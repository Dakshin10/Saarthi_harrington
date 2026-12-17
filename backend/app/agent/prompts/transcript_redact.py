"""Mask spoken PII (OTPs, phone numbers, UPI IDs, card numbers) before sending text to an LLM."""

from __future__ import annotations

import re

from app.nav.ingest import _AADHAAR_RE, _CARD_RE, _PHONE_RE, _UPI_RE

# 4-8 digit OTP-like or PIN-like runs (or longer unformatted numeric secrets),
# excluding public Indian helplines such as 1930 / 108 / 112.
_DIGIT_RUN_RE = re.compile(r"\b\d{4,12}\b")
_PRESERVED_HELPLINES = frozenset({"1930", "1098", "181", "112", "108", "100"})


def _replace_digit_run(match: re.Match[str]) -> str:
    token = match.group(0)
    if token in _PRESERVED_HELPLINES:
        return token
    return "[number]"


def mask_spoken_pii(text: str) -> str:
    """Redact card numbers, Aadhaar numbers, phone numbers, UPI IDs, and 4-8 digit runs.

    Designed to run *after* deterministic local safety checks (so spoken OTP sharing still
    triggers the scam/OTP warning) and *before* any LLM prompt is constructed.
    """
    if not text:
        return text
    masked = _CARD_RE.sub("[card]", text)
    masked = _AADHAAR_RE.sub("[number]", masked)
    masked = _PHONE_RE.sub("[phone]", masked)
    masked = _UPI_RE.sub("[upi]", masked)
    masked = _DIGIT_RUN_RE.sub(_replace_digit_run, masked)
    return masked
