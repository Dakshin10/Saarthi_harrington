"""Ask-during-guide endpoint: safety first, PII masked, no actions, short answers, rate limit."""

from __future__ import annotations

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.agent.session_store import get_session_store
from app.agent.state import SessionState
from app.api.v1 import session_ask
from app.api.v1.session_ask import (
    ASKS_PER_WINDOW,
    AskResponse,
    _allow_ask,
    _clean_answer,
    reset_ask_limits,
)
from app.db.database import init_db
from app.main import app

_GROQ = "app.api.v1.session_ask.call_groq_structured"
_ANSWER_MARKER = 'Return JSON: {"answer_text"'


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    await init_db()
    reset_ask_limits()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def _session(client: AsyncClient) -> tuple[str, dict[str, str]]:
    reg = await client.post(
        "/v1/devices/register",
        json={"app_version": "0.1.0", "android_sdk": 34, "device_model": "Pixel 7"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}
    sess = await client.post(
        "/v1/sessions", headers=headers, json={"entry_point": "overlay_bubble"}
    )
    assert sess.status_code == 201
    return sess.json()["session_id"], headers


def _answer_prompts(llm: AsyncMock) -> list[str]:
    return [c.args[0] for c in llm.call_args_list if _ANSWER_MARKER in c.args[0]]


@pytest.mark.asyncio
async def test_ask_returns_short_answer_and_resume(client: AsyncClient) -> None:
    session_id, headers = await _session(client)
    llm = AsyncMock(
        return_value={
            "answer_text": "This button opens the chat settings. It is safe to tap. "
            "A third sentence that must be dropped."
        }
    )
    with patch(_GROQ, llm):
        resp = await client.post(
            f"/v1/sessions/{session_id}/ask",
            headers=headers,
            json={"question": "what is this button?", "language": "en"},
        )
    assert resp.status_code == 200
    data = AskResponse.model_validate(resp.json())
    assert data.kind == "answer"
    assert data.resume is True
    assert "third sentence" not in data.answer_text
    assert set(resp.json()) == {"answer_text", "resume", "kind"}  # no actions or coordinates


@pytest.mark.asyncio
async def test_ask_masks_spoken_pii_before_llm(client: AsyncClient) -> None:
    session_id, headers = await _session(client)
    llm = AsyncMock(return_value={"answer_text": "That is your ticket screen."})
    with patch(_GROQ, llm):
        await client.post(
            f"/v1/sessions/{session_id}/ask",
            headers=headers,
            json={"question": "why does it show 98765 43210 and 4567123", "language": "en"},
        )
    prompts = _answer_prompts(llm)
    assert prompts
    assert "98765" not in prompts[-1]
    assert "4567123" not in prompts[-1]


@pytest.mark.asyncio
async def test_ask_otp_question_gets_safety_warning_without_answer_llm(
    client: AsyncClient,
) -> None:
    session_id, headers = await _session(client)
    llm = AsyncMock(return_value={"answer_text": "Type it here."})
    with patch(_GROQ, llm):
        resp = await client.post(
            f"/v1/sessions/{session_id}/ask",
            headers=headers,
            json={"question": "should I type the OTP the bank caller gave?", "language": "en"},
        )
    data = resp.json()
    assert data["kind"] == "safety_warning"
    assert data["resume"] is False
    assert _answer_prompts(llm) == []


@pytest.mark.asyncio
async def test_ask_answers_in_requested_language(client: AsyncClient) -> None:
    session_id, headers = await _session(client)
    llm = AsyncMock(return_value=None)
    with patch(_GROQ, llm):
        resp = await client.post(
            f"/v1/sessions/{session_id}/ask",
            headers=headers,
            json={"question": "இது என்ன?", "language": "ta"},
        )
    data = resp.json()
    assert data["kind"] == "fallback"
    assert data["resume"] is True
    assert "படி" in data["answer_text"]
    assert "Tamil" in _answer_prompts(llm)[-1]


@pytest.mark.asyncio
async def test_ask_unknown_session_is_404(client: AsyncClient) -> None:
    _, headers = await _session(client)
    resp = await client.post(
        "/v1/sessions/sess_missing/ask", headers=headers, json={"question": "what is this?"}
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_ask_rate_limited(client: AsyncClient) -> None:
    session_id, headers = await _session(client)
    llm = AsyncMock(return_value={"answer_text": "Okay."})
    codes: list[int] = []
    with patch(_GROQ, llm):
        for _ in range(ASKS_PER_WINDOW + 1):
            resp = await client.post(
                f"/v1/sessions/{session_id}/ask", headers=headers, json={"question": "what?"}
            )
            codes.append(resp.status_code)
    assert codes[:ASKS_PER_WINDOW] == [200] * ASKS_PER_WINDOW
    assert codes[-1] == 429


def test_clean_answer_rejects_coordinates() -> None:
    assert _clean_answer("Tap at (540, 1200) to continue.") == ""
    assert _clean_answer("Press 540x1200.") == ""
    assert _clean_answer("It opens your chats.") == "It opens your chats."


def test_rate_window_slides() -> None:
    reset_ask_limits()
    for i in range(ASKS_PER_WINDOW):
        assert _allow_ask("s", now=float(i))
    assert not _allow_ask("s", now=10.0)
    assert _allow_ask("s", now=10.0 + session_ask.ASK_WINDOW_SECONDS)


@pytest.mark.asyncio
@pytest.mark.parametrize("private", [True, False])
async def test_ask_never_sends_the_text_of_a_private_page(
    client: AsyncClient, private: bool
) -> None:
    session_id, headers = await _session(client)
    line = "Balance 4321 rupees"
    page = {
        "snapshot_id": "s1",
        "package": "com.example.notes",
        "sensitive": private,
        "elements": [
            {"id": "e0", "role": "text", "text": line, "region": "top_center",
             "clickable": False, "visible": True, "bounds_norm": [0.1, 0.1, 0.9, 0.2]},
        ],
    }
    # As after a new request: the page is private, but the session's own flag was cleared.
    await get_session_store().save(
        session_id, SessionState(session_id=session_id, goal="see the report", snapshot=page)
    )
    llm = AsyncMock(return_value={"answer_text": "It is your report."})
    with patch(_GROQ, llm):
        resp = await client.post(
            f"/v1/sessions/{session_id}/ask",
            headers=headers,
            json={"question": "what is this button?", "language": "en"},
        )
    assert resp.status_code == 200
    assert (line in _answer_prompts(llm)[-1]) is not private
