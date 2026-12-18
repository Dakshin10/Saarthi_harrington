"""
App-map planner: plans over a crawled navigation map of a real app.

Maps live in app/nav/app_maps/<package>.json and are produced by tools/app_crawler/crawl_app.py
(read-only ADB crawl). The LLM only *chooses the destination control* that satisfies the user's
goal; the route to it is computed deterministically from the map's edges, so every step targets
a label that really exists in the app.
"""
from __future__ import annotations

import contextlib
import json
import re
import uuid
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.agent.schemas import (
    AssistSpec,
    Plan,
    PostconditionAnyOfLabels,
    PostconditionPackage,
    StepSpec,
    TargetSpec,
)
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import get_llm_client

log = get_logger(__name__)

_MAPS_DIR = Path(__file__).parent / "app_maps"
_MAX_CANDIDATES = 400
_MIN_CONFIDENCE = 0.45
_HOME_PAGE = "home"

_PICK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "target_id": {"type": "string"},
        "confidence": {"type": "number"},
    },
    "required": ["target_id", "confidence"],
    "additionalProperties": False,
}

_RUNTIME_CAPTIONS = {
    "list_item": "Tap the chat or name of the person",
}

NAV_CHROME_LABELS: frozenset[str] = frozenset({
    "back",
    "navigate up",
    "go back",
    "close",
    "cancel",
    "dismiss",
    "பின் செல்",
    "ரத்து",
    "மூடு",
    "पीछे",
    "रद्द करें",
    "बंद करें",
    "ಹಿಂದೆ",
    "ರದ್ದು",
    "ಮುಚ್ಚು",
    "వెనక్కి",
    "రద్దు",
    "మూసివేయి",
    "പിന്നോട്ട്",
    "റദ്ദാക്കുക",
    "അടയ്ക്കുക",
})

_GOAL_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "and", "app", "can", "change", "could", "decrease", "do", "for",
    "help", "how", "i", "in", "increase", "is", "it", "make", "maybe", "me",
    "my", "of", "on", "open", "phone", "please", "set", "settings", "the", "to",
    "turn", "up", "down", "whatsapp", "with", "you", "your",
})

_GOAL_SYNONYMS: dict[str, set[str]] = {
    "font": {"font", "text", "letter", "letters", "size", "display"},
    "text": {"font", "text", "letter", "letters", "size", "display"},
    "letter": {"font", "text", "letter", "letters", "size", "display"},
    "letters": {"font", "text", "letter", "letters", "size", "display"},
    "sound": {"sound", "volume", "audio", "ringtone", "media", "speaker"},
    "volume": {"sound", "volume", "audio", "ringtone", "media", "speaker"},
    "loud": {"sound", "volume", "audio", "speaker"},
    "hear": {"sound", "volume", "audio", "speaker"},
    "dark": {"brightness", "dark", "theme", "night", "display"},
    "bright": {"brightness", "light", "display"},
    "brightness": {"brightness", "dark", "light", "display"},
    "internet": {"wifi", "wi-fi", "network", "mobile", "data", "internet"},
    "wifi": {"wifi", "wi-fi", "network", "internet"},
    "call": {"call", "calls", "voice", "video", "dial"},
    "son": {"call", "chat", "message", "contact"},
    "photo": {"camera", "gallery", "photo", "photos", "attach", "media"},
}


def is_nav_chrome_label(label: str | None) -> bool:
    return bool(label) and _head(label).lower() in NAV_CHROME_LABELS


def _target_matches_goal(goal: str, target: MapControl, page_title: str) -> bool:
    if is_nav_chrome_label(target.label):
        return False
    tokens = [
        tok for tok in re.findall(r"[a-z0-9]+", goal.lower())
        if tok not in _GOAL_STOPWORDS and len(tok) >= 2
    ]
    if not tokens:
        return True
    surface = f"{target.label} {page_title}".lower()
    surface_tokens = set(re.findall(r"[a-z0-9]+", surface))
    expanded_match = False
    for tok in tokens:
        candidates = _GOAL_SYNONYMS.get(tok, {tok})
        if candidates & surface_tokens or any(c in surface for c in candidates if len(c) >= 4):
            expanded_match = True
            break
    if not expanded_match:
        return False
    # If the user asked for a specific setting noun (e.g. font/text/size), do not accept a parent section
    # like "Chats" when neither the control label nor its page path mentions that setting.
    specific_nouns = {"font", "text", "letter", "letters", "wallpaper", "ringtone", "brightness", "volume", "bluetooth", "wifi"}
    asked_specific = [t for t in tokens if t in specific_nouns]
    if asked_specific:
        target_head_tokens = set(re.findall(r"[a-z0-9]+", _head(target.label).lower()))
        for t in asked_specific:
            syns = _GOAL_SYNONYMS.get(t, {t})
            if not (syns & target_head_tokens) and not (syns & set(re.findall(r"[a-z0-9]+", page_title.lower()))):
                return False
    return True


