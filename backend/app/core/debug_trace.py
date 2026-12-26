"""Debug-only trace of one user request, for finding out where a step went wrong.

Off unless `DEBUG_TRACE_DIR` is set, and never on in production. When on, it writes what the phone
sent, the exact image and prompt given to Gemini, the raw reply, every attempt and every answer to
`<dir>/<trace id>/NNNN_<kind>.json` (and `.jpg`). These files hold screen content: keep the folder
out of git and delete it after debugging. Tokens, keys and audio are never written.

The trace id is the `X-Saarthi-Trace` header, else the session id in the path. `X-Saarthi-Step` is
the phone's step number. Tracing only observes: a failure to write never changes a reply.
"""

from __future__ import annotations

import itertools
import json
import re
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import get_settings
from app.core.logging import get_logger
from app.safety.private_numbers import mask_private

log = get_logger(__name__)

_PREFIXES = ("/v1/sessions", "/v1/voice/transcribe", "/v1/voice/listen")
_SESSION = re.compile(r"^/v1/sessions/([A-Za-z0-9-]+)")
_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")
_SECRET = re.compile(r"token|jwt|secret|password|api_?key|authorization", re.IGNORECASE)
# Names that look secret but only count model tokens.
_COUNTS = {"input_tokens", "output_tokens"}
_BINARY = re.compile(r"base64|audio|pcm", re.IGNORECASE)

_trace: ContextVar[tuple[str, str | None]] = ContextVar("debug_trace", default=("no_trace", None))
_seq = itertools.count(1)


def _root() -> Path | None:
    settings = get_settings()
    if not settings.debug_trace_dir or settings.app_env == "production":
        return None
    return Path(settings.debug_trace_dir)


def clean(value: Any) -> Any:
    """[value] without secrets or binary data."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            name = str(k)
            if _SECRET.search(name) and name not in _COUNTS:
                out[name] = "<removed>"
            elif _BINARY.search(name) and isinstance(v, str):
                out[name] = f"<{len(v)} chars>"
            else:
                out[name] = clean(v)
        return out
    if isinstance(value, list | tuple):
        return [clean(v) for v in value]
    return _masked(value) if isinstance(value, str) else value


def _masked(text: str) -> str:
    """Addresses, phone numbers and mails out of a label, or out of each field of a prompt."""
    return "\n".join("|".join(mask_private(part) for part in line.split("|"))
                     for line in text.split("\n"))


def record(kind: str, *, image: bytes | None = None, **fields: Any) -> None:
    root = _root()
    if root is None:
        return
    try:
        trace_id, step = _trace.get()
        folder = root / (_UNSAFE.sub("_", trace_id)[:80] or "no_trace")
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{next(_seq):04d}_{_UNSAFE.sub('_', kind)}"
        head = {"at_ms": round(time.time() * 1000), "trace_id": trace_id, "step": step}
        if image is not None:
            (folder / f"{stem}.jpg").write_bytes(image)
            head["image_file"] = f"{stem}.jpg"
        text = json.dumps(
            {**head, "kind": kind, **clean(fields)}, ensure_ascii=False, indent=1, default=str
        )
        (folder / f"{stem}.json").write_text(text, encoding="utf-8")
    except (OSError, ValueError, TypeError) as exc:
        log.warning("debug_trace_failed", error=type(exc).__name__)


def _json(raw: bytes) -> Any:
    try:
        return json.loads(raw)
    except ValueError:
        return f"<{len(raw)} bytes, not JSON>"


class DebugTraceMiddleware:
    """Copies request and reply JSON of session and speech calls; changes no message."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = str(scope.get("path", ""))
        traced = scope["type"] in ("http", "websocket") and path.startswith(_PREFIXES)
        if not traced or _root() is None:
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        session = _SESSION.match(path)
        trace_id = headers.get("x-saarthi-trace") or (session.group(1) if session else "no_session")
        token = _trace.set((trace_id, headers.get("x-saarthi-step")))
        try:
            if scope["type"] == "http":
                await self._http(scope, receive, send, path)
            else:
                await self._websocket(scope, receive, send, path)
        finally:
            _trace.reset(token)

    async def _http(self, scope: Scope, receive: Receive, send: Send, path: str) -> None:
        sent, got = bytearray(), bytearray()
        started = time.perf_counter()
        status = 0
        written = False

        def write_request() -> None:
            nonlocal written
            if not written:
                written = True
                record("request", method=scope.get("method"), path=path, body=_json(bytes(sent)))

        async def rx() -> Message:
            message = await receive()
            if message["type"] == "http.request":
                sent.extend(message.get("body", b""))
                if not message.get("more_body", False):
                    write_request()
            return message

        async def tx(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            elif message["type"] == "http.response.body":
                got.extend(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, rx, tx)
        finally:
            write_request()
            ms = round((time.perf_counter() - started) * 1000, 1)
            record("reply", path=path, status=status, ms=ms, body=_json(bytes(got)))

    async def _websocket(self, scope: Scope, receive: Receive, send: Send, path: str) -> None:
        async def rx() -> Message:
            message = await receive()
            if message["type"] == "websocket.receive" and message.get("text"):
                record("ws_from_phone", path=path, body=_json(message["text"].encode()))
            return message

        async def tx(message: Message) -> None:
            if message["type"] == "websocket.send" and message.get("text"):
                record("ws_to_phone", path=path, body=_json(message["text"].encode()))
            await send(message)

        await self.app(scope, rx, tx)
