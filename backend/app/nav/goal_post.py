"""When a plan's goal counts as reached."""
from __future__ import annotations

from app.agent.schemas import Postcondition, PostconditionPackage


def goal_post_for(completion_check: Postcondition, step_count: int) -> Postcondition | None:
    """The check that ends a guide early, or None when there is no reliable one.

    "The app is open" is true right after the first step, so on a longer plan it would end the
    guide there and call the task already done. Without a goal post the phone finishes the guide
    at its last step instead.
    """
    if step_count > 1 and isinstance(completion_check, PostconditionPackage):
        return None
    return completion_check
