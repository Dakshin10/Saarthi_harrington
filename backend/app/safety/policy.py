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


# --- Action mode veto (docs/ACTION_MODE_PLAN.md 1.6) -------------------------------------------
# Action mode acts on the screen, so it is stricter than guide mode: a step is ALLOWED, needs the
# user's CONFIRMATION first, or is REFUSED outright. The phone re-checks every step on its own.

ActionVerdict = Literal["allow", "confirm", "refuse"]

# Never acted on, confirmed or not (also every label in _HIGH_RISK_LABELS).
_ACTION_BANNED_LABELS = frozenset([
    "pay now", "add money", "cvv", "mpin", "enter pin", "close account", "erase all data",
    "பணம் அனுப்பு", "भुगतान", "पैसे भेजें", "ओटीपी",
])

# Calls stop at the dialer: Saarthi never presses the call button.
_ACTION_CALL_LABELS = frozenset([
    "call", "voice call", "video call", "dial", "place call", "start call",
    "அழை", "அழைப்பு", "कॉल करें", "कॉल",
])

# Android's own questions ("Allow Rapido to use this device's location?"): only the user answers them.
SYSTEM_PROMPT_PACKAGES = frozenset([
    "com.android.permissioncontroller", "com.google.android.permissioncontroller",
    "com.android.packageinstaller", "com.google.android.packageinstaller",
])

# Google's dialogs over any app ("For a better experience, turn on device location"): a tap may
# switch something on or share something, whatever its button is called.
_CONSENT_PACKAGES = frozenset(["com.google.android.gms"])
_DECLINES = re.compile(
    r"^\W*(?:no|no,? thanks?(?: you)?|not now|cancel|close|dismiss|skip|later|maybe later|deny|back|"
    r"navigate up|never)\W*$", re.IGNORECASE)
# A button that gives something away, or switches something on, that the user did not ask for. Longer
# labels are titles of videos and articles. In Settings the user asked for the switch itself.
_GRANTS = re.compile(
    r"^\W*(?:(?:yes|ok|okay)\W+)?(?:i\s+)?(?:turn on|switch on|enable|activate|agree|accept|grant)\b",
    re.IGNORECASE)
_GRANT_LABELS = frozenset(["சம்மதம்", "ஏற்கிறேன்", "सहमत", "स्वीकार करें", "चालू करें"])
_MAX_BUTTON_WORDS = 5
_SETTINGS_PACKAGES = frozenset(["com.android.settings"])


def grants_something(label: str, package: str | None) -> bool:
    """Would this tap agree to, or switch on, something? The user is asked first."""
    if package in _CONSENT_PACKAGES:
        return _DECLINES.match(label) is None
    if package in _SETTINGS_PACKAGES or len(label.split()) > _MAX_BUTTON_WORDS:
        return False
    return _GRANTS.match(label) is not None or label.strip() in _GRANT_LABELS


# Asked aloud and on a card before the step runs.
_ACTION_CONFIRM_LABELS = frozenset([
    "send", "delete", "remove", "install", "uninstall", "update", "save", "post", "share",
    "submit", "confirm", "block", "report", "screen lock", "lock screen", "fingerprint", "password",
    "security", "permission", "allow", "turn off", "disable",
    "அனுப்பு", "நீக்கு", "சேமி", "भेजें", "हटाएँ", "सहेजें",
])

# The button that books or orders (mirrored in the phone's LocalActionSafety). Action never presses
# it, not even after a "yes"; in Guide the user presses it, after a warning.
FINAL_BUTTON = re.compile(
    r"^\W*(?:the\s+)?(?:book|request)(?:\s+button)?\W*$"
    r"|\bcheck\s?out\b|\bsubscribe\b"
    r"|\b(?:make|continue to|proceed to|go to)\s+(?:the\s+)?payment\b"
    r"|\bbook\s+(?:\w+\s+){0,2}(?:bike|auto|cab|car|ride|taxi|parcel|tickets?|seats?|room|table)\b"
    r"|\brequest\s+(?:\w+\s+){0,2}(?:ride|bike|auto|cab|car|taxi|trip|uber\w*)\b"
    r"|\bconfirm\s+(?:(?:and|&|your|my|the)\s+)*(?:book\w*|orders?|ride|trip|request|purchase|uber\w*)\b"
    r"|\bplace\s+(?:\w+\s+)?order\b|\b(?:book|order|buy|request|recharge) now\b"
    r"|\bproceed to (?:book|buy|order)\b|\bstart\s+(?:\w+\s+){0,3}trial\b"
    r"|\b(?:slide|swipe) to (?:book|order|confirm|request)\b|\btap to (?:book|order)\b"
    r"|बुक करें|ऑर्डर करें|புக் செய்|ஆர்டர் செய்",
    re.IGNORECASE)

