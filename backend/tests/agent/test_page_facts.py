"""What Gemini is told about the page is true: more below, items left out, a target not listed."""
from __future__ import annotations

from typing import Any

import pytest
from app.agent.action_prompt import SYSTEM_PREFIX, build_prompt
from app.agent.action_schemas import ActionRun
from app.agent.schemas import Element, ScreenSnapshot

from tests.agent.test_action_mode import new_state, result, scripted, start
from tests.agent.test_guide_loop import directive

NOT_ALL = "Some items on this page are not listed."


def _el(i: int, text: str | None, **kw: Any) -> dict[str, Any]:
    return {"id": f"e{i}", "role": "button", "text": text, "clickable": True, "visible": True,
            "region": "middle_center", "bounds_norm": [0.0, 0.1, 1.0, 0.2], **kw}


def _page(count: int, **kw: Any) -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id="s", package="in.food",
                          elements=[Element(**_el(i, f"Dish {i}")) for i in range(count)], **kw)


def _prompt(snap: ScreenSnapshot) -> str:
    return build_prompt(ActionRun(run_id="r", goal="order"), snap, None)


def test_the_prompt_says_whether_the_page_scrolls() -> None:
    assert "Can scroll down: True" in _prompt(_page(3, can_scroll_down=True))
    assert "Can scroll down: False" in _prompt(_page(3))


def test_items_the_phone_left_out_are_told() -> None:
    assert NOT_ALL in _prompt(_page(3, truncated=True))
    assert NOT_ALL not in _prompt(_page(3))


def test_items_the_server_left_out_are_told_too() -> None:
    assert NOT_ALL in _prompt(_page(50))
    assert NOT_ALL not in _prompt(_page(40))


# --- a target that is not in the list ---------------------------------------------------------

BLIND = {"action": "ask_user", "say": "I cannot see the Compose button on the screen."}
NO_ID = {"action": "tap", "target_description": "Compose button"}


def _mail(count: int = 30, sig: str = "mail", **kw: Any) -> dict[str, Any]:
    late = [Element(**_el(60, "Compose", left_out=True))] if kw.get("truncated") else []
    return ScreenSnapshot(
        snapshot_id=f"s_{sig}", package="com.mail", screen_signature=sig,
        elements=[*(Element(**_el(i, f"Mail {i}")) for i in range(count)), *late], **kw,
    ).model_dump()


@pytest.mark.parametrize("blind", [BLIND, NO_ID])
async def test_the_items_left_out_are_sent_before_giving_up(
    monkeypatch: pytest.MonkeyPatch, blind: dict[str, Any],
) -> None:
    prompts = scripted(monkeypatch, blind, {"action": "tap", "element_id": "e60"})
    state = await start(new_state(), "do a strange thing", _mail(truncated=True))
    assert "|Compose|" not in prompts[0] and "|Compose|" in prompts[1]
    assert directive(state)["steps"][0]["element_id"] == "e60"


async def test_then_the_page_is_scrolled(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, BLIND, BLIND)
    state = await start(new_state(), "do a strange thing",
                        _mail(truncated=True, can_scroll_down=True))
    assert directive(state)["steps"][0]["action"] == "scroll_down"


async def test_with_nothing_left_out_the_scroll_needs_no_second_look(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompts = scripted(monkeypatch, BLIND)
    state = await start(new_state(), "do a strange thing", _mail(can_scroll_down=True))
    assert directive(state)["steps"][0]["action"] == "scroll_down"
    assert len(prompts) == 1


async def test_only_then_it_stops_without_a_question(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, BLIND, BLIND, BLIND)
    state = await start(new_state(), "do a strange thing", _mail())
    d = directive(state)
    assert (d["outcome"], d["reason_code"]) == ("failed", "target_not_found")


async def test_a_page_without_end_is_not_scrolled_for_ever(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[BLIND] * 9)
    state = await start(new_state(), "do a strange thing", _mail(can_scroll_down=True))
    for i in range(3):
        assert directive(state)["steps"][0]["action"] == "scroll_down"
        state = await result(state, _mail(sig=f"mail{i}", can_scroll_down=True))
    assert directive(state)["reason_code"] == "target_not_found"


async def test_a_real_question_is_still_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "ask_user", "say": "Which Ravi do you mean?"})
    state = await start(new_state(), "do a strange thing", _mail(can_scroll_down=True))
    assert directive(state)["outcome"] == "ask_user"


def test_the_prompt_keeps_questions_for_choices() -> None:
    assert "never to report a missing" in SYSTEM_PREFIX
