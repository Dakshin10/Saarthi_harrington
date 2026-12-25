"""Is this a page that pays, or asks for an OTP, a UPI PIN or a password?

Whole words only: "Paytm" is not "pay" and "Hotpot" is not "OTP". An offer ("₹50 off when you pay
by UPI") is not a payment. Anything else that names a payment next to an amount is one.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

_AMOUNT = re.compile(r"₹|\b(?:rs|inr)\b\.?\s*\d")
_PAY_WORD = re.compile(
    r"\b(?:pay|paying|payable|payment|payment options|send money|transfer money)\b")
# "Pay ₹499", "Pay now Rs. 499": the button itself, whatever else it says.
_PAY_AMOUNT = re.compile(
    r"\bpay(?:\s+(?:now|securely|online|total|only))*[\s:·|-]*(?:₹|(?:rs|inr)\b\.?)?\s*\d")
_PAY_CONTROL = re.compile(
    r"(?:(?:(?:proceed|continue|slide|swipe|tap|click|confirm|review|and|&|to|make)\s+)*"
    r"(?:pay|paying|send money|transfer money)"
    r"|(?:(?:proceed|continue|slide|swipe|tap|click|confirm|and|&|to|make)\s+)+payment)"
    r"(?:\s+(?:now|securely|online|to|using|via|with|by)\b.*)?")
_OFFER = re.compile(
    r"%|\b(?:off|offers?|cashback|save|savings?|discounts?|rewards?|coupons?|up\s?to|get|win|"
    r"flat|free|extra)\b")
# "Get ₹50", "₹60 off": the amount of an advert, not one to pay.
_ADVERT_AMOUNT = re.compile(
    r"\b(?:get|win|earn|save|flat|up\s?to)\s+(?:₹|rs\b\.?)\s*[\d,.]+"
    r"|(?:₹|\brs\b\.?)\s*[\d,.]+\s+(?:off|cashback)\b")
_UPI_PIN = re.compile(r"\bupi\s+pin\b")
# A menu row or a heading ("Payment", "Payment options") pays nothing.
_OTP = re.compile(r"\b(?:otp|one[ -]time password)\b")
_ENTER_OTP = re.compile(r"\benter\b.*\b(?:otp|one[ -]time password)\b")
_PASSWORD = re.compile(r"\b(?:password|passcode)\b")


def _label(el: Mapping[str, Any]) -> str:
    return f"{el.get('text') or ''} {el.get('desc') or ''}".strip().lower()


def _pays(label: str, amount_on_page: bool) -> bool:
    if not _PAY_WORD.search(label):
        return False
    if _PAY_AMOUNT.search(label):
        return True
    if _OFFER.search(label):
        return False
    if amount_on_page and label.startswith("paying "):
        return True
    return bool(_AMOUNT.search(label)) or (
        amount_on_page and _PAY_CONTROL.fullmatch(label) is not None)


def payment_or_otp_reason(elements: Sequence[Mapping[str, Any]]) -> str | None:
    """Why this page must be left to the user, or None."""
    labels = [(el, _label(el)) for el in elements]
    joined = " ".join(label for _, label in labels)
    amount_on_page = _AMOUNT.search(_ADVERT_AMOUNT.sub(" ", joined)) is not None
    if _UPI_PIN.search(joined) or any(_pays(label, amount_on_page) for _, label in labels):
        return "payment_confirmation"
    has_digit = any(c.isdigit() for c in joined)
    for el, label in labels:
        field = el.get("role") == "edit_text"
        if _OTP.search(label) and (field or has_digit or _ENTER_OTP.search(label)):
            return "otp_screen"
        if el.get("is_password") or el.get("password") or (field and _PASSWORD.search(label)):
            return "password_field"
    return None