# Beside a price, a button that starts like this is the last one, whatever follows ("Confirm Bolt").
_PRICE = re.compile(r"[₹$€£]\s*\d|\b(?:rs|inr)\b\.?\s*\d", re.IGNORECASE)
_FINAL_BESIDE_A_PRICE = re.compile(
    r"^\W*(?:book|request|confirm|order|buy|pay|recharge|check\s?out|subscribe)\b"
    r"|^\W*choose\s+(?:\w+\s+){0,2}(?:uber\w*|bike|auto|cab|car|ride|taxi|moto|go|premier|xl)\b",
    re.IGNORECASE)


def is_final_button(label: str, page_texts: Sequence[str] = ()) -> bool:
    if FINAL_BUTTON.search(label):
        return True
    return (_FINAL_BESIDE_A_PRICE.search(label) is not None
            and _PRICE.search(" ".join(page_texts)) is not None)


# Field labels where Saarthi never types or taps.
_ACTION_SECRET_FIELD_TERMS = frozenset([
    "password", "passcode", "pin", "otp", "one time password", "verification code", "cvv",
    "card number", "upi", "aadhaar", "aadhar", "mpin", "kaavuchol",
    "கடவுச்சொல்", "பின்", "पासवर्ड", "पिन", "ओटीपी", "आधार", "यूपीआई",
])

_SECURITY_SETTINGS_TERMS = frozenset([
    "screen lock", "lock screen", "fingerprint", "face unlock", "security", "device admin",
    "unknown apps", "install unknown", "developer options", "usb debugging",
])


def _any_term(text: str, terms: frozenset[str]) -> str | None:
    lower = text.lower()
    for term in terms:
        if _contains_label_term(lower, term):
            return term
    return None


def action_step_verdict(
    *,
    action: str,
    label: str | None,
    role: str | None,
    package: str | None,
    typed_text: str | None = None,
    model_risk: str = "none",
    screen_sensitive: bool = False,
    page_texts: Sequence[str] = (),
) -> tuple[ActionVerdict, str]:
    """Verdict for one action-mode step on the screen it was planned on. Fails closed.

    [page_texts] is every text on that screen: beside a price more buttons are final.
    """
    if screen_sensitive:
        return "refuse", "sensitive_screen"
    acts_on_screen = action in ("tap", "long_press", "type_text", "vision_tap", "scroll_up",
                                "scroll_down", "slider_up", "slider_down")
    if acts_on_screen and (package in _DENY_PACKAGES or package in REMOTE_ACCESS_PACKAGES):
        return "refuse", "deny_package"
    if acts_on_screen and package in SYSTEM_PROMPT_PACKAGES:
        return "refuse", "system_prompt"
    if action == "open_app" and (package in _DENY_PACKAGES or package in REMOTE_ACCESS_PACKAGES):
        return "refuse", "deny_package"
    text = (label or "").strip()
    if text:
        if any(_contains_label_term(text.lower(), h) for h in _HIGH_RISK_LABELS):
            return "refuse", "banned_label"
        if _any_term(text, _ACTION_BANNED_LABELS):
            return "refuse", "banned_label"
    if action == "type_text":
        if role != "edit_text" and role is not None:
            return "refuse", "type_target_not_a_field"
        if text and _any_term(text, _ACTION_SECRET_FIELD_TERMS):
            return "refuse", "secret_field"
        if typed_text and is_refused_intent(typed_text):
            return "refuse", "refused_text"
    if action in ("tap", "long_press", "vision_tap", "slider_up", "slider_down") and text:
        if role == "edit_text" and _any_term(text, _ACTION_SECRET_FIELD_TERMS):
            return "refuse", "secret_field"
        if _any_term(text, _ACTION_CALL_LABELS):
            return "refuse", "call_button"
        if is_final_button(text, page_texts):
            return "refuse", "final_button"
        if _any_term(text, _SECURITY_SETTINGS_TERMS):
            return "confirm", "security_setting"
        if _any_term(text, _ACTION_CONFIRM_LABELS):
            return "confirm", "irreversible_label"
    if action in ("tap", "long_press", "vision_tap") and grants_something(text, package):
        return "confirm", "grants_something"
    if model_risk in ("medium", "high"):
        return "confirm", f"risk_{model_risk}"
    return "allow", "ok"
