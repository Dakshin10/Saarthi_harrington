"""Contracts for visual grounding (Gemini 4 Hydrogen) and visual research (Search grounding).

Three layers, each strictly validated:
- `GroundRequest` / `ResearchRequest`: what the phone sends.
- `ModelGrounding`: what the model must return (also sent to the model as its response schema).
- `GroundResponse` / `ResearchResponse`: what the API returns after validation.

Coordinates: the model answers in Gemini's 0-1000 normalized `[y_min, x_min, y_max, x_max]`
space over the submitted image. The API returns that box plus its pixel box in the submitted
image. Display geometry never reaches the server: the phone maps image px to screen px and
validates the box against its own evidence before anything is drawn.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.vision.schemas import (
    CANDIDATE_ID_PATTERN,
    RedactionAttestation,
    ScreenPolicy,
    VisionCandidateIn,
)

NORMALIZED_MAX = 1000
COORDINATE_SPACE: Final = "normalized_0_1000"

Language = Literal["en", "ta", "hi", "kn", "te", "ml"]

ElementType = Literal[
    "button",
    "icon_button",
    "menu_item",
    "tab",
    "toggle",
    "checkbox",
    "text_field",
    "link",
    "list_item",
    "image",
    "thumbnail",
    "card",
    "other",
]

ModelStatus = Literal["target_found", "target_not_found", "ambiguous", "unsafe_screen"]

# State-aware guidance. The model compares what the user asked for with what the screen shows,
# so Saarthi never tells someone to tap a switch that is already where they want it.
TargetState = Literal["ON", "OFF", "PARTIALLY_ENABLED", "DISABLED", "UNAVAILABLE", "UNKNOWN"]
# NONE: the goal is not a two-state setting (open a page, send a message, change a size).
DesiredState = Literal["ON", "OFF", "NONE"]
# What the user should do next. TAP needs a target; every other action has none.
NextAction = Literal[
    "TAP",
    "SWIPE_DOWN_FROM_TOP",
    "SWIPE_UP",
    "SWIPE_LEFT",
    "SWIPE_RIGHT",
    "SCROLL_DOWN",
    "SCROLL_UP",
    "GO_BACK",
    "GO_HOME",
    "TYPE_TEXT",
    # Answer a question about the screen ("what is this icon?"): words only, never a tap.
    "EXPLAIN",
    "NONE",
]
Outcome = Literal[
    "ALREADY_SATISFIED",
    "ACTION_REQUIRED",
    "NEEDS_CLARIFICATION",
    "BLOCKED",
    "VERIFIED_COMPLETE",
]
# Where this observation leaves the task. The goal survives screen changes: a new screen is
# evidence about progress, not a failure. Semantic labels only; the phone's step engine owns state.
Progress = Literal[
    "SAME_STEP",  # the user has not done the last instruction yet
    "ACTION_IN_PROGRESS",  # keyboard, typing, a dialog, loading or a transition is on screen
    "EXPECTED_PROGRESS",  # the user moved forward toward the goal
    "GOAL_ACHIEVED",  # the requested outcome is visible, with named evidence
    "ALTERNATE_VALID_ROUTE",  # a different screen or route that still leads to the goal
    "NEEDS_GUIDANCE",  # goal not reached yet; a safe next step is identifiable
    "NEEDS_CLARIFICATION",  # the evidence is ambiguous
    "BLOCKED_BY_PRIVACY",  # this screen must stay on the phone
    "RECOVERABLE_ERROR",  # the observation or the service failed; it can be retried
]
PROGRESS_VALUES: Final = frozenset(
    {
        "SAME_STEP",
        "ACTION_IN_PROGRESS",
        "EXPECTED_PROGRESS",
        "GOAL_ACHIEVED",
        "ALTERNATE_VALID_ROUTE",
        "NEEDS_GUIDANCE",
        "NEEDS_CLARIFICATION",
        "BLOCKED_BY_PRIVACY",
        "RECOVERABLE_ERROR",
    }
)
# Versions of the grounding prompt and of this contract, logged with every analysis.
PROMPT_VERSION: Final = "ground-2026-12-13.3"

GESTURE_ACTIONS: Final = frozenset(
    {
        "SWIPE_DOWN_FROM_TOP",
        "SWIPE_UP",
        "SWIPE_LEFT",
        "SWIPE_RIGHT",
        "SCROLL_DOWN",
        "SCROLL_UP",
        "GO_BACK",
        "GO_HOME",
        "TYPE_TEXT",
    }
)

GroundStatus = Literal[
    "target_found",
    "target_not_found",
    "ambiguous",
    "unsafe_screen",
    "analysis_failed",
    "refused",
]


# --- phone -> server -------------------------------------------------------------------------


class GroundRequest(BaseModel):
    """One observation: a redacted screenshot plus the task context for ONE next step."""

    model_config = ConfigDict(extra="forbid")

    observation_id: str = Field(min_length=1, max_length=128)
    task_key: str = Field(min_length=1, max_length=64, pattern=CANDIDATE_ID_PATTERN)
    task: str = Field(min_length=1, max_length=200, description="The user's overall request")
    step_goal: str | None = Field(default=None, max_length=200)
    language: Language = "en"
    app_package: str | None = Field(default=None, max_length=128, pattern=r"^[A-Za-z0-9_.]+$")
    completed_steps: list[str] = Field(default_factory=list, max_length=12)
    # Task context that survives screen changes (all optional; older phones omit them).
    success_criteria: str | None = Field(default=None, max_length=200)
    last_instruction: str | None = Field(default=None, max_length=200)
    last_target: str | None = Field(default=None, max_length=80)
    # The user did something (tap, typing, a screen change) since the last instruction.
    user_acted: bool = False
    # Device evidence already drawn as numbered marks on the image (may be empty).
    candidates: list[VisionCandidateIn] = Field(default_factory=list, max_length=40)
    image_jpeg_base64: str = Field(min_length=1)
    image_width: int = Field(ge=1)
    image_height: int = Field(ge=1)
    redaction: RedactionAttestation
    screen_policy: ScreenPolicy | None = None
    sensitive_screen: bool = False
    secure_window: bool = False

    @model_validator(mode="after")
    def _check(self) -> GroundRequest:
        if any(len(s) > 120 for s in self.completed_steps):
            raise ValueError("completed step text too long")
        ids = [c.id for c in self.candidates]
        marks = [c.mark for c in self.candidates]
        if len(set(ids)) != len(ids) or len(set(marks)) != len(marks):
            raise ValueError("candidate ids and marks must be unique")
        return self


class ResearchRequest(BaseModel):
    """Text-only question for Search grounding. Never carries an image."""

    model_config = ConfigDict(extra="forbid")

    task_key: str = Field(min_length=1, max_length=64, pattern=CANDIDATE_ID_PATTERN)
    task: str = Field(min_length=1, max_length=200)
    app_name: str = Field(min_length=1, max_length=80)
    screen_summary: str | None = Field(default=None, max_length=200)
    language: Language = "en"


# --- model -> server (response schema) -------------------------------------------------------


class ModelBox(BaseModel):
    y_min: int
    x_min: int
    y_max: int
    x_max: int


class ModelTarget(BaseModel):
    name: str
    element_type: ElementType
    description: str
    box_2d: ModelBox
    candidate_id: str | None = None
    confidence: float
    # False for a status indicator or a label: something to look at, never to tap.
    actionable: bool = True
    # Why this control matches the user's goal (one short phrase).
    why: str = ""


class ModelStateAssessment(BaseModel):
    """The model's reading of ONE control's or setting's current state on this screen."""

    subject: str = ""
    # True when tapping the target would change this state (the switch or tile itself).
    target_holds_state: bool = False
    observed_state: TargetState = "UNKNOWN"
    state_confidence: float = 0.0
    evidence: list[str] = Field(default_factory=list)


