"""The debug trace is off by default, never on in production, and never writes secrets."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient

from app.core import debug_trace
from app.core.config import Settings


def app_with(monkeypatch: pytest.MonkeyPatch, **settings: str) -> TestClient:
    monkeypatch.setattr(debug_trace, "get_settings", lambda: Settings(**settings))  # type: ignore[arg-type]
    app = FastAPI()
    app.add_middleware(debug_trace.DebugTraceMiddleware)

    @app.post("/v1/sessions/{sid}/events")
    async def events(sid: str, body: dict[str, object]) -> dict[str, object]:
        debug_trace.record("inner", image=b"\xff\xd8jpeg", note="seen")
        return {"sid": sid, "got": body, "ws_token": "secret-2"}

    @app.websocket("/v1/sessions/{sid}/stream")
    async def stream(ws: WebSocket) -> None:
        await ws.accept()
        await ws.send_json({"echo": await ws.receive_json()})
        await ws.close()

    return TestClient(app)


BODY = {"utterance": "turn on wifi", "device_jwt": "secret-1", "image_jpeg_base64": "QUJD"}


def files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file())


@pytest.mark.parametrize("env", ["production", "development"])
def test_nothing_is_written_unless_enabled_outside_production(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, env: str
) -> None:
    folder = str(tmp_path) if env == "production" else ""
    reply = app_with(monkeypatch, app_env=env, debug_trace_dir=folder).post(
        "/v1/sessions/s1/events", json=BODY
    )
    assert reply.status_code == 200
    assert files(tmp_path) == []


def test_trace_holds_the_call_without_secrets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    client = app_with(monkeypatch, app_env="development", debug_trace_dir=str(tmp_path))
    reply = client.post(
        "/v1/sessions/s1/events",
        json=BODY,
        headers={"X-Saarthi-Trace": "t-7", "X-Saarthi-Step": "2", "Authorization": "secret-3"},
    )
    assert reply.json()["got"] == BODY  # the reply itself is unchanged
    written = files(tmp_path / "t-7")
    assert [p.name.split("_", 1)[1] for p in written] == [
        "request.json",
        "inner.jpg",
        "inner.json",
        "reply.json",
    ]
    text = "".join(p.read_text(encoding="utf-8") for p in written if p.suffix == ".json")
    assert "secret" not in text and "QUJD" not in text and "turn on wifi" in text
    assert json.loads(written[0].read_text(encoding="utf-8"))["step"] == "2"


def test_websocket_messages_are_traced_under_the_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    client = app_with(monkeypatch, app_env="development", debug_trace_dir=str(tmp_path))
    with client.websocket_connect("/v1/sessions/s2/stream") as ws:
        ws.send_json({"a": 1})
        assert ws.receive_json() == {"echo": {"a": 1}}
    assert len(files(tmp_path / "s2")) == 2
