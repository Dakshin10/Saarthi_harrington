"""Strict validation of the model's grounding answer.

Anything malformed, out of range or contradictory becomes `analysis_failed` or a "not found"
result. A bad box is never repaired or guessed: it is rejected. Only boxes that pass every check
reach the phone, and the phone validates them again against its own geometry.

State gate: the model also reports the state the user wants (`desired_state`), the state it sees
(`state_assessment`) and an `outcome`. A state reading counts only when it is confident and names
evidence; otherwise it is UNKNOWN. The gate never lets a reply tell the user to tap a switch that
is already in the wanted state, and never marks a task done without evidence.

Progress gate: the model labels where this observation leaves the task (`progress`). The label
is checked against the outcome: GOAL_ACHIEVED only with proven completion, never beside a tap;
a "private screen" label turns the whole reply into `unsafe_screen`; a status indicator
(`actionable` false) is never offered as something to tap.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, replace
from typing import Any

from pydantic import ValidationError

from app.llm.groq import strip_json_fences
from app.vision.gemini import coordinates
from app.vision.gemini.schemas import (
    GESTURE_ACTIONS,
    DesiredState,
    GroundStatus,
    GroundTarget,
    ModelGrounding,
    ModelStateAssessment,
    ModelTarget,
    NextAction,
    Outcome,
    Progress,
    StateAssessment,
)

_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
MAX_ALTERNATIVES = 3
MAX_EVIDENCE = 4
_STATEFUL_TYPES = frozenset({"toggle", "checkbox"})
_BINARY: frozenset[str] = frozenset({"ON", "OFF"})
# A non-switch goal (a search, an open page) is proven only by at least this many named signs.
MIN_GOAL_EVIDENCE = 2
# Labels a reply that still asks for an action may carry.
_ACTION_PROGRESS: frozenset[str] = frozenset(
    {
        "SAME_STEP",
        "ACTION_IN_PROGRESS",
        "EXPECTED_PROGRESS",
        "ALTERNATE_VALID_ROUTE",
        "NEEDS_GUIDANCE",
    }
)


@dataclass(frozen=True)
class Analysis:
    status: GroundStatus
    reason: str
    screen_summary: str | None = None
    target: GroundTarget | None = None
    alternatives: list[GroundTarget] = field(default_factory=list)
    instruction: str | None = None
    expected_next_state: str | None = None
    task_complete: bool = False
    needs_research: bool = False
    understood_goal: str | None = None
    desired_state: DesiredState = "NONE"
    next_action: NextAction = "NONE"
    state_assessment: StateAssessment | None = None
    outcome: Outcome | None = None
    requires_user_action: bool = False
    state_target: GroundTarget | None = None
    progress: Progress | None = None
    goal_evidence: list[str] = field(default_factory=list)


def clean_text(value: str | None, limit: int) -> str | None:
    """Single line, no control characters or links, at most [limit] characters; None if empty."""
    if not value:
        return None
    text = _URL.sub("", _CONTROL.sub(" ", value))
    text = " ".join(text.split())[:limit].strip()
    return text or None


def convert_target(
    t: ModelTarget, submitted: set[str], width: int, height: int
) -> tuple[GroundTarget | None, str]:
    """(target, "ok") or (None, reason)."""
    name = clean_text(t.name, 80)
    if name is None:
        return None, "missing_name"
    if not math.isfinite(t.confidence) or not 0.0 <= t.confidence <= 1.0:
        return None, "confidence_out_of_range"
    refusal = coordinates.box_refusal(t.box_2d)
    if refusal is not None:
        return None, refusal
    norm = coordinates.to_normalized(t.box_2d)
    target = GroundTarget(
        name=name,
        element_type=t.element_type,
        description=clean_text(t.description, 160) or name,
        bounding_box=norm,
        box_px_in_image=coordinates.to_pixels(norm, width, height),
        confidence=round(t.confidence, 4),
        candidate_id=t.candidate_id if t.candidate_id in submitted else None,
        actionable=t.actionable,
        rationale=clean_text(t.why, 120),
    )
    return target, "ok"


def _alternatives(
    raw: list[ModelTarget], submitted: set[str], width: int, height: int
) -> list[GroundTarget]:
    """Each alternative passes the same strict checks as the target; bad ones are dropped."""
    out: list[GroundTarget] = []
    for a in raw[:MAX_ALTERNATIVES]:
        t, _ = convert_target(a, submitted, width, height)
        if t is not None:
            out.append(t)
    return out


def _parse(text: str) -> ModelGrounding | str:
    try:
        data: Any = json.loads(strip_json_fences(text))
    except (ValueError, TypeError):
        return "malformed_response"
    if not isinstance(data, dict):
        return "malformed_response"
    try:
        return ModelGrounding.model_validate(data)
    except ValidationError:
        return "schema_invalid"


def assess_state(raw: ModelStateAssessment | None, min_confidence: float) -> StateAssessment | None:
    """Validated state. A reading without evidence or below [min_confidence] becomes UNKNOWN."""
    if raw is None:
        return None
    evidence = [e for e in (clean_text(x, 80) for x in raw.evidence[:MAX_EVIDENCE]) if e]
    conf = raw.state_confidence if math.isfinite(raw.state_confidence) else 0.0
    conf = min(1.0, max(0.0, conf))
    observed = raw.observed_state
    if observed != "UNKNOWN" and (conf < min_confidence or not evidence):
        observed = "UNKNOWN"
    return StateAssessment(
        subject=clean_text(raw.subject, 80),
        target_holds_state=raw.target_holds_state,
        observed_state=observed,
        state_confidence=round(conf, 4),
        evidence=evidence,
    )


def _is_stateful(target: ModelTarget | None, state: StateAssessment | None) -> bool:
    """The target is the switch or tile whose state the user asked about."""
    if state is not None and state.target_holds_state:
        return True
    return target is not None and target.element_type in _STATEFUL_TYPES


def _satisfied(desired: DesiredState, state: StateAssessment | None) -> bool:
    return desired in _BINARY and state is not None and state.observed_state == desired


def clean_evidence(raw: list[str]) -> list[str]:
    """Distinct, cleaned evidence phrases, at most MAX_EVIDENCE."""
    out: list[str] = []
    for x in raw[: MAX_EVIDENCE * 2]:
        e = clean_text(x, 80)
        if e and e.lower() not in (o.lower() for o in out):
            out.append(e)
    return out[:MAX_EVIDENCE]


def _done_is_proven(
    desired: DesiredState,
    state: StateAssessment | None,
    min_confidence: float,
    goal_evidence: list[str] | None = None,
) -> bool:
    """Completion needs observed evidence.

    ON/OFF goals: the wanted state was seen (a confident, evidenced reading). Other goals (a page
    is open, a search was made): a confident reading that names its evidence, or at least
    MIN_GOAL_EVIDENCE distinct signs of the outcome on this screen.
    """
    if desired in _BINARY:
        return state is not None and bool(state.evidence) and state.observed_state == desired
    if len(goal_evidence or []) >= MIN_GOAL_EVIDENCE:
        return True
    if state is None or not state.evidence:
        return False
    return state.state_confidence >= min_confidence


def _with_progress(a: Analysis, claimed: Progress | None, goal_evidence: list[str]) -> Analysis:
    """Give every reply a progress label consistent with its outcome."""
    progress: Progress
    if a.status == "unsafe_screen":
        progress = "BLOCKED_BY_PRIVACY"
    elif a.status == "analysis_failed":
        progress = "RECOVERABLE_ERROR"
    elif a.task_complete:
        progress = "GOAL_ACHIEVED"
    elif a.outcome == "NEEDS_CLARIFICATION" or a.outcome == "BLOCKED":
        progress = "NEEDS_CLARIFICATION"
    elif claimed in _ACTION_PROGRESS:
        progress = claimed
    else:
        # GOAL_ACHIEVED next to an action, or no label at all: there is still something to do.
        progress = "NEEDS_GUIDANCE"
    return replace(
        a,
        progress=progress,
        goal_evidence=goal_evidence if progress == "GOAL_ACHIEVED" else [],
    )


def analyze(
    text: str,
    *,
    submitted_ids: set[str],
    image_width: int,
    image_height: int,
    min_confidence: float,
    min_state_confidence: float = 0.8,
) -> Analysis:
    parsed = _parse(text)
    if isinstance(parsed, str):
        return _with_progress(Analysis("analysis_failed", parsed), None, [])
    evidence = clean_evidence(parsed.goal_evidence)
    return _with_progress(
        _analyze(
            parsed,
            submitted_ids=submitted_ids,
            image_width=image_width,
            image_height=image_height,
            min_confidence=min_confidence,
            min_state_confidence=min_state_confidence,
            goal_evidence=evidence,
        ),
        parsed.progress,
        evidence,
    )


def _analyze(
    mg: ModelGrounding,
    *,
    submitted_ids: set[str],
    image_width: int,
    image_height: int,
    min_confidence: float,
    min_state_confidence: float,
    goal_evidence: list[str],
) -> Analysis:
    summary = clean_text(mg.screen_summary, 200)
    goal = clean_text(mg.understood_goal, 120)
    desired = mg.desired_state
    state = assess_state(mg.state_assessment, min_state_confidence)
    said = clean_text(mg.instruction, 160)
    common: dict[str, Any] = {
        "understood_goal": goal,
        "desired_state": desired,
        "state_assessment": state,
    }

    def unknown_state() -> StateAssessment | None:
        """Conflicting evidence: the reading is withdrawn, never guessed."""
        if state is None:
            return None
        return state.model_copy(update={"observed_state": "UNKNOWN"})

    # The model judged the screen private: fail closed, whatever else it said.
    if mg.status == "unsafe_screen" or mg.progress == "BLOCKED_BY_PRIVACY":
        return Analysis(
            "unsafe_screen", "model_flagged_sensitive", summary, outcome="BLOCKED", **common
        )

    if mg.outcome == "BLOCKED":
        return Analysis(
            "target_not_found",
            "model_blocked",
            summary,
            instruction=said,
            outcome="BLOCKED",
            **common,
        )

    # 1. The model says the goal already holds (before or after the user acted).
    claims_done = mg.outcome in ("ALREADY_SATISFIED", "VERIFIED_COMPLETE") or (
        mg.outcome is None
        and mg.status == "target_not_found"
        and (mg.task_complete or mg.progress == "GOAL_ACHIEVED")
    )
    if claims_done:
        if not _done_is_proven(desired, state, min_state_confidence, goal_evidence):
            common["state_assessment"] = unknown_state()
            return Analysis(
                "target_not_found",
                "state_unverified",
                summary,
                outcome="NEEDS_CLARIFICATION",
                **common,
            )
        observed_target = None
        if mg.target is not None:
            observed_target, _ = convert_target(mg.target, submitted_ids, image_width, image_height)
        already = mg.outcome != "VERIFIED_COMPLETE"
        return Analysis(
            "target_not_found",
            "already_satisfied" if already else "task_complete",
            summary,
            instruction=said,
            task_complete=True,
            outcome="ALREADY_SATISFIED" if already else "VERIFIED_COMPLETE",
            requires_user_action=False,
            state_target=observed_target,
            **common,
        )

    if mg.outcome == "NEEDS_CLARIFICATION":
        return Analysis(
            "target_not_found",
            "needs_clarification",
            summary,
            instruction=said,
            outcome="NEEDS_CLARIFICATION",
            **common,
        )

    # 2. A question about the screen: an answer in words. Never a tap, so any box is only shown
    #    as "this one" and is marked not actionable.
    action = mg.next_action
    if action == "EXPLAIN":
        shown = None
        if mg.target is not None:
            shown, _ = convert_target(mg.target, submitted_ids, image_width, image_height)
            if shown is not None:
                shown = shown.model_copy(update={"actionable": False})
        return Analysis(
            "target_not_found",
            "explanation",
            summary,
            instruction=said,
            next_action="EXPLAIN",
            outcome="ACTION_REQUIRED",
            requires_user_action=False,
            state_target=shown,
            **common,
        )

    # 3. A gesture (open Quick Settings, scroll, go back) has no target to box.
    if action in GESTURE_ACTIONS:
        return Analysis(
            "target_not_found",
            "gesture_required",
            summary,
            instruction=said,
            expected_next_state=clean_text(mg.expected_next_state, 120),
            next_action=action,
            outcome="ACTION_REQUIRED",
            requires_user_action=True,
            **common,
        )

    stateful = _is_stateful(mg.target, state)
    if mg.status == "target_not_found":
        return Analysis(
            "target_not_found",
            "model_not_found",
            summary,
            instruction=said,
            needs_research=mg.needs_research,
            outcome=mg.outcome or "ACTION_REQUIRED",
            **common,
        )

    # 4. A tap would reverse a setting that is already where the user wants it.
    if stateful and _satisfied(desired, state):
        common["state_assessment"] = unknown_state()
        return Analysis(
            "target_not_found",
            "state_conflict",
            summary,
            outcome="NEEDS_CLARIFICATION",
            **common,
        )
    if stateful and state is not None and state.observed_state in ("DISABLED", "UNAVAILABLE"):
        return Analysis(
            "target_not_found",
            "control_unavailable",
            summary,
            instruction=said,
            outcome="BLOCKED",
            **common,
        )

    alts = _alternatives(mg.alternatives, submitted_ids, image_width, image_height)
    if mg.status == "ambiguous":
        return Analysis(
            "ambiguous",
            "model_ambiguous",
            summary,
            alternatives=alts,
            outcome="ACTION_REQUIRED",
            requires_user_action=True,
            next_action="TAP",
            **common,
        )

    # target_found
    if mg.target is None:
        return Analysis("analysis_failed", "missing_target", summary)
    target, why = convert_target(mg.target, submitted_ids, image_width, image_height)
    if target is None:
        return Analysis("analysis_failed", why, summary)
    if target.confidence < min_confidence:
        return Analysis("target_not_found", "low_confidence", summary, **common)
    # 5. A status icon or a label only shows information: never ask anyone to tap it. The
    #    instruction is dropped because it was written for a tap.
    if not target.actionable:
        return Analysis(
            "target_not_found",
            "target_not_actionable",
            summary,
            outcome="NEEDS_CLARIFICATION",
            **common,
        )
    return Analysis(
        "target_found",
        "target_found",
        summary,
        target=target,
        # Runners-up, for diagnostics and the phone's ambiguity check; never drawn on their own.
        alternatives=alts,
        instruction=said,
        expected_next_state=clean_text(mg.expected_next_state, 120),
        task_complete=False,  # a target to tap means the task is not done yet
        needs_research=False,
        next_action="TAP",
        outcome="ACTION_REQUIRED",
        requires_user_action=True,
        **common,
    )
