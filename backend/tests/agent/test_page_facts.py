"""What Gemini is told about the page is true: more below, items left out, a target not listed."""
from __future__ import annotations

from typing import Any

from app.agent.action_prompt import build_prompt
from app.agent.action_schemas import ActionRun
from app.agent.schemas import Element, ScreenSnapshot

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
