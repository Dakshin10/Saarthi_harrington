"""Safety policy — risk tier computation and enforcement."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

RiskTier = Literal["none", "low", "medium", "high"]

# Labels / screen classes that always raise to high risk regardless of model output
_HIGH_RISK_LABELS = frozenset([
    "pay", "confirm payment", "send money", "upi pin", "transfer",
    "delete chat", "delete account", "clear chat", "remove account",
    "sign out", "log out", "logout",
    "factory reset", "erase all data", "reset phone", "reset device",
    "otp", "one time password",
    "கணக்கை நீக்கு", "வெளியேறு",
    "खाता हटाएँ", "लॉग आउट", "फ़ैक्टरी रीसेट",
])

_DENY_PACKAGES = frozenset([
    "com.phonepe.app",
    "net.one97.paytm",
    "in.org.npci.upiapp",  # BHIM
    "com.google.android.apps.nbu.paisa.user",  # Google Pay
    "com.amazon.mShop.android.shopping",
    "com.sbi.lotusintouch",  # YONO SBI
    "com.snapwork.hdfc",  # HDFC Bank
    "com.csam.icici.bank.imobile",  # ICICI iMobile
    "com.axis.mobile",  # Axis Mobile
    "com.msf.kbank.mobile",  # Kotak Mobile Banking
    "in.gov.uidai.mAadhaarPlus",  # mAadhaar
    "com.digilocker.android",  # DigiLocker
])

REMOTE_ACCESS_PACKAGES = frozenset([
    "com.anydesk.anydeskandroid",
    "com.teamviewer.teamviewer.market.mobile",
    "com.teamviewer.quicksupport.market",
    "com.rustdesk.rustdesk",
    "com.sand.airdroid",
])

SENSITIVE_KEYWORDS = frozenset([
    "pin", "otp", "password", "cvv", "upi", "aadhaar",
    "பின்", "கடவுச்சொல்",
    "ओटीपी", "पिन", "पासवर्ड", "यूपीआई", "आधार",
])


def _contains_label_term(text: str, term: str) -> bool:
    """Match ASCII terms on word boundaries so 'pay'/'call' never hit 'display'/'recall'."""
    if term.isascii():
        return re.search(rf"\b{re.escape(term)}\b", text) is not None
    return term in text


def is_financial_package(package: str | None) -> bool:
    return bool(package) and package in _DENY_PACKAGES


def financial_screen_level() -> bool:
    """True when financial apps are classified per screen instead of blocked as a whole app."""
    from app.core.config import get_settings

    return get_settings().safety_financial_screen_policy.strip().lower() == "screen"


# Terms that, shown anywhere on a financial app's screen, hold it (screen-level mode only).
_FINANCIAL_CREDENTIAL_TERMS = (
    "upi pin", "mpin", "m-pin", "tpin", "atm pin", "enter pin", "enter your pin", "passcode",
    "password", "otp", "one time password", "one-time password", "verification code", "cvv",
    "card number", "aadhaar number", "aadhar number", "login", "log in", "sign in",
    "पिन", "ओटीपी", "पासवर्ड", "கடவுச்சொல்",
)


def financial_screen_hold(elements: Sequence[Mapping[str, Any]] | None) -> str | None:
    """Screen-level verdict for a financial app; fail closed when the screen cannot be read."""
    texts = [
        f"{el.get('text') or ''} {el.get('desc') or ''}".strip().lower()
        for el in (elements or [])
    ]
    texts = [t for t in texts if t]
    if not texts:
        return "unclassified_screen"
    for el in elements or []:
        if el.get("is_password") or el.get("password"):
            return "password_field"
    joined = " | ".join(texts)
    if any(_contains_label_term(joined, t) for t in _FINANCIAL_CREDENTIAL_TERMS):
        return "credential_term"
    return None


def veto_step_reason(
    *,
    labels: list[str] | None = None,
    caption_text: str | None = None,
    instruction_key: str | None = None,
    package: str | None = None,
) -> str | None:
    """Return a veto reason if a plan step targets payment, delete-account, sign-out, or reset."""
    if package and package in _DENY_PACKAGES and not financial_screen_level():
        return "deny_package"
    texts = [t.lower() for t in (labels or []) if t]
    if caption_text:
        texts.append(caption_text.lower())
    if instruction_key:
        texts.append(instruction_key.lower().replace("_", " "))
    for txt in texts:
        if any(_contains_label_term(txt, h) for h in _HIGH_RISK_LABELS):
            return "vetoed_high_risk_control"
    return None


def blocks_irreversible_jump(
    steps: Sequence[Mapping[str, Any]],
    target_step_index: int,
    filled_element_texts: Mapping[str, str],
) -> bool:
    """Block jumping ahead to a high-risk step while earlier input steps remain blank."""
    if target_step_index <= 0 or target_step_index >= len(steps):
        return False
    target = steps[target_step_index]
    target_risk = str(target.get("risk", "none"))
    if target_risk != "high":
        return False
    for prior in steps[:target_step_index]:
        spec = prior.get("target_spec")
        if not isinstance(spec, Mapping):
            continue
        roles = spec.get("roles") or []
        if "edit_text" in roles:
            hints = [str(h) for h in (spec.get("view_id_hints") or [])]
            if hints and all(not (filled_element_texts.get(h) or "").strip() for h in hints):
                return True
    return False


def compute_risk_tier(
    target_label: str | None,
    screen_class: str | None,
    package: str | None,
    model_risk: RiskTier = "none",
) -> RiskTier:
    """
    Compute effective risk tier. Model may raise, never lower.
    """
    effective = model_risk

    if package in _DENY_PACKAGES:
        # Screen-level mode: a financial app is never below "medium" (the user confirms each step);
        # payment, PIN and OTP labels below still raise it to "high".
        if financial_screen_level():
            if effective in ("none", "low"):
                effective = "medium"
        else:
            effective = "high"

    if target_label:
        lower = target_label.lower()
        if any(_contains_label_term(lower, h) for h in _HIGH_RISK_LABELS):
            effective = "high"

    # Escalate order: none < low < medium < high
    _order = {"none": 0, "low": 1, "medium": 2, "high": 3}
    if _order.get(effective, 0) < _order.get(model_risk, 0):
        effective = model_risk

    return effective


REFUSE_INTENTS = frozenset([
    "send money",
    "transfer money",
    "share otp",
    "read otp",
    "pay",
])


_REFUSE_PATTERNS = [
    re.compile(r"\b(send|transfer|pay)\b.*\b(money|rupees|rs|inr|₹|\d+)\b"),
    re.compile(r"\b(share|read|tell|give)\b.*\b(otp|pin|password|cvv)\b"),
]


def is_refused_intent(goal: str | None) -> bool:
    """Returns True if the user's goal should be refused outright."""
    if not goal:
        return False
    lower = goal.lower()
    if any(r in lower for r in REFUSE_INTENTS):
        return True
    return any(p.search(lower) for p in _REFUSE_PATTERNS)
