"""Sico-GUI (Microsoft, MIT) through llama-server on this computer, for `LLM_PROVIDER=sico`.

Two questions are asked here and nowhere else: what a request means in plain English
(action_understanding), and what to do next on the screen in the picture
(app/agent/sico_step.py).
Every other model question stays unanswered, as with `ollama`, and no cloud model takes over.
"""

from __future__ import annotations

import base64
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.core import debug_trace
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import cost_ledger
from app.llm.ollama import _LOCAL_HOSTS, OllamaLLMClient
from app.llm.types import LlmHealthState, LlmTier, ReasoningEffort

log = get_logger(__name__)

PROVIDER = "sico"
# Microsoft's own system prompt: the model was trained with exactly these words.
SYSTEM = (Path(__file__).parent / "sico_system_prompt.txt").read_text(encoding="utf-8").strip()
_ANSWER_TOKENS = 512
_REWRITE_TOKENS = 100
_HEALTH_TIMEOUT_SECONDS = 2.0
_SAID = re.compile(r"The user said:\s*(?P<said>.+)", re.DOTALL)
REWRITE = (
    "Rewrite this request of a phone user in India as ONE short, clear English instruction for an "  # noqa: E501
    "Android phone. The request may be in English, Tamil, Hindi, Telugu, Kannada or Malayalam, or a "  # noqa: E501
    "mix in English letters. Keep every name, number and message text exactly. Add nothing that was "  # noqa: E501
    'not asked. For a switch say "Turn on" or "Turn off". Answer with the instruction only.\n\n'
    "Request: "
)


class SicoLLMClient(OllamaLLMClient):
    """Like the Ollama client it answers no general question; [look] and the rewrite are its own."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        super().__init__(transport)
        if (urlsplit(get_settings().sico_base_url).hostname or "") not in _LOCAL_HOSTS:
            raise ValueError("SICO_BASE_URL must be this computer")

    def _http(self, timeout: float) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=get_settings().sico_base_url,
            timeout=timeout,
            trust_env=False,
            transport=self._transport,
            limits=httpx.Limits(max_keepalive_connections=0),
        )

    async def _chat(
        self,
        what: str,
        messages: list[dict[str, Any]],
        *,
        tokens: int,
        think: bool,
        timeout_seconds: float,
    ) -> tuple[str | None, str, float]:
        """(answer, reason, milliseconds). Never raises, asks once, never keeps the picture."""
        model = get_settings().sico_model
        self.calls += 1
        started = time.perf_counter()
        text, reason, usage = None, "ok", {}
        try:
            async with self._http(timeout_seconds) as http:
                resp = await http.post(
                    "/v1/chat/completions",
                    json={
                        "model": model,
                        "messages": messages,
                        "temperature": 0,
                        "max_tokens": tokens,
                        "cache_prompt": True,
                        "chat_template_kwargs": {"enable_thinking": think},
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                message = body["choices"][0]["message"]
                text = str(message.get("content") or "").rsplit("</think>", 1)[-1].strip() or None
                usage = body.get("usage") or {}
                reason = "ok" if text else "empty"
        except httpx.TimeoutException:
            reason = "timeout"
        except httpx.HTTPStatusError:
            reason = "http_error"
        except httpx.HTTPError:
            reason = "network_error"
        except (ValueError, KeyError, IndexError, TypeError):
            reason = "malformed_json"
        ms = round((time.perf_counter() - started) * 1000, 1)
        tokens_in = int(usage.get("prompt_tokens") or 0)
        tokens_out = int(usage.get("completion_tokens") or 0)
        debug_trace.record(
            "sico_reply",
            what=what,
            raw=text,
            reason=reason,
            ms=ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        cost_ledger.note_local(
            model, reason, input_tokens=tokens_in, output_tokens=tokens_out, ms=ms
        )
        log.info(
            "llm_call",
            provider=PROVIDER,
            model=model,
            what=what,
            ok=reason == "ok",
            reason=reason,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            ms=ms,
        )
        return text, reason, ms

    async def suggest_page(self, request: str, choices: tuple[str, ...]) -> tuple[str | None, str]:
        """One public page name, never a command. No screen, history or account information."""
        instructions = (
            "Which phone Settings page would help? Return just one exact name from this list: "
            + ", ".join(choices)
            + ". If unclear, unrelated, or multiple pages are needed, return NONE."
        )
        try:
            async with self._http(4.0) as http:
                response = await http.post("/v1/chat/completions", json={
                    "model": get_settings().sico_model,
                    "messages": [{"role": "system", "content": instructions},
                                 {"role": "user", "content": request}],
                    "temperature": 0, "max_tokens": 10,
                    "chat_template_kwargs": {"enable_thinking": False},
                    "cache_prompt": False,
                })
                response.raise_for_status()
                reply = response.json()["choices"][0]["message"]["content"].strip()
        except httpx.TimeoutException:
            return None, "timeout"
        except httpx.HTTPError:
            return None, "unavailable"
        except (AttributeError, ValueError, TypeError, KeyError, IndexError):
            return None, "malformed"
        choice = next((name for name in choices if name.casefold() == reply.casefold()), None)
        return choice, "suggested" if choice else "unsure"

    async def look(
        self, question: str, jpeg: bytes, *, timeout_seconds: float
    ) -> tuple[str | None, str, float]:
        """What to do next on the screen in the picture, in the form Sico was trained for."""
        debug_trace.record("sico_input", prompt=question, image_bytes=len(jpeg))
        url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
        return await self._chat(
            "look",
            [
                {"role": "system", "content": SYSTEM},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": question},
                        {"type": "image_url", "image_url": {"url": url}},
                    ],
                },
            ],
            tokens=_ANSWER_TOKENS,
            think=True,
            timeout_seconds=timeout_seconds,
        )

    async def structured(
        self,
        prompt: str,
        response_schema: dict[str, Any],
        *,
        tier: LlmTier = "fast",
        timeout_seconds: float | None = None,
        reasoning_effort: ReasoningEffort | None = None,
        system_prefix: str | None = None,
        schema_name: str = "response",
    ) -> dict[str, Any] | None:
        said = _SAID.search(prompt)
        if schema_name != "action_understanding" or said is None:
            return await super().structured(
                prompt,
                response_schema,
                tier=tier,
                timeout_seconds=timeout_seconds,
                reasoning_effort=reasoning_effort,
                system_prefix=system_prefix,
                schema_name=schema_name,
            )
        text, _, _ = await self._chat(
            "rewrite",
            [{"role": "user", "content": REWRITE + said["said"].strip()}],
            tokens=_REWRITE_TOKENS,
            think=False,
            timeout_seconds=timeout_seconds or 6.0,
        )
        if text is None:
            return None
        return {"command": text.splitlines()[0].strip().strip('"').rstrip(".")}

    def _state(self, status: str) -> LlmHealthState:
        return LlmHealthState(
            status=status,  # type: ignore[arg-type]
            active_models={"fast": get_settings().sico_model, "reasoning": None, "vision": None},
            vision_enabled=False,
            last_checked_at=time.time(),
        )

    async def validate_models(self) -> LlmHealthState:
        try:
            async with self._http(_HEALTH_TIMEOUT_SECONDS) as http:
                up = (await http.get("/health")).is_success
            self._health = self._state("ok" if up else "down")
        except httpx.HTTPError:
            self._health = self._state("down")
        return self._health
