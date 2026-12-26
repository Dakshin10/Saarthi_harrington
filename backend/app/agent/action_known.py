"""Which requests action mode can start without asking a model."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.agent.action_apps import explicit_app_search, only_opens
from app.agent.action_brightness import match_brightness, match_ring_volume
from app.agent.action_calculator import match_sum
from app.agent.action_calling import parse_call_goal
from app.agent.action_intents import match_intent
from app.agent.action_messaging import parse_message_goal
from app.agent.action_notes import match_note
from app.agent.action_settings import match_setting
from app.agent.action_text_size import match_text_size


def local_day(event: dict[str, Any]) -> date:
    """Today on the phone, or on the server when the phone did not say."""
    raw = event.get("local_date")
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            pass
    return date.today()


def recipe_plan_for(goal: str) -> dict[str, Any] | None:
    """A local recipe plan for a known on/off Settings task, or None. Zero model calls."""
    from app.agent.intent_fidelity import extract_direction
    from app.agent.nodes.plan import _plan_from_recipe
    from app.recipes.loader import find_recipe

    try:
        direction = extract_direction(goal)
    except Exception:
        direction = None
    if direction not in ("on", "off"):
        return None
    recipe = find_recipe([goal], app_package="com.android.settings")
    if recipe is None:
        return None
    plan = _plan_from_recipe(recipe, goal)
    if plan is None:
        return None
    data = plan.model_dump()
    data["_direction"] = direction
    return data


def rung_knows(goal: str, today: date, language: str) -> bool:
    """True when a rung without a model already understands [goal] as it was said."""
    return (match_intent(goal, today, language) is not None
            or recipe_plan_for(goal) is not None or match_setting(goal) is not None
            or match_text_size(goal) is not None or match_brightness(goal) is not None
            or match_ring_volume(goal) is not None or match_note(goal) is not None
            or only_opens(goal) is not None or explicit_app_search(goal)
            or match_sum(goal) is not None or parse_message_goal(goal) is not None
            or parse_call_goal(goal) is not None)