@dataclass(frozen=True)
class MapControl:
    cid: str
    page_id: str
    label: str
    region: str | None
    toggle: bool
    runtime: str | None = None


@lru_cache(maxsize=16)
def load_app_map(package: str) -> dict[str, Any] | None:
    path = _MAPS_DIR / f"{package}.json"
    if not path.is_file():
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else None
    except (OSError, ValueError):
        log.warning("app_map_unreadable", package=package)
        return None


def has_app_map(package: str | None) -> bool:
    return bool(package) and load_app_map(str(package)) is not None


def _head(label: str) -> str:
    """'Calls, ongoing call' -> 'Calls' (apps append live state after a comma)."""
    return label.split(",")[0].strip()


def _controls(app_map: dict[str, Any]) -> list[MapControl]:
    out: list[MapControl] = []
    for pid, page in app_map.get("pages", {}).items():
        seen: set[str] = set()
        for idx, c in enumerate(page.get("controls", [])):
            label = str(c.get("label") or "").strip()
            key = _head(label).lower()
            if not label or key in seen or key in NAV_CHROME_LABELS:
                continue
            seen.add(key)
            out.append(MapControl(
                cid=f"{pid}#{idx}", page_id=pid, label=label, region=c.get("region"),
                toggle=bool(c.get("toggle")), runtime=c.get("runtime"),
            ))
    return out[:_MAX_CANDIDATES]


def _page_titles(app_map: dict[str, Any]) -> dict[str, str]:
    titles: dict[str, str] = {}
    for pid, page in app_map.get("pages", {}).items():
        path = [_head(p) for p in page.get("path", []) if p]
        titles[pid] = " > ".join(path) if path else "Home"
    return titles


def _route(app_map: dict[str, Any], dest_page: str) -> list[dict[str, Any]] | None:
    """Shortest edge path from home to dest_page (BFS)."""
    if dest_page == _HOME_PAGE:
        return []
    adj: dict[str, list[dict[str, Any]]] = {}
    for e in app_map.get("edges", []):
        adj.setdefault(str(e["from"]), []).append(e)
    prev: dict[str, dict[str, Any]] = {}
    q: deque[str] = deque([_HOME_PAGE])
    seen = {_HOME_PAGE}
    while q:
        cur = q.popleft()
        for e in adj.get(cur, []):
            nxt = str(e["to"])
            if nxt in seen:
                continue
            seen.add(nxt)
            prev[nxt] = e
            if nxt == dest_page:
                path: list[dict[str, Any]] = []
                node = nxt
                while node != _HOME_PAGE:
                    edge = prev[node]
                    path.append(edge)
                    node = str(edge["from"])
                return list(reversed(path))
            q.append(nxt)
    return None


def _region_of(app_map: dict[str, Any], page_id: str, label: str) -> str | None:
    for c in app_map.get("pages", {}).get(page_id, {}).get("controls", []):
        if c.get("label") == label:
            region = c.get("region")
            return region if isinstance(region, str) else None
    return None


def _tap_step(idx: int, label: str, region: str | None, package: str,
              runtime: str | None = None, toggle: bool = False) -> StepSpec:
    if runtime:
        cap = _RUNTIME_CAPTIONS.get(runtime, "Tap the item you want")
        target = TargetSpec(labels=[], roles=[runtime], region_hint="middle_center",
                            package=package)
    else:
        head = _head(label)
        cap = f"{'Turn on' if toggle else 'Tap'} {head}"
        target = TargetSpec(labels=list(dict.fromkeys([label, head])), region_hint=region,
                            package=package)
    return StepSpec(
        step_id=f"map_{idx}",
        instruction_key=f"map_{idx}",
        target_spec=target,
        speech_text=f"{cap}.",
        caption_text=cap,
        expected_after=PostconditionPackage(package=package),
    )