class ModelGrounding(BaseModel):
    status: ModelStatus
    screen_summary: str
    understood_goal: str = ""
    desired_state: DesiredState = "NONE"
    next_action: NextAction | None = None
    state_assessment: ModelStateAssessment | None = None
    outcome: Outcome | None = None
    progress: Progress | None = None
    # What on THIS screen shows the goal is reached (for GOAL_ACHIEVED), short phrases.
    goal_evidence: list[str] = Field(default_factory=list)
    target: ModelTarget | None = None
    alternatives: list[ModelTarget] = Field(default_factory=list)
    instruction: str = ""
    expected_next_state: str = ""
    task_complete: bool = False
    needs_research: bool = False


# --- server -> phone -------------------------------------------------------------------------


class NormalizedBox(BaseModel):
    y_min: int = Field(ge=0, le=NORMALIZED_MAX)
    x_min: int = Field(ge=0, le=NORMALIZED_MAX)
    y_max: int = Field(ge=0, le=NORMALIZED_MAX)
    x_max: int = Field(ge=0, le=NORMALIZED_MAX)


class PixelBox(BaseModel):
    """Box in the submitted image's pixels (not screen pixels)."""

    left: int = Field(ge=0)
    top: int = Field(ge=0)
    right: int = Field(ge=0)
    bottom: int = Field(ge=0)


