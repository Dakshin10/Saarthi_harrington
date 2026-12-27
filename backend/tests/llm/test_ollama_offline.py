"""One Guide and one Action task through the server while every address but Ollama is blocked.

Uses the real local model, so it is skipped where Ollama or the model is missing.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agent.action_understanding import call_understanding as real_understanding
from app.core.config import get_settings
from app.llm import factory

OLLAMA = os.environ.get("OLLAMA_BASE_URL") or "http://127.0.0.1:11434"
MODEL = "qwen3-vl:2b-instruct"
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def _has_model() -> bool:
    try:
        tags = httpx.get(f"{OLLAMA}/api/tags", timeout=2, trust_env=False).json()
    except (httpx.HTTPError, ValueError):
        return False
    return MODEL in {m["name"] for m in tags["models"]}


pytestmark = pytest.mark.skipif(not _has_model(), reason="Ollama with the model is needed")


@pytest.fixture
def blocked(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Refuses every connection and name lookup outside this computer, and counts them.

    Loopback stays open: the event loop itself needs it. On it only Ollama's port is a server.
    """
    allowed = _LOOPBACK | {urlsplit(OLLAMA).hostname or ""}
    port = urlsplit(OLLAMA).port
    tried: list[str] = []

    def check(host: Any, to_port: Any = None) -> None:
        name = host.decode() if isinstance(host, bytes) else str(host)
        if name not in allowed or (name not in _LOOPBACK and to_port not in (None, port)):
            tried.append(f"{name}:{to_port}")
            raise OSError(f"blocked in this test: {name}")

    connect, lookup = socket.socket.connect, socket.getaddrinfo
    create = asyncio.BaseEventLoop.create_connection
    ollama_ips = {str(a[4][0]) for a in lookup(urlsplit(OLLAMA).hostname, port)}
    allowed |= ollama_ips

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if isinstance(address, tuple):
            check(address[0], address[1])
        return connect(self, address)

    def guarded_lookup(host: Any, *args: Any, **kw: Any) -> Any:
        if host is not None:
            check(host, args[0] if args else kw.get("port"))
        return lookup(host, *args, **kw)

    async def guarded_create(self: Any, factory_: Any, host: Any = None, port_: Any = None,
                             **kw: Any) -> Any:
        if host is not None:
            check(host, port_)
        return await create(self, factory_, host, port_, **kw)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_lookup)
    monkeypatch.setattr(asyncio.BaseEventLoop, "create_connection", guarded_create)
    yield tried


@pytest.fixture
def qwen_server(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    s = get_settings()
    for name, value in {
        "llm_provider": "ollama", "ollama_base_url": OLLAMA, "ollama_model": MODEL,
        "gemini_api_key": "", "groq_api_key": "", "saarthi_mock": False,
        "vision_cloud_enabled": False, "database_url": f"sqlite+aiosqlite:///{tmp_path / 'q.db'}",
        "local_model_log_path": str(tmp_path / "picks.jsonl"),
        "ai_cost_ledger_path": str(tmp_path / "ledger.jsonl"),
    }.items():
        monkeypatch.setattr(s, name, value)
    factory.set_llm_client(None)
    yield tmp_path
    factory.set_llm_client(None)


def _el(i: int, text: str, role: str = "button") -> dict[str, Any]:
    top = 0.1 + i * 0.1
    return {"id": f"e{i}", "role": role, "text": text, "clickable": role != "text",
            "visible": True, "region": "middle_center",
            "bounds_norm": [0.05, top, 0.95, top + 0.08]}


def _screen(name: str, *elements: dict[str, Any]) -> dict[str, Any]:
    return {"snapshot_id": name, "package": "org.example.health", "screen_signature": name,
            "elements": list(elements)}


FRONT = _screen("front", _el(0, "Medicine shop"), _el(1, "Yoga classes"), _el(2, "My reports"))


@pytest.mark.parametrize("mode", ["guide", "action"])
def test_a_task_runs_with_nothing_but_ollama(blocked: list[str], qwen_server: Path,
                                             monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    from app.agent import action_understanding as au
    from app.db import database
    from app.main import create_app

    monkeypatch.setattr(au, "call_understanding", real_understanding)
    monkeypatch.setattr(database, "_engine", None, raising=False)
    monkeypatch.setattr(database, "_session_factory", None, raising=False)
    with TestClient(create_app()) as client:
        reg = client.post("/v1/devices/register", json={
            "app_version": "0.1.0", "android_sdk": 34, "device_model": "Test", "locale": "en-IN"})
        headers = {"Authorization": f"Bearer {reg.json()['device_token']}"}
        sid = client.post("/v1/sessions", headers=headers, json={
            "entry_point": "home_mic", "ui_locale": "en-IN"}).json()["session_id"]
        with client.websocket_connect(f"/v1/sessions/{sid}/stream", headers=headers) as ws:
            assert ws.receive_json()["type"] == "ack"
            ws.send_json({"type": "action_start", "seq": 1, "mode": mode, "language": "en",
                          "goal": "I would like to see the yoga classes", "screen": FRONT})
            assert ws.receive_json()["ack_seq"] == 1
            step = ws.receive_json()
        health = client.get("/v1/health/ready").json()
    assert step["type"] == "action_step", step
    assert step["steps"][0]["element_id"] == "e1"
    assert blocked == [], "something outside this computer was called"
    rows = [json.loads(x) for x in (qwen_server / "picks.jsonl").read_text("utf-8").splitlines()]
    assert [r["letter"] for r in rows if r["kind"] == "pick"] == ["B"]
    assert any("call_understanding" in r["place"] for r in rows if r["kind"] == "skipped")
    ledger = [json.loads(x) for x in (qwen_server / "ledger.jsonl").read_text("utf-8").splitlines()]
    models = {r["model"] for r in ledger if r["kind"] == "attempt"}
    assert models == {MODEL} and all(not r.get("cost_usd") for r in ledger)
    assert health["models"]["fast"] == MODEL


def test_the_block_works(blocked: list[str]) -> None:
    with pytest.raises(httpx.HTTPError):
        httpx.get("https://generativelanguage.googleapis.com", timeout=3, trust_env=False)
    assert blocked

