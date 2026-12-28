"""Before a phone test with Sico: is the phone there, does the model answer, how fast?

    cd backend
    .venv/Scripts/python.exe ../scripts/sico_check.py

It takes one picture of the phone, asks Sico one question and throws the picture away. It also warms
the model up, so the first real step is not the slow one.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


async def main() -> int:
    from app.agent import sico_step
    from app.llm.sico import SicoLLMClient

    picture = sico_step.take_picture()
    if picture is None:
        print("No picture from the phone. Connect the cable, unlock it and allow USB debugging.")
        return 1
    client = SicoLLMClient()
    for turn in ("first answer", "second answer"):
        text, reason, ms = await client.look(
            "Task:\nOpen the Settings app\n\nHistory:", picture, timeout_seconds=180
        )
        if text is None:
            print(f"Sico did not answer ({reason}). Is llama-server running?")
            return 1
        print(f"Sico, {turn}: {ms / 1000:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
