"""Financial apps: legacy whole-app deny-list vs. screen-level classification (D17).

Default ("app") must stay exactly as before. "screen" holds credential, payment-authorisation,
unreadable and unclassified screens, and lets an ordinary dashboard through with step confirmation.
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

from app.agent.nodes.safety import _is_payment_or_otp_screen, safety_node
from app.agent.state import SessionState
from app.core.config import get_settings
from app.safety.policy import compute_risk_tier, financial_screen_hold, veto_step_reason

PHONEPE = "com.phonepe.app"
GPAY = "com.google.android.apps.nbu.paisa.user"


@pytest.fixture
def screen_mode() -> Iterator[None]:
    s = get_settings()
    old = s.safety_financial_screen_policy
    s.safety_financial_screen_policy = "screen"
    try:
        yield
    finally:
        s.safety_financial_screen_policy = old


def els(*texts: str) -> list[dict[str, Any]]:
    return [{"id": f"e{i}", "text": t, "desc": None} for i, t in enumerate(texts)]


DASHBOARD = els(
    "Scan any QR code", "Pay contacts", "Check balance", "UPI Lite", "Recharge", "Insurance"
)


def test_default_policy_is_app_level() -> None:
    assert get_settings().safety_financial_screen_policy == "app"


def test_app_mode_blocks_whole_app_as_before() -> None:
    snap = {"package": PHONEPE, "elements": DASHBOARD}
    assert _is_payment_or_otp_screen(snap) == (True, "deny_package")
    assert veto_step_reason(labels=["Recharge"], package=PHONEPE) == "deny_package"
    assert compute_risk_tier("Recharge", None, PHONEPE) == "high"


def test_screen_mode_allows_ordinary_dashboard(screen_mode: None) -> None:
    assert _is_payment_or_otp_screen({"package": PHONEPE, "elements": DASHBOARD}) == (False, "")
    assert veto_step_reason(labels=["Recharge"], package=PHONEPE) is None


def test_screen_mode_financial_app_needs_confirmation(screen_mode: None) -> None:
    assert compute_risk_tier("Recharge", None, PHONEPE) == "medium"
    assert compute_risk_tier("Pay", None, PHONEPE) == "high"
    assert compute_risk_tier("Display", None, "com.android.settings") == "none"


@pytest.mark.parametrize(
    ("texts", "reason"),
    [
        (("ENTER UPI PIN", "1", "2", "3"), "credential_term"),
        (("Enter 4-digit MPIN",), "credential_term"),
        (("Enter OTP sent to your phone", "Resend"), "credential_term"),
        (("Login", "Mobile number"), "credential_term"),
        (("Card number", "Expiry"), "credential_term"),
        (("अपना पिन दर्ज करें",), "credential_term"),
    ],
)
def test_screen_mode_holds_credential_screens(
    screen_mode: None, texts: tuple[str, ...], reason: str
) -> None:
    assert _is_payment_or_otp_screen({"package": GPAY, "elements": els(*texts)}) == (True, reason)


def test_screen_mode_holds_payment_confirmation(screen_mode: None) -> None:
    snap = {"package": PHONEPE, "elements": els("Pay ₹499", "To Ravi", "Confirm")}
    assert _is_payment_or_otp_screen(snap)[0] is True
    assert veto_step_reason(labels=["Pay"], package=PHONEPE) == "vetoed_high_risk_control"


def test_screen_mode_fails_closed_when_unreadable(screen_mode: None) -> None:
    snap = {"package": PHONEPE, "elements": []}
    assert _is_payment_or_otp_screen(snap) == (True, "unclassified_screen")
    blank = [{"id": "e0", "text": "", "desc": None}]
    assert financial_screen_hold(blank) == "unclassified_screen"


def test_screen_mode_honours_phone_sensitive_flag(screen_mode: None) -> None:
    snap = {"package": PHONEPE, "sensitive": True, "elements": DASHBOARD}
    assert _is_payment_or_otp_screen(snap) == (True, "sensitive_flag")


def test_screen_mode_password_element_holds(screen_mode: None) -> None:
    assert financial_screen_hold([{"text": "Welcome", "is_password": True}]) == "password_field"


def test_screen_mode_does_not_touch_other_apps(screen_mode: None) -> None:
    snap = {"package": "com.android.settings", "elements": els("Display", "Sound")}
    assert _is_payment_or_otp_screen(snap) == (False, "")


@pytest.mark.asyncio
async def test_safety_node_holds_upi_pin_in_screen_mode(screen_mode: None) -> None:
    state = SessionState(
        session_id="s_fin",
        install_id="i_fin",
        transcript="help me check balance",
        snapshot={"package": GPAY, "elements": els("ENTER UPI PIN", "1", "2", "3", "4")},
        directive={"type": "GUIDE_STEP", "target_id": "e1"},
    )
    out = await safety_node(state)
    assert out["directive"]["type"] == "HOLD"
