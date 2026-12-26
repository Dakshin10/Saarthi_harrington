"""Replays saved Action and Guide runs through the planner, with the model's saved answers.

No phone, no server, no call to a model. Each screen that a phone once sent goes through
action_agent and the safety node again, and the answer is compared with the one that was given then.
A run is followed until the answers differ: from there on the saved screens no longer fit.

    python scripts/replay_action_traces.py <trace dir> [<trace dir> ...] [--backend <dir>] [--json <file>]

A trace dir holds the numbered JSON files that the server writes with DEBUG_TRACE_DIR. They are
private and never committed. The output names actions and reason codes only, never text of a screen
or a request.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

# What would have been sent: kind, to the cheap model, characters without the schema.
SENT: list[tuple[str, bool, int]] = []
DECIDES = "You are Saarthi's action agent"  # the other prompt restates the request


def _events(folder: Path) -> list[dict[str, Any]]:
    """In the order of time: the numbers in the file names start again with every server."""
    events = []
    for path in folder.glob("*.json"):
        try:
            events.append(json.loads(path.read_text(encoding="utf-8")))
        except ValueError:
            continue
    return sorted(events, key=lambda e: e.get("at_ms") or 0)


def load_runs(folders: list[Path]) -> list[list[dict[str, Any]]]:
    """Every run as its list of turns: the phone's message, the model's answers, the reply."""
    runs: list[list[dict[str, Any]]] = []
    for folder in folders:
        turn: dict[str, Any] | None = None
        system = ""
        for event in _events(folder):
            kind = event.get("kind")
            if kind == "request" and str(event.get("path", "")).endswith("/action"):
                turn = {"at": event["at_ms"] / 1000.0, "msg": event["body"], "answers": [], "reply": None}
                if event["body"].get("type") == "action_start":
                    runs.append([])
                if runs:
                    runs[-1].append(turn)
            elif turn is None:
                continue
            elif kind == "gemini_text_input":
                system = str(event.get("system") or "")
            elif kind == "gemini_text_reply":
                turn["answers"].append((system, event.get("raw")))
            elif kind == "reply" and str(event.get("path", "")).endswith("/action"):
                sent = (event.get("body") or {}).get("messages") or []
                turn["reply"] = sent[0] if sent else {}
    return runs


def _shape(message: dict[str, Any]) -> str:
    """What was answered, without any text: "step tap", "ask tap", "done model_done"."""
    kind = str(message.get("type") or "").lower().replace("action_step", "act_step")
    if kind == "action_done":
        return f"end {message.get('outcome')}/{message.get('reason_code')}"
    steps = message.get("steps") or []
    first = steps[0] if steps else {}
    what = f"{first.get('action')} {first.get('element_id') or ''}".strip()
    return ("ask " if kind == "confirm_action" else "step ") + what


async def replay(run: list[dict[str, Any]], aa: Any, understanding: Any, safety: Any,
                 state_cls: Any, clock: list[float]) -> dict[str, Any]:
    first = run[0]["msg"]
    state = state_cls(session_id="replay", install_id="replay", mode="action")
    answers: list[tuple[str, Any]] = []

    def take(for_understanding: bool) -> dict[str, Any] | None:
        for i, (system, raw) in enumerate(answers):
            if system.startswith(DECIDES) != for_understanding:
                del answers[i]
                try:
                    parsed = json.loads(raw) if isinstance(raw, str) else raw
                except ValueError:
                    return None
                return parsed if isinstance(parsed, dict) else None
        missing.append(for_understanding)
        return None

    async def understand(prompt: str) -> dict[str, Any] | None:
        SENT.append(("understanding", False, len(prompt) + len(understanding.UNDERSTAND_PREFIX)))
        return take(True)

    async def decide(prompt: str, *, navigation: bool = False, system: str | None = None,
                     ) -> dict[str, Any] | None:
        SENT.append(("decision", navigation, len(prompt) + len(system or aa.SYSTEM_PREFIX)))
        return take(False)

    for left_over in list(understanding._waiting):  # of a run that was not followed to its end
        understanding.forget(left_over)
    understanding.call_understanding = understand
    aa.call_action_model = decide
    same = 0
    for n, turn in enumerate(run):
        missing: list[bool] = []
        msg, clock[0] = dict(turn["msg"]), turn["at"]
        kind = {"action_start": "ACTION_START", "action_result": "ACTION_RESULT"}.get(msg.get("type"))
        if kind is None or turn["reply"] is None:
            break
        # A decision belongs to its own turn; the restated request may be read one turn later.
        answers[:] = [a for a in answers if not a[0].startswith(DECIDES)] + turn["answers"]
        if kind == "ACTION_RESULT":
            pending = state.action_run or {}
            msg["run_id"], msg["command_id"] = pending.get("run_id"), pending.get("pending_command_id")
        state = state.model_copy(update={
            "event_type": kind, "action_event": msg, "snapshot": msg.get("screen"), "directive": None,
            "transcript": msg.get("goal") if n == 0 else state.transcript})
        state = state.model_copy(update=await aa.action_agent_node(state))
        state = state.model_copy(update=await safety(state))
        directive = dict(state.directive or {})
        old, new = _shape(turn["reply"]), _shape(directive)
        if old != new:
            return {"mode": first.get("mode", "action"), "turns": len(run), "same": same, "old": old, "new": new,
                    "no_answer": bool(missing)}
        same += 1
    return {"mode": first.get("mode", "action"), "turns": len(run), "same": same, "old": None, "new": None,
            "no_answer": False}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--backend", type=Path, default=Path(__file__).resolve().parents[1] / "backend")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    for name in ("DATABASE_URL", "GROQ_API_KEY", "JWT_SECRET"):
        os.environ.setdefault(name, "sqlite+aiosqlite://" if name == "DATABASE_URL" else "replay-placeholder-" * 2)
    os.environ["LLM_PROVIDER"], os.environ["GEMINI_API_KEY"] = "groq", ""
    os.environ["LOG_LEVEL"], os.environ["VISION_CLOUD_ENABLED"] = "CRITICAL", "false"
    sys.path.insert(0, str(args.backend.resolve()))
    os.chdir(args.backend)
    import structlog

    structlog.configure(processors=[lambda *_: (_ for _ in ()).throw(structlog.DropEvent())])
    from app.agent import action_understanding
    from app.agent.nodes import action_agent
    from app.agent.nodes.safety import safety_node
    from app.agent.state import SessionState

    clock = [time.time()]
    time.time = lambda: clock[0]  # type: ignore[assignment]
    results = []
    for number, run in enumerate(load_runs(args.folders)):
        try:
            found = await replay(run, action_agent, action_understanding, safety_node, SessionState, clock)
        except Exception as exc:  # one broken trace must not hide the others
            found = {"mode": "?", "turns": len(run), "same": 0, "old": "error", "new": type(exc).__name__,
                     "no_answer": False}
        results.append({"run": number, **found})
    print(f"{len(results)} runs, {sum(r['turns'] for r in results)} turns, "
          f"{sum(r['same'] for r in results)} turns answered as before, "
          f"{sum(r['old'] is None for r in results)} runs the same to the end")
    changed = collections.Counter((r["mode"], r["old"], r["new"]) for r in results if r["old"])
    for (mode, old, new), count in changed.most_common():
        print(f"{count:4} {mode:7} {old}  ->  {new}")
    for kind in ("understanding", "decision"):
        sizes = [n for k, _, n in SENT if k == kind]
        cheap = sum(k == kind and c for k, c, _ in SENT)
        print(f"{kind}: {len(sizes)} model calls, {cheap} to the cheap model, "
              f"{sum(sizes) // max(1, len(sizes))} characters each")
    if args.json:
        args.json.write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
