"""The older guide never sends a page that the phone marked as private to a model."""
from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.agent.graph import create_graph
from app.agent.nodes import live_agent, resolve, vision_fallback
from app.agent.schemas import Preferences
from app.agent.state import SessionState
from tests.agent.test_agent_p8 import _sample_plan

_LINE = "Balance 4321 rupees"


def _page(*, private: bool) -> dict[str, Any]:
    return {
        "snapshot_id": "s1",
        "package": "com.example.notes",
        "sensitive": private,
        "elements": [
            {"id": "e0", "role": "text", "text": _LINE, "region": "top_center",
             "clickable": False, "visible": True, "bounds_norm": [0.1, 0.1, 0.9, 0.2]},
            {"id": "e1", "role": "button", "text": "Details", "region": "middle_center",
             "clickable": True, "visible": True, "bounds_norm": [0.1, 0.4, 0.9, 0.5]},
        ],
    }


def _sent(model: AsyncMock) -> str:
    return "\n".join(str(call.args[0]) for call in model.call_args_list)


@pytest.fixture
def _no_page_store(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live_agent, "get_page_knowledge", AsyncMock(return_value={}))
    live_agent.get_live_agent_cache().clear()


@pytest.mark.usefixtures("_no_page_store")
@pytest.mark.parametrize("private", [True, False])
async def test_live_guide(monkeypatch: pytest.MonkeyPatch, private: bool) -> None:
    model = AsyncMock(return_value=None)
    monkeypatch.setattr(live_agent, "call_groq_structured", model)
    state = SessionState(session_id="s", goal="see the report", live_agent_active=True,
                         event_type="SCREEN_CHANGED", snapshot=_page(private=private))

    out = await create_graph().ainvoke(state)

    assert (_LINE in _sent(model)) is not private
    if private:
        model.assert_not_called()
        assert out["directive"]["type"] == "HOLD"


@pytest.mark.parametrize("private", [True, False])
async def test_step_of_a_plan(monkeypatch: pytest.MonkeyPatch, private: bool) -> None:
    model = AsyncMock(return_value=None)
    monkeypatch.setattr(resolve, "call_groq_structured", model)

    out = await resolve.resolve_node(
        SessionState(session_id="s", plan=_sample_plan(), snapshot=_page(private=private)))

    assert (_LINE in _sent(model)) is not private
    if private:
        assert out == {}  # the safety check, which always comes next, says why


@pytest.mark.parametrize("private", [True, False])
async def test_picture_of_the_page(monkeypatch: pytest.MonkeyPatch, private: bool) -> None:
    model = AsyncMock(return_value=None)
    monkeypatch.setattr(vision_fallback, "call_vision_groq", model)
    monkeypatch.setattr(vision_fallback, "has_usable_groq_key", lambda _key: False)
    state = SessionState(session_id="s", goal="see the report", visual_image_bytes=b"picture",
                         prefs=Preferences(visual_fallback=True), snapshot=_page(private=private))

    out = await vision_fallback.vision_fallback_node(state)

    assert model.call_count == (0 if private else 1)
    assert out["visual_image_bytes"] is None
