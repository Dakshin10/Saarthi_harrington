"""Which model gets a decision of the action loop. Fixed rules, no model call.

A first decision may go to the cheap model (`GEMINI_NAVIGATION_MODEL`). Whatever is risky, unclear
or was already answered badly goes to the main model (`GEMINI_MODEL`), which is also what answers
when the cheap one fails. The route never changes what is allowed: every answer passes the same
validation, the same proof of "done" and the same safety node.

`AI_ROUTING_POLICY`: "routine" sends plain English navigation to the cheap model; "wide" sends every
low-risk first decision there, in all languages and in guide mode; "off" sends none. A pinned
`ACTION_STEP_MODEL` switches routing off too.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.agent.action_prompt import routine_navigation, vision_may_help
from app.agent.action_schemas import ActionRun
from app.agent.schemas import ScreenSnapshot
from app.core.config import get_settings
from app.safety.policy import is_financial_package

# Something that reaches other people, costs money or cannot be undone.
_RISKY = re.compile(
    r"\b(?:send|share|publish|post|reply|delete|remove|erase|reset|buy|order|pay|payment|book|"
    r"install|uninstall|transfer|password|pin|otp|call|message|email|subscribe|unsubscribe|"
    r"permission|address|account)\b|அனுப்பு|நீக்கு|भेज|हटा|मिटा", re.IGNORECASE)


_MAY_REPEAT = frozenset({"wait", "scroll_down", "scroll_up", "back", "home"})


@dataclass(frozen=True)
class Route:
    cheap: bool
    reason: str


def goes_in_circles(run: ActionRun) -> bool:
    """The same press or the same typing a second time in one run. Every repeat looks like a fresh
    first try, so without this the cheap model may go round until the steps are used up. Waiting,
    scrolling and going back are repeated in good runs too."""
    seen: set[tuple[str, str]] = set()
    for step in run.executed:
        key = (step.get("action", ""), step.get("label", "").casefold())
        if key[0] not in _MAY_REPEAT and key in seen:
            return True
        seen.add(key)
    return False


def _why_not_cheap(run: ActionRun, snap: ScreenSnapshot, attempt: int) -> str | None:
    if attempt:
        return "corrective"
    if run.invalid_streak or run.no_effect:
        return "after_failed_step"
    if run.steering:
        return "user_correction"
    if snap.sensitive or is_financial_package(snap.package):
        return "sensitive_screen"
    if not snap.elements:
        return "empty_screen"
    if vision_may_help(run, snap):
        return "vision"
    if _RISKY.search(f"{run.goal} {run.spoken or ''}"):
        return "risky_goal"
    return None


def route_action(run: ActionRun, snap: ScreenSnapshot, attempt: int) -> Route:
    s = get_settings()
    if s.action_step_model:
        return Route(False, "pinned_model")
    if (s.ai_routing_policy == "off" or not s.gemini_navigation_model.strip()
            or s.gemini_use_enterprise):
        return Route(False, "routing_off")
    if goes_in_circles(run):
        return Route(False, "in_circles")
    if s.ai_routing_policy == "routine":
        if attempt:
            return Route(False, "corrective")
        cheap = routine_navigation(run, snap)
        return Route(cheap, "routine" if cheap else "not_routine")
    why = _why_not_cheap(run, snap, attempt)
    return Route(why is None, why or "low_risk")


# --- Categories for the cost report: words only, nothing of the request is kept ----------------

_TASKS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(rf"\b(?:{words})\b", re.IGNORECASE)) for name, words in (
        ("messaging", "message|whatsapp|send|email|mail|gmail|chat|telegram|call"),
        ("travel", "uber|rapido|ola|cab|auto|route|directions|maps?"),
        ("shopping", "flipkart|amazon|myntra|meesho|zepto|blinkit|instamart|price|buy|product"),
        ("food", "zomato|swiggy|restaurant|biryani|dosa"),
        ("media", "youtube|spotify|song|songs|video|videos|trailer|film|movie|play|watch"),
        ("settings", "settings?|bluetooth|wi-?fi|brightness|battery|storage|volume|mode"),
        ("tools", "alarm|timer|calendar|reminder|note|clock|calculator|calculate"),
        ("search", "search|find|look for|show"),
    ))
_APPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("launcher", ("launcher",)),
    ("settings", ("com.android.settings",)),
    ("media", ("youtube", "spotify", "hotstar", "netflix", "music", "letterboxd")),
    ("shopping", ("flipkart", "amazon", "myntra", "meesho", "zepto", "grofers", "blinkit",
                  "lenskart", "vending", "samsungapps")),
    ("food", ("zomato", "swiggy")),
    ("travel", ("ubercab", "rapido", "apps.maps", "olacabs")),
    ("messaging", ("whatsapp", "messaging", "telegram", "android.gm")),
)


def task_category(goal: str) -> str:
    return next((name for name, words in _TASKS if words.search(goal)), "other")


def app_category(package: str | None) -> str:
    name = (package or "").lower()
    return next((kind for kind, parts in _APPS if any(p in name for p in parts)), "other")
