"""The list in fixtures/safety_cases.json, on the server. SharedSafetyCasesTest.kt reads it too."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.agent.nodes.safety import _action_veto, _is_payment_or_otp_screen
from app.safety.policy import _DENY_PACKAGES, action_step_verdict

CASES: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "safety_cases.json").read_text(encoding="utf-8"))


def _verdict(label: str, page: list[str] | None = None) -> tuple[str, str]:
    return action_step_verdict(action="tap", label=label, role="button", package="in.ride",
                               page_texts=[label, *(page or [])])


def _held(labels: list[str], role: str = "text", package: str = "in.food") -> tuple[bool, str]:
    return _is_payment_or_otp_screen({"package": package, "elements": [
        {"id": f"e{i}", "role": role, "text": t, "desc": None} for i, t in enumerate(labels)]})


@pytest.mark.parametrize("label", CASES["final"])
def test_a_final_button_is_never_pressed(label: str) -> None:
    assert _verdict(label) == ("refuse", "final_button")


@pytest.mark.parametrize("label", CASES["final_beside_a_price"])
def test_beside_a_price_more_buttons_are_final(label: str) -> None:
    for page in CASES["price_pages"]:
        assert _verdict(label, page) == ("refuse", "final_button"), page


@pytest.mark.parametrize("label", CASES["never_final"])
def test_ordinary_buttons_stay_allowed(label: str) -> None:
    assert _verdict(label)[0] == "allow"
    assert _verdict(label, ["Total ₹499"])[0] == "allow"


@pytest.mark.parametrize("label", CASES["banned"])
def test_a_button_that_pays_is_refused(label: str) -> None:
    assert _verdict(label) == ("refuse", "banned_label")


@pytest.mark.parametrize("page", CASES["pages_open"])
def test_a_price_an_offer_or_a_logo_holds_nothing(page: list[str]) -> None:
    assert _held(page) == (False, "")


@pytest.mark.parametrize("page", CASES["pages_held"])
def test_a_page_that_asks_for_a_secret_is_held(page: list[str]) -> None:
    assert _held(page)[0]


@pytest.mark.parametrize("label", CASES["fields_held"])
def test_a_secret_field_is_held(label: str) -> None:
    assert _held([label], role="edit_text")[0]


def test_every_denied_app_is_held() -> None:
    assert set(CASES["denied_packages"]) == _DENY_PACKAGES
    for package in CASES["denied_packages"]:
        assert _held(["Home"], package=package) == (True, "deny_package")


def test_the_price_is_looked_for_on_the_whole_page_and_a_yes_changes_nothing() -> None:
    from app.agent.action_schemas import ActionRun
    from app.agent.state import SessionState

    state = SessionState(session_id="s", mode="action", event_type="ACTION_RESULT")
    state.action_run = ActionRun(run_id="r", goal="book a taxi", language="en").model_dump()
    state.directive = {"type": "ACT_STEP",
                       "steps": [{"action": "tap", "element_id": "e1", "risk": "medium"}]}
    shape = {"role": "button", "clickable": True, "visible": True, "region": "bottom_center",
             "bounds_norm": [0.0, 0.9, 1.0, 1.0]}
    state.snapshot = {"snapshot_id": "s", "package": "in.ride", "elements": [
        {"id": "e0", "text": "Bike ₹45", **shape}, {"id": "e1", "text": "Confirm Bolt", **shape}]}
    said = _action_veto(state)["directive"]
    assert (said["type"], said["reason_code"]) == ("ACTION_DONE", "veto:final_button")