class GroundTarget(BaseModel):
    name: str = Field(max_length=80)
    element_type: ElementType
    description: str = Field(max_length=160)
    bounding_box: NormalizedBox
    coordinate_space: Literal["normalized_0_1000"] = COORDINATE_SPACE
    box_px_in_image: PixelBox
    confidence: float = Field(ge=0.0, le=1.0)
    candidate_id: str | None = None
    actionable: bool = True
    rationale: str | None = Field(default=None, max_length=120)


class StateAssessment(BaseModel):
    """Validated state reading. `observed_state` is UNKNOWN unless confident and evidenced."""

    subject: str | None = Field(default=None, max_length=80)
    target_holds_state: bool = False
    observed_state: TargetState = "UNKNOWN"
    state_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list, max_length=4)


class GroundResponse(BaseModel):
    status: GroundStatus
    reason: str
    observation_id: str
    screen_summary: str | None = None
    understood_goal: str | None = None
    desired_state: DesiredState = "NONE"
    next_action: NextAction = "NONE"
    state_assessment: StateAssessment | None = None
    # None only for replies that never reached the model (refused, failed).
    outcome: Outcome | None = None
    # Validated progress label; None only when no model was called (refused).
    progress: Progress | None = None
    goal_evidence: list[str] = Field(default_factory=list, max_length=4)
    requires_user_action: bool = False
    target: GroundTarget | None = None
    # The control whose state was read when no tap is asked for (already satisfied). Never a tap.
    state_target: GroundTarget | None = None
    alternatives: list[GroundTarget] = Field(default_factory=list)
    instruction: str | None = None
    expected_next_state: str | None = None
    requires_verification: bool = True
    task_complete: bool = False
    needs_research: bool = False
    image_width: int
    image_height: int
    # SHA-256 of the JPEG that was analysed; the phone requires it to equal what it sent.
    image_sha256: str | None = None
    model: str | None = None
    # Which provider produced this answer ("gemini", "mock"); None when no model was called.
    provider: str | None = None
    # False in the Gemini-only configuration: the phone must not try /vision/select.
    fallback_allowed: bool = True
    prompt_version: str | None = None
    cached: bool = False
    latency_ms: float = 0.0


class ResearchSource(BaseModel):
    title: str = Field(max_length=200)
    uri: str = Field(max_length=500)


class ResearchResponse(BaseModel):
    status: Literal["ok", "unavailable", "refused", "failed"]
    reason: str
    # External context only: never proof of what is on the screen.
    hint: str | None = None
    sources: list[ResearchSource] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    model: str | None = None
    latency_ms: float = 0.0
