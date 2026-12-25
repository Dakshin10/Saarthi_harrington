"""The payment check: real payment pages are held, offers and bank logos are not."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.nodes.safety import _is_payment_or_otp_screen
from app.safety.policy import _DENY_PACKAGES


def _page(*labels: str, role: str = "text", package: str = "in.food") -> dict[str, Any]:
    return {"package": package,
            "elements": [{"id": f"e{i}", "role": role, "text": t, "desc": None}
                         for i, t in enumerate(labels)]}


@pytest.mark.parametrize("labels", [
    ("₹200 OFF", "Paytm", "Search for biryani"),
    ("Hotpot 2 km", "₹300 for two"),
    ("₹50 off with UPI", "HDFC Bank"),
    ("Get ₹50 cashback when you pay with Paytm UPI", "Restaurants"),
    ("Up to 10% cashback", "Repayment", "₹0 joining fees"),
    ("Bike ₹45", "Auto ₹80", "Confirm pickup"),
    ("Laptop ₹49999", "Display 15 inch"),
    ("Payment", "My Rides", "Refer and Earn", "Get ₹50"),
    ("Bike ₹45", "Payment options", "Paytm"),
])
def test_an_offer_or_a_logo_is_not_a_payment(labels: tuple[str, ...]) -> None:
    assert _is_payment_or_otp_screen(_page(*labels)) == (False, "")


@pytest.mark.parametrize("labels", [
    ("Pay ₹499",),
    ("PAY NOW Rs. 499",),
    ("Pay ₹499 and get 10% off",),
    ("Total ₹499", "Pay"),
    ("Get ₹50 off", "Total ₹499", "Pay"),
    ("Total ₹499", "Proceed to pay"),
    ("Total ₹499", "Pay using Google Pay"),
    ("Total to pay ₹499", "Place order"),
    ("Paying Ravi", "₹500", "Confirm"),
    ("₹500", "Confirm payment"),
    ("₹500", "Send money"),
    ("Enter UPI PIN",),
    ("Enter 6-digit UPI PIN", "₹500"),
])
def test_a_payment_page_is_still_held(labels: tuple[str, ...]) -> None:
    assert _is_payment_or_otp_screen(_page(*labels)) == (True, "payment_confirmation")


def test_an_otp_page_is_still_held() -> None:
    assert _is_payment_or_otp_screen(_page("Your OTP is 4821"))[1] == "otp_screen"
    assert _is_payment_or_otp_screen(_page("Enter the OTP"))[1] == "otp_screen"
    assert _is_payment_or_otp_screen(_page("OTP", role="edit_text"))[1] == "otp_screen"


def test_a_password_field_is_held() -> None:
    assert _is_payment_or_otp_screen(_page("Password", role="edit_text"))[1] == "password_field"


@pytest.mark.parametrize("package", sorted(_DENY_PACKAGES))
def test_every_denied_app_is_still_held(package: str) -> None:
    assert _is_payment_or_otp_screen(_page("Home", package=package)) == (True, "deny_package")
