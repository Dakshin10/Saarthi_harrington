"""A busy page: the 40 lines Gemini gets must name things, and must hold the search box."""
from __future__ import annotations

from typing import Any

from app.agent.prompts.sanitization import shortlist_elements
from app.agent.schemas import Element


def _el(i: int, text: str | None = None, **kw: Any) -> Element:
    base: dict[str, Any] = {"id": f"e{i}", "role": "text" if text else "other", "text": text,
                            "clickable": False, "visible": True, "region": "middle_center",
                            "bounds_norm": [0.0, 0.1, 1.0, 0.2]}
    return Element(**{**base, **kw})


def _busy_page() -> list[Element]:
    page: list[Element] = []
    for i in range(0, 56, 2):
        page += [_el(i, clickable=True), _el(i + 1, f"Card {i}", clickable_ancestor_id=f"e{i}")]
    return [*page, _el(56, clickable=True, role="button"),
            _el(57, "Search for products", clickable_ancestor_id="e56"),
            _el(58, clickable=True, role="image")]


def test_a_box_with_a_named_item_inside_makes_room() -> None:
    kept = shortlist_elements(_busy_page(), goal="open it", max_items=40)
    assert [e.id for e in kept if not e.text] == ["e58"]  # nothing names this one: it stays


def test_the_search_box_is_always_among_the_lines() -> None:
    kept = shortlist_elements(_busy_page(), goal="order biryani", max_items=10)
    assert "e57" in {e.id for e in kept}


def test_a_small_page_is_sent_whole() -> None:
    small = _busy_page()[:20]
    assert shortlist_elements(small, max_items=40) == small


def test_a_button_outside_the_list_is_always_among_the_lines() -> None:
    mails = [_el(i, f"Mail {i}", clickable=True, in_list=True) for i in range(59)]
    compose = _el(59, "Compose", clickable=True, bounds_norm=[0.6, 0.849, 0.96, 0.91])
    kept = shortlist_elements([*mails, compose], goal="write to someone", max_items=40)
    assert "e59" in {e.id for e in kept}
