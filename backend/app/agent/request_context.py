"""What carries over between two requests: the last task, pending choices, recent words.

Everything kept here is masked and short. Medicine questions never reach the backend, so they
can never be part of this context.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.companion.sensitive import redact_for_companion

if TYPE_CHECKING:
    from app.agent.state import SessionState

MAX_CONTEXT_TURNS = 3
MAX_CONTEXT_CHARS = 120


def _short(text: str | None) -> str:
    return redact_for_companion(" ".join((text or "").split()))[:MAX_CONTEXT_CHARS]


def seed_turns(recent_requests: list[str] | None) -> list[dict[str, str]]:
    """Her last few requests from an earlier session, oldest first, masked."""
    said = [_short(text) for text in recent_requests or []]
    return [{"role": "user", "text": text} for text in said if text][-MAX_CONTEXT_TURNS:]


def make_previous_task(app: str | None, goal: str | None) -> dict[str, str] | None:
    clean_goal = _short(goal)
    if not clean_goal:
        return None
    return {"app": _short(app), "goal": clean_goal}


def previous_task_block(previous_task: dict[str, str] | None) -> str:
    """Prompt line for follow-ups such as "bigger" or "and in WhatsApp also"; "" when none."""
    if not previous_task or not previous_task.get("goal"):
        return ""
    app = previous_task.get("app")
    where = f" in {app}" if app else ""
    return f"Task she just asked for: {previous_task['goal']}{where}\n"


def match_pending_choice(state: SessionState) -> dict[str, str] | None:
    """The button she was offered and has now tapped or said, whatever language its label is in."""
    said = (state.transcript or "").strip().rstrip(".,!?।").casefold()
    if not said:
        return None
    for choice in state.pending_choices:
        if choice.get("label", "").strip().casefold() == said:
            return choice
    return None


def settle_request(state: SessionState, update: dict[str, Any]) -> dict[str, Any]:
    """Finish one request: remember a task that starts, and allow one question per request."""
    directive = update.get("directive")
    asks = isinstance(directive, dict) and directive.get("type") == "ASK"
    settled = {
        "clarifications_asked": 1 if asks and state.clarifications_asked == 0 else 0,
        "pending_choices": update.get("pending_choices", []) if asks else [],
    }
    starts_task = update.get("intent_class") == "task" and directive is None
    if starts_task:
        task = make_previous_task(update.get("app"), update.get("goal"))
        if task is not None:
            settled["previous_task"] = task
    return {**update, **settled}
