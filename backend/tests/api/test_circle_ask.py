from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.v1 import sessions
from app.db.database import init_db
from app.main import app


@pytest.fixture
async def client():  # type: ignore[no-untyped-def]
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_circle_ask_endpoint_explains_accessibility_selection(client: AsyncClient) -> None:
    reg = await client.post(
        "/v1/devices/register",
        json={
            "app_version": "0.1.0",
            "android_sdk": 34,
            "device_model": "Pixel 7",
            "locale": "en-IN",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}

    sess = await client.post(
        "/v1/sessions",
        headers=headers,
        json={"entry_point": "overlay_bubble"},
    )
    assert sess.status_code == 201
    session_id = sess.json()["session_id"]

    resp = await client.post(
        f"/v1/sessions/{session_id}/circle-ask",
        headers=headers,
        json={
            "screen": {
                "snapshot_id": "circle_1",
                "package": "com.whatsapp",
                "elements": [
                    {
                        "id": "e0",
                        "role": "button",
                        "text": "Font size",
                        "clickable": True,
                        "visible": True,
                        "region": "middle_center",
                        "bounds_norm": [0.1, 0.3, 0.9, 0.4],
                    }
                ],
            },
            "selected_text": "Font size",
            "surrounding_context": "Chats · Display",
            "perception_mode": "ACCESSIBILITY_ONLY",
            "target_element_id": "e0",
            "language": "en",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "Font size" in data["explanation"]
    assert data["perception_mode"] == "ACCESSIBILITY_ONLY"
    assert data["target_element_id"] == "e0"


@pytest.mark.asyncio
@pytest.mark.parametrize("private", [True, False])
async def test_circle_ask_never_sends_a_private_page_to_a_model(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, private: bool
) -> None:
    line = "Balance 4321 rupees"
    model = AsyncMock(return_value={"explanation": "It is a line.", "caption_text": "A line."})
    monkeypatch.setattr(sessions, "llm_configured", lambda _settings: True)
    monkeypatch.setattr(sessions, "call_groq_structured", model)
    reg = await client.post(
        "/v1/devices/register",
        json={"app_version": "0.1.0", "android_sdk": 34, "device_model": "Pixel 7"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}
    sess = await client.post(
        "/v1/sessions", headers=headers, json={"entry_point": "overlay_bubble"}
    )

    resp = await client.post(
        f"/v1/sessions/{sess.json()['session_id']}/circle-ask",
        headers=headers,
        json={
            "screen": {"snapshot_id": "c1", "package": "com.example.notes",
                       "sensitive": private, "elements": []},
            "selected_text": line,
            "surrounding_context": "Report",
        },
    )

    assert resp.status_code == 200
    assert model.call_count == (0 if private else 1)
    if private:
        assert line not in resp.text  # the reply is spoken aloud
        assert "private" in resp.json()["explanation"]
