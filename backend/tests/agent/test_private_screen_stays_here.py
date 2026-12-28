"""A page that the phone marked as private is refused before its text reaches a model."""
from __future__ import annotations

import pytest

from app.agent.nodes import action_agent as aa
from app.agent.state import SessionState
from tests.agent.test_action_mode import el, screen, start


@pytest.mark.parametrize("mode", ["action", "guide"])
@pytest.mark.parametrize(("private", "calls"), [(True, 0), (False, 1)])
async def test_a_private_page_is_not_sent_to_a_model(
    monkeypatch: pytest.MonkeyPatch, mode: str, private: bool, calls: int
) -> None:
    sent: list[str] = []

    async def model(prompt: str, **kwargs: object) -> dict[str, object]:
        sent.append(prompt)
        return {"action": "tap", "element_id": "e1", "risk": "none"}

    async def as_said(goal: str, language: str) -> str:
        return goal

    monkeypatch.setattr(aa, "call_action_model", model)
    monkeypatch.setattr(aa, "understand", as_said)
    page = screen("page", "com.android.chrome", el("e0", "Private line"), el("e1", "Pamban Bridge"))
    page["sensitive"] = private

    state = await start(SessionState(session_id="s", install_id="i", mode="action"),
                        "Open the Pamban Bridge article", page, mode=mode)

    assert len(sent) == calls
    if private:
        assert (state.directive or {})["reason_code"] == "veto:sensitive_screen"
