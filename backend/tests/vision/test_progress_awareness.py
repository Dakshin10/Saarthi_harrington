"""Progress-aware grounding (master prompt §23): the goal survives screen changes.

Model replies are SYNTHETIC (mocked). These tests prove the server's contract and its gates
(progress labels consistent with outcomes, completion only with evidence, no tap on a status
icon, private screens fail closed), not live Gemini quality. No test reaches Google.
"""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient

from app.vision.gemini import analyzer, prompts
from app.vision.gemini.client import MockGroundingProvider, MockGroundMode
from app.vision.gemini.schemas import PROMPT_VERSION, GroundRequest
from tests.vision import test_vision_ground as base
from tests.vision.test_state_awareness import reply, run, target
from tests.vision.test_vision_ground import IMAGE_B64, REDACTION, ground, ready

client = base.client
settings = base.settings

SEARCH_BOX = {"y_min": 40, "x_min": 120, "y_max": 110, "x_max": 880}


def search(**over: Any) -> dict[str, Any]:
    """A YouTube-search style reply (no ON/OFF goal)."""
    fields: dict[str, Any] = {
        "screen_summary": "YouTube home feed",
        "understood_goal": "Search YouTube for cat videos",
        "desired_state": "NONE",
        "state_assessment": None,
        "target": target("Search icon", "icon_button", box_2d=SEARCH_BOX),
        "instruction": "Tap the magnifier at the top right.",
    }
    fields.update(over)
    return reply(**fields)


def results(**over: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "status": "target_not_found",
        "screen_summary": "YouTube search results for cat videos",
        "next_action": "NONE",
        "outcome": "VERIFIED_COMPLETE",
        "progress": "GOAL_ACHIEVED",
        "task_complete": True,
        "target": None,
        "goal_evidence": ["Search box shows 'cat videos'", "List of video results below it"],
        "instruction": "Your search is done.",
    }
    fields.update(over)
    return search(**fields)


# ---- YouTube search flow (23.2 / 23.9 scenarios 1-5) ----------------------------------------


def test_search_control_is_found_on_the_home_screen() -> None:
    r = run(search(progress="NEEDS_GUIDANCE"))
    assert (r.status, r.progress, r.next_action) == ("target_found", "NEEDS_GUIDANCE", "TAP")
    assert r.target is not None and r.target.actionable


def test_keyboard_and_typing_are_progress_not_a_wrong_screen() -> None:
    r = run(
        search(
            status="target_not_found",
            target=None,
            next_action="TYPE_TEXT",
            progress="ACTION_IN_PROGRESS",
            screen_summary="Search box open with keyboard",
            instruction="Type what you want to find.",
        )
    )
    assert (r.reason, r.progress, r.next_action) == (
        "gesture_required",
        "ACTION_IN_PROGRESS",
        "TYPE_TEXT",
    )
    assert not r.task_complete


def test_keyboard_search_key_can_be_the_next_target() -> None:
    key = target(
        "Keyboard search key",
        "button",
        box_2d={"y_min": 900, "x_min": 850, "y_max": 960, "x_max": 980},
    )
    r = run(search(target=key, progress="EXPECTED_PROGRESS"))
    assert (r.status, r.progress) == ("target_found", "EXPECTED_PROGRESS")
    assert r.target is not None and r.target.name == "Keyboard search key"


def test_results_page_with_evidence_completes_the_search() -> None:
    r = run(results())
    assert (r.status, r.reason, r.outcome) == (
        "target_not_found",
        "task_complete",
        "VERIFIED_COMPLETE",
    )
    assert r.task_complete and r.progress == "GOAL_ACHIEVED"
    assert len(r.goal_evidence) == 2
    assert r.target is None and not r.requires_user_action


def test_suggestion_route_is_accepted_when_the_goal_is_evidenced() -> None:
    r = run(results(screen_summary="Results after picking a suggestion"))
    assert r.task_complete and r.progress == "GOAL_ACHIEVED"


@pytest.mark.parametrize(
    "evidence",
    [[], ["List of video results"], ["Results shown", "results shown"]],
)
def test_search_is_not_complete_without_two_distinct_signs(evidence: list[str]) -> None:
    r = run(results(goal_evidence=evidence))
    assert not r.task_complete
    assert (r.reason, r.progress, r.outcome) == (
        "state_unverified",
        "NEEDS_CLARIFICATION",
        "NEEDS_CLARIFICATION",
    )
    assert r.goal_evidence == []


def test_goal_label_next_to_a_tap_is_downgraded() -> None:
    r = run(search(progress="GOAL_ACHIEVED", goal_evidence=["a", "b"]))
    assert r.status == "target_found" and not r.task_complete
    assert r.progress == "NEEDS_GUIDANCE" and r.goal_evidence == []


def test_alternate_route_keeps_its_label() -> None:
    r = run(search(progress="ALTERNATE_VALID_ROUTE"))
    assert r.progress == "ALTERNATE_VALID_ROUTE" and r.status == "target_found"


