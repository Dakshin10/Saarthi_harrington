"""The parts of a request with several steps, read from its own words. No model call.

    Open YouTube and search for X, open the first video, open the comments and type '...'
    -> search, select_result, open_section "comments", type_text '...'

Only what a page can settle by itself is done from the plan: a section that is named once on the
page, and typing the quoted words into the field for that section. Choosing a result stays with the
model. The plan holds names, never places or ids; every step is looked up on the page of the moment,
and when it is not plainly there the model is asked as before.

Typing is a draft: no plan ever sends or posts.
"""
from __future__ import annotations

import re
from typing import Literal, NamedTuple

from app.agent.action_dead_ends import tried_in_vain
from app.agent.action_lookups import initial_search, quoted_comment
from app.agent.action_schemas import ActionRun, WireStep
from app.agent.element_resolver import resolve, resolve_field
from app.agent.schemas import ScreenSnapshot

Kind = Literal["search", "select_result", "open_section", "type_text"]

_SECTION = re.compile(
    r"\b(?:open|go to|show|tap)\s+(?:the |its |that video's )?(?P<name>comments?|description|"
    r"reviews?|ratings?|details|specifications?|playlists?|lyrics|photos|menu|about|episodes)"
    r"(?:\s+(?:section|tab|page|editor|field))?\b", re.IGNORECASE)
_AFTER_A_RESULT = frozenset({"tap", "long_press"})


class Milestone(NamedTuple):
    kind: Kind
    target: str | None = None


def plan_for(goal: str) -> list[Milestone]:
    """The milestones of a search that goes on, or [] when the request is not of that kind."""
    if initial_search(goal) is None:
        return []
    plan = [Milestone("search"), Milestone("select_result")]
    plan += [Milestone("open_section", m.group("name").lower()) for m in _SECTION.finditer(goal)]
    draft = quoted_comment(goal)
    if draft is not None:
        plan.append(Milestone("type_text", draft))
    return plan if len(plan) > 2 else []


def _result_opened(run: ActionRun) -> bool:
    return any(s["action"] in _AFTER_A_RESULT and s.get("rung") == "tree" for s in run.executed)


def _still_to_open(run: ActionRun, sections: list[str]) -> str | None:
    """The first section that nobody has pressed yet, neither the plan nor the model."""
    pressed = [s.get("label", "").casefold() for s in run.executed if s["action"] == "tap"]
    return next((name for name in sections
                 if not any(label.startswith(name) for label in pressed)), None)


def next_from_plan(run: ActionRun, snap: ScreenSnapshot) -> WireStep | None:
    """The next step when the page settles it, or None: then the model decides."""
    if run.mode != "action" or run.steering or run.invalid_streak:
        return None  # corrected or refused: the plan may no longer be what is wanted
    plan = plan_for(run.goal)
    search = initial_search(run.goal)
    if not plan or search is None or snap.package != search["package"]:
        return None
    if not _result_opened(run):
        return None
    sections = [m.target or "" for m in plan if m.kind == "open_section"]
    draft = next((m.target for m in plan if m.kind == "type_text"), None)
    step: WireStep | None = None
    if draft is not None and (field := resolve_field("comment", snap)) is not None:
        step = WireStep(action="type_text", element_id=field.id, text=draft,
                        label=" ".join((field.text or field.desc or "").split())[:60])
        if (field.text or "").strip() == draft:
            return None  # it is there already: the model must not type it twice
    elif not snap.keyboard_visible and (section := _still_to_open(run, sections)) is not None:
        el = resolve(section, snap)
        if el is not None:
            step = WireStep(action="tap", element_id=el.id if el.clickable
                            else el.clickable_ancestor_id,
                            label=" ".join((el.text or el.desc or "").split())[:60])
    return None if step is None or tried_in_vain(run, step, snap) else step
