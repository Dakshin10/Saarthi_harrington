"""A small local model through Ollama, for the experiment `LLM_PROVIDER=ollama`.

Only [OllamaLLMClient.ask] talks to the model, and only app/llm/pick_model.py calls it. The general
methods of the `LLMClient` protocol (structured, text, vision) send nothing: they give the normal
"no answer" result and write down who called, because the long prompts of those places are made for
a large model.

There is no other model to fall back on: a failed call is a failed call.
"""
from __future__ import annotations

import json
import math
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.core import debug_trace
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import cost_ledger
from app.llm.types import LlmHealthState, LlmTier, ReasoningEffort

log = get_logger(__name__)

PROVIDER = "ollama"
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "host.docker.internal"})
_SEED = 7
_TOP_LOGPROBS = 20
# Ollama's default repeat_penalty (1.1) punishes words that stand shortly before the answer. Here
# those are the letters of the items: the model gave "D" 96 % and Ollama still wrote "N".
_NO_PENALTIES = {"repeat_penalty": 1.0, "presence_penalty": 0.0, "frequency_penalty": 0.0}
_HEALTH_TIMEOUT_SECONDS = 2.0
_NS_PER_MS = 1_000_000
# Frames that only pass a call on: the place that is reported is the one behind them.
_PASS_ON = ("app/llm/ollama.py", "app/integrations/groq_client.py")


@dataclass(frozen=True)
class LocalReply:
    """What came back, or why nothing did ([reason] is "ok" only with a [text])."""

    text: str | None
    reason: str = "ok"
    tokens_in: int = 0
    tokens_out: int = 0
    load_ms: float = 0.0
    read_ms: float = 0.0
    write_ms: float = 0.0
    total_ms: float = 0.0  # as Ollama reports it
    wall_ms: float = 0.0  # as Saarthi waited for it
    # Token by token: (written, {possible token: probability before the schema is applied}).
    choices: list[tuple[str, dict[str, float]]] = field(default_factory=list)

    def timing(self) -> dict[str, float | int]:
        return {"tokens_in": self.tokens_in, "tokens_out": self.tokens_out,
                "load_ms": self.load_ms, "read_ms": self.read_ms, "write_ms": self.write_ms,
                "total_ms": self.total_ms, "wall_ms": self.wall_ms}


def write_row(kind: str, **fields: Any) -> None:
    """One line in the local log of this experiment. Holds screen words: never commit that file."""
    name = get_settings().local_model_log_path.strip()
    if not name:
        return
    try:
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"at_ms": round(time.time() * 1000), "kind": kind, **fields}
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    except OSError as exc:  # a log must never change what Saarthi does
        log.warning("local_model_log_failed", error=type(exc).__name__)


def _place() -> str:
    """File and function that asked, without the frames that only pass the call on."""
    frame = sys._getframe(1)
    while frame is not None:
        name = frame.f_code.co_filename.replace("\\", "/")
        if "/app/" in name:
            name = "app/" + name.rsplit("/app/", 1)[1]
        if not name.endswith(_PASS_ON):
            return f"{name}:{frame.f_code.co_name}"
        if frame.f_back is None:
            break
        frame = frame.f_back
    return "unknown"


def _choices(body: dict[str, Any]) -> list[tuple[str, dict[str, float]]]:
    found = []
    for item in body.get("logprobs") or []:
        others = {str(o.get("token")): math.exp(float(o.get("logprob") or 0.0))
                  for o in item.get("top_logprobs") or []}
        found.append((str(item.get("token")), others))
    return found


