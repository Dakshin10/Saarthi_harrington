"""Streaming spike: does the Gemini Live API work for action mode? Prints yes, no or unknown.

It opens one Live session, sends one redacted screen and a goal as text, and asks for one
action decision as JSON. It reports connect time, time to first token and total time. The key
comes from the app's own settings (GEMINI_API_KEY in the environment or backend/.env). This
script never prints, logs or stores it.

Usage (from the repo root; the model name must be a Live-capable model on your account):
    python scripts/gemini_live_spike.py --model <live-model-name>
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

SCREEN = (
    "e0|link_or_row|Network & internet|C|[0.05,0.10,0.95,0.16]\n"
    "e1|link_or_row|Connected devices|C|[0.05,0.18,0.95,0.24]\n"
    "e2|link_or_row|Apps|C|[0.05,0.26,0.95,0.32]\n"
)
PROMPT = (
    "You operate an Android phone. Goal: turn on Wi-Fi. Use only element ids from the list; "
    "never coordinates. Reply with one JSON object only: "
    '{"action": "tap", "element_id": "<id>", "reason": "<short>"}.\n'
    f"Elements (id|role|text|flags|bounds):\n{SCREEN}"
)


def _gemini_key() -> str:
    from app.core.config import get_settings

    return (get_settings().gemini_api_key or "").strip()


async def spike(model: str, timeout: float) -> int:
    from google import genai
    from google.genai import types

    key = _gemini_key()
    if not key:
        print("live_api_works: unknown (not tested: GEMINI_API_KEY is not configured)")
        return 2
    client = genai.Client(api_key=key)
    config = types.LiveConnectConfig(response_modalities=["TEXT"], temperature=0.0)
    t0 = time.perf_counter()
    first: float | None = None
    text = ""
    try:
        async with asyncio.timeout(timeout):
            async with client.aio.live.connect(model=model, config=config) as session:
                connected = time.perf_counter()
                await session.send_client_content(
                    turns=types.Content(role="user", parts=[types.Part(text=PROMPT)]),
                    turn_complete=True,
                )
                async for msg in session.receive():
                    if msg.text:
                        first = first or time.perf_counter()
                        text += msg.text
                    if msg.server_content and msg.server_content.turn_complete:
                        break
    except Exception as exc:  # noqa: BLE001 - report the class only; messages can echo requests
        print(f"live_api_works: no ({type(exc).__name__})")
        return 1
    end = time.perf_counter()
    try:
        decision = json.loads(text.strip().removeprefix("```json").removesuffix("```").strip())
        valid = decision.get("element_id") in {"e0", "e1", "e2"}
    except (json.JSONDecodeError, AttributeError):
        valid = False
    print(f"live_api_works: {'yes' if valid else 'no (reply was not a valid decision)'}")
    print(f"connect_ms={round((connected - t0) * 1000)} "
          f"first_token_ms={round(((first or end) - connected) * 1000)} "
          f"total_ms={round((end - t0) * 1000)}")
    return 0 if valid else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True, help="a Live-capable Gemini model name")
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()
    return asyncio.run(spike(args.model, args.timeout))


if __name__ == "__main__":
    raise SystemExit(main())