def _chain_postconditions(steps: list[StepSpec], package: str) -> list[StepSpec]:
    """A step is done when the NEXT step's control is on screen (package alone is too weak:
    e.g. 'pick a chat' would complete instantly on the app's home screen)."""
    chained: list[StepSpec] = []
    for i, step in enumerate(steps):
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        if nxt is not None and nxt.target_spec.labels and step.assist is None:
            post = PostconditionAnyOfLabels(
                any_of_labels=list(nxt.target_spec.labels), package=package,
            )
            chained.append(step.model_copy(update={"expected_after": post}))
        else:
            chained.append(step)
    return chained


def _build_plan(app_map: dict[str, Any], target: MapControl, goal: str,
                current_package: str | None) -> Plan | None:
    package = str(app_map["package"])
    route = _route(app_map, target.page_id)
    if route is None:
        return None
    steps: list[StepSpec] = []
    if current_package != package:
        app_label = str(app_map.get("app_label") or package.rsplit(".", 1)[-1].title())
        steps.append(StepSpec(
            step_id="map_open",
            instruction_key="open_app",
            target_spec=TargetSpec(labels=[app_label], package=package),
            speech_text=f"Let's open {app_label}.",
            caption_text=f"Open {app_label}",
            expected_after=PostconditionPackage(package=package),
            assist=AssistSpec(type="OPEN_APP", package=package),
        ))
    for e in route:
        lbl = str(e.get("label") or "")
        steps.append(_tap_step(
            len(steps) + 1, lbl, _region_of(app_map, str(e["from"]), lbl),
            package, runtime=e.get("runtime"),
        ))
    steps.append(_tap_step(len(steps) + 1, target.label, target.region, package,
                           runtime=target.runtime, toggle=target.toggle))
    steps = _chain_postconditions(steps, package)
    return Plan(
        plan_id=f"plan_{uuid.uuid4().hex[:12]}",
        recipe_id=f"appmap.{package}.{target.cid}",
        plan_version=1,
        goal=goal,
        app_package=package,
        steps=steps,
        completion_check=PostconditionPackage(package=package),
    )


def _catalog(controls: list[MapControl], titles: dict[str, str]) -> str:
    return "\n".join(
        f"{c.cid} | {titles.get(c.page_id, c.page_id)} | {c.label}"
        + (" (switch)" if c.toggle else "")
        + (" (user picks one)" if c.runtime else "")
        for c in controls
    )


async def plan_from_app_map(
    *,
    package: str,
    goal: str,
    current_package: str | None = None,
) -> tuple[Plan, float] | None:
    """Pick the destination control for `goal` from the crawled map and route to it."""
    app_map = load_app_map(package)
    if app_map is None or not goal.strip():
        return None
    controls = _controls(app_map)
    by_id = {c.cid: c for c in controls}
    titles = _page_titles(app_map)
    prompt = (
        f"User goal (any language): {goal}\n"
        f"App: {package}\n"
        "Below is every control in this app as 'id | screen | control'. Pick the ONE control "
        "the user must finally tap to do exactly what they asked (the destination, not the "
        "first step). Prefer the most direct control. If the goal involves a person (call, "
        "message), pick the control that starts that action: a call/message control on a "
        "person's screen if listed, otherwise the button that starts a new call or chat (the "
        "user picks the person next). If the exact setting or control is NOT listed, return "
        "target_id='none' with confidence=0.0 — never pick a broad parent section instead.\n"
        f"{_catalog(controls, titles)}"
    )
    raw: dict[str, Any] | None = None
    with contextlib.suppress(Exception):
        raw = await get_llm_client().structured(
            prompt,
            _PICK_SCHEMA,
            tier="fast",
            reasoning_effort="low",
            timeout_seconds=get_settings().llm_intent_timeout_seconds,
            schema_name="app_map_pick",
        )
    if not raw:
        return None
    target = by_id.get(str(raw.get("target_id") or "").strip())
    conf = float(raw.get("confidence") or 0.0)
    if target is None or conf < _MIN_CONFIDENCE:
        log.info("app_map_no_target", package=package, picked=raw.get("target_id"), conf=conf)
        return None
    if not _target_matches_goal(goal, target, titles.get(target.page_id, "")):
        log.info("app_map_weak_pick_rejected", package=package, target=target.label, conf=conf)
        return None
    plan = _build_plan(app_map, target, goal, current_package)
    if plan is None:
        log.info("app_map_unreachable", package=package, target=target.cid)
        return None
    log.info("app_map_plan", package=package, target=target.label, steps=len(plan.steps))
    return plan, conf