def test_missing_label_is_filled_from_the_outcome() -> None:
    assert run(search()).progress == "NEEDS_GUIDANCE"
    assert run(results(progress=None)).progress == "GOAL_ACHIEVED"
    assert (
        run(
            reply(
                status="target_not_found",
                target=None,
                outcome="NEEDS_CLARIFICATION",
                instruction="Which video?",
            )
        ).progress
        == "NEEDS_CLARIFICATION"
    )


def test_unparseable_reply_is_a_recoverable_error() -> None:
    r = analyzer.analyze(
        "not json", submitted_ids=set(), image_width=10, image_height=10, min_confidence=0.5
    )
    assert (r.status, r.progress) == ("analysis_failed", "RECOVERABLE_ERROR")


# ---- privacy and status icons (23.5) --------------------------------------------------------


def test_private_label_fails_closed_even_with_a_target() -> None:
    r = run(search(progress="BLOCKED_BY_PRIVACY"))
    assert (r.status, r.progress) == ("unsafe_screen", "BLOCKED_BY_PRIVACY")
    assert r.target is None and r.instruction is None


def test_status_indicator_is_never_a_tap_target() -> None:
    icon = target("Wi-Fi status icon", "icon_button", actionable=False)
    r = run(reply(target=icon, desired_state="NONE", state_assessment=None))
    assert (r.status, r.reason) == ("target_not_found", "target_not_actionable")
    assert r.target is None and r.instruction is None and r.next_action != "TAP"


def test_what_is_this_icon_is_answered_without_a_tap() -> None:
    icon = target("Bluetooth status icon", "icon_button")
    r = run(
        reply(
            status="target_not_found",
            next_action="EXPLAIN",
            target=icon,
            desired_state="NONE",
            state_assessment=None,
            instruction="That is the Bluetooth sign. It shows Bluetooth is on.",
        )
    )
    assert (r.reason, r.next_action) == ("explanation", "EXPLAIN")
    assert r.target is None and not r.requires_user_action
    assert r.state_target is not None and not r.state_target.actionable
    assert r.instruction is not None and "Bluetooth" in r.instruction


def test_target_rationale_is_cleaned_and_kept() -> None:
    t = target("Search icon", "icon_button", why="Magnifier opens search https://x.y")
    r = run(search(target=t))
    assert r.target is not None and r.target.rationale == "Magnifier opens search"


# ---- task context in the prompt (23.1) ------------------------------------------------------


def _req(**over: Any) -> GroundRequest:
    data: dict[str, Any] = {
        "observation_id": "o",
        "task_key": "t1",
        "task": "Search YouTube for cat videos",
        "image_jpeg_base64": IMAGE_B64,
        "image_width": 360,
        "image_height": 768,
        "redaction": REDACTION,
    }
    data.update(over)
    return GroundRequest.model_validate(data)


def test_prompt_carries_goal_history_and_last_instruction() -> None:
    p = prompts.ground_prompt(
        _req(
            success_criteria="Results for cat videos are showing",
            last_instruction="Tap the magnifier at the top right",
            last_target="Search icon",
            user_acted=True,
            completed_steps=["Opened YouTube"],
        )
    )
    for part in (
        "Done when: Results for cat videos are showing",
        "Last instruction given: Tap the magnifier at the top right",
        "Last control pointed at: Search icon",
        "The screen changed since that instruction",
        "Already done: Opened YouTube",
        "ACTION_IN_PROGRESS",
        "Never tell them to go back or that the screen is wrong only because it changed",
        "actionable is false",
    ):
        assert part in p, part


def test_older_phones_without_context_fields_still_validate() -> None:
    r = _req()
    assert r.success_criteria is None and not r.user_acted
    assert "Done when" not in prompts.ground_prompt(r)


# ---- route: progress reaches the phone, cache respects new context ------------------------


async def test_route_returns_progress_evidence_and_prompt_version(
    client: AsyncClient, settings: Any
) -> None:
    mock = MockGroundingProvider(MockGroundMode.REPLY, results())
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid, task="Search YouTube for cat videos", user_acted=True)
    assert (r["progress"], r["task_complete"], r["outcome"]) == (
        "GOAL_ACHIEVED",
        True,
        "VERIFIED_COMPLETE",
    )
    assert len(r["goal_evidence"]) == 2
    assert r["prompt_version"] == PROMPT_VERSION
    assert "The screen changed since that instruction" in mock.last_prompt


async def test_new_instruction_context_is_not_served_from_cache(
    client: AsyncClient, settings: Any
) -> None:
    settings.vision_ground_cache_seconds = 60
    mock = MockGroundingProvider(MockGroundMode.REPLY, search(progress="NEEDS_GUIDANCE"))
    headers, sid = await ready(client, settings, mock)
    await ground(client, headers, sid, last_instruction="Tap the magnifier")
    await ground(client, headers, sid, last_instruction="Tap the magnifier")
    assert mock.calls == 1
    await ground(client, headers, sid, last_instruction="Type cat videos")
    assert mock.calls == 2


async def test_provider_failure_is_labelled_recoverable(client: AsyncClient, settings: Any) -> None:
    mock = MockGroundingProvider(MockGroundMode.TIMEOUT)
    headers, sid = await ready(client, settings, mock)
    r = await ground(client, headers, sid)
    assert (r["status"], r["progress"]) == ("analysis_failed", "RECOVERABLE_ERROR")
    assert r["target"] is None