class OllamaLLMClient:
    """`LLMClient` that answers nothing by itself, plus [ask] for the pick code."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport
        self._health: LlmHealthState | None = None
        self.skipped: Counter[str] = Counter()
        self.calls = 0
        host = urlsplit(get_settings().ollama_base_url).hostname or ""
        if host not in _LOCAL_HOSTS:
            raise ValueError("OLLAMA_BASE_URL must be this computer")

    def _http(self, timeout: float) -> httpx.AsyncClient:
        # No proxy from the environment, and no connection kept for another event loop.
        return httpx.AsyncClient(
            base_url=get_settings().ollama_base_url, timeout=timeout, trust_env=False,
            transport=self._transport, limits=httpx.Limits(max_keepalive_connections=0))

    # --- The one way to the model ---------------------------------------------------------------

    async def ask(self, system: str, question: str, schema: dict[str, Any], *,
                  max_tokens: int, timeout_seconds: float) -> LocalReply:
        """One short question with a fixed form of answer. Never raises, never asks twice."""
        s = get_settings()
        self.calls += 1
        debug_trace.record("ollama_input", system=system, prompt=question, schema=schema)
        started = time.perf_counter()
        reason, body = "ok", {}
        try:
            async with self._http(timeout_seconds) as http:
                resp = await http.post("/api/chat", json={
                    "model": s.ollama_model,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": question}],
                    "stream": False, "keep_alive": s.ollama_keep_alive, "format": schema,
                    "logprobs": True, "top_logprobs": _TOP_LOGPROBS,
                    "options": {"temperature": 0, "seed": _SEED, "num_ctx": s.ollama_num_ctx,
                                "num_predict": max_tokens, **_NO_PENALTIES},
                })
                resp.raise_for_status()
                body = resp.json()
        except httpx.TimeoutException:
            reason = "timeout"
        except httpx.HTTPStatusError as exc:
            reason = "model_unavailable" if exc.response.status_code == 404 else "http_error"
        except httpx.HTTPError:
            reason = "network_error"
        except ValueError:
            reason = "malformed_json"
        wall = round((time.perf_counter() - started) * 1000, 1)

        def ms(name: str) -> float:
            return round(int(body.get(name) or 0) / _NS_PER_MS, 1)

        text = str((body.get("message") or {}).get("content") or "")
        if reason == "ok" and not text:
            reason = "empty"
        reply = LocalReply(
            text=text if reason == "ok" else None, reason=reason,
            tokens_in=int(body.get("prompt_eval_count") or 0),
            tokens_out=int(body.get("eval_count") or 0), load_ms=ms("load_duration"),
            read_ms=ms("prompt_eval_duration"), write_ms=ms("eval_duration"),
            total_ms=ms("total_duration"), wall_ms=wall, choices=_choices(body))
        debug_trace.record("ollama_reply", raw=reply.text, model=s.ollama_model, reason=reason,
                           **reply.timing())
        cost_ledger.note_local(s.ollama_model, reason, input_tokens=reply.tokens_in,
                               output_tokens=reply.tokens_out, ms=wall)
        log.info("llm_call", provider=PROVIDER, model=s.ollama_model, ok=reason == "ok",
                 reason=reason, input_tokens=reply.tokens_in, output_tokens=reply.tokens_out,
                 ms=wall)
        return reply

    # --- The general methods: nothing is sent ---------------------------------------------------

    def _skip(self, method: str, name: str) -> None:
        place = _place()
        self.skipped[place] += 1
        log.info("model_call_skipped", provider=PROVIDER, place=place, method=method, name=name)
        debug_trace.record("model_call_skipped", place=place, method=method, name=name)
        write_row("skipped", place=place, method=method, name=name)

    async def structured(
        self, prompt: str, response_schema: dict[str, Any], *, tier: LlmTier = "fast",
        timeout_seconds: float | None = None, reasoning_effort: ReasoningEffort | None = None,
        system_prefix: str | None = None, schema_name: str = "response",
    ) -> dict[str, Any] | None:
        del prompt, response_schema, tier, timeout_seconds, reasoning_effort, system_prefix
        self._skip("structured", schema_name)
        return None

    async def text(
        self, prompt: str, *, tier: LlmTier = "fast", timeout_seconds: float | None = None,
        temperature: float = 0.2, reasoning_effort: ReasoningEffort | None = None,
        system_prefix: str | None = None,
    ) -> str:
        del prompt, tier, timeout_seconds, temperature, reasoning_effort, system_prefix
        self._skip("text", "text")
        return ""

    async def vision(
        self, prompt: str, image_bytes: bytes, mark_to_element_id: dict[int, str], *,
        timeout_seconds: float | None = None, system_prefix: str | None = None,
    ) -> dict[str, Any] | None:
        del prompt, image_bytes, mark_to_element_id, timeout_seconds, system_prefix
        self._skip("vision", "vision")
        return None

    # --- Health ---------------------------------------------------------------------------------

    def _state(self, status: str) -> LlmHealthState:
        model = get_settings().ollama_model
        return LlmHealthState(
            status=status,  # type: ignore[arg-type]
            active_models={"fast": model, "reasoning": None, "vision": None},
            vision_enabled=False, last_checked_at=time.time())

    def health_state(self) -> LlmHealthState:
        return self._health or self._state("ok")

    async def validate_models(self) -> LlmHealthState:
        """Is Ollama there, and does it have exactly the configured model?"""
        try:
            async with self._http(_HEALTH_TIMEOUT_SECONDS) as http:
                resp = await http.get("/api/tags")
                resp.raise_for_status()
                names = {str(m.get("name")) for m in resp.json().get("models") or []}
            self._health = self._state(
                "ok" if get_settings().ollama_model in names else "model_unavailable")
        except (httpx.HTTPError, ValueError):
            self._health = self._state("down")
        return self._health

    def metrics_snapshot(self) -> dict[str, Any]:
        return {"calls_total": self.calls, "skipped": dict(self.skipped)}
