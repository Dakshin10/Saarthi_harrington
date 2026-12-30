"""Action mode ("Do it for me") contracts. Hand-written; not part of the generated schemas.py.

Action traffic uses its own stream messages so a guide-flavor phone can never receive an
executable step: guide phones ignore unknown stream message types (docs/ACTION_MODE_PLAN.md).

Rules carried by these models:
- On the tree rung the model names element ids only; coordinates are rejected.
- A step chunk holds at most 3 steps, each re-validated on the phone before it runs.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.schemas import ScreenSnapshot

RiskLevel = Literal["none", "low", "medium", "high"]

# "guide": the same loop, but the user does every step herself (docs/ACTION_MODE_PLAN.md).
RunMode = Literal["action", "guide"]

ModelStepAction = Literal[
    "tap",
    "long_press",
    "type_text",
    "scroll_up",
    "scroll_down",
    "back",
    "home",
    "open_app",
    "wait",
]

MAX_CHUNK_STEPS = 3


class ActionChunkStep(BaseModel):
    """A follow-on step the model may batch after the first one (action chunk)."""

    model_config = ConfigDict(extra="forbid")

    action: ModelStepAction
    element_id: str | None = None
    text: str | None = Field(default=None, max_length=300)
    risk: RiskLevel = "none"


class ActionDecision(BaseModel):
    """One model decision for the current screen (tree rung)."""

    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "tap",
        "long_press",
        "type_text",
        "scroll_up",
        "scroll_down",
        "back",
        "home",
        "open_app",
        "slider_up",
        "slider_down",
        "wait",
        "ask_user",
        "done",
    ]
    element_id: str | None = None
    text: str | None = Field(default=None, max_length=300)
    package: str | None = None
    reason: str = Field(default="", max_length=200)
    risk: RiskLevel = "none"
    say: str = Field(default="", max_length=160)
    options: list[str] = Field(default_factory=list, max_length=3)
    # Vision rung only: what to tap, in words, when the tree has no usable element.
    target_description: str | None = Field(default=None, max_length=120)
    then: list[ActionChunkStep] = Field(default_factory=list, max_length=MAX_CHUNK_STEPS - 1)
    # With "done" after a search: how well the results fit what was asked for.
    match: Literal["exact", "similar", "none"] | None = None


def _decision_schema() -> dict[str, Any]:
    """Drop generated documentation from this fixed schema, keeping all constraints."""
    schema = ActionDecision.model_json_schema()
    for obj in (schema, *schema.get("$defs", {}).values()):
        obj.pop("title", None)
        obj.pop("description", None)
        for field in obj["properties"].values():
            field.pop("title", None)
    return schema


ACTION_DECISION_SCHEMA = _decision_schema()


def _compact_schema() -> dict[str, Any]:
    """The same answer without `reason`, which nobody reads, and without defaults and nulls."""

    def slim(field: dict[str, Any]) -> dict[str, Any]:
        out = {k: v for k, v in field.items() if k not in ("default", "title")}
        kinds = [o for o in out.pop("anyOf", []) if o.get("type") != "null"]
        return {**out, **kinds[0]} if kinds else out

    full = ActionDecision.model_json_schema()
    risk = {"type": "string", "enum": ["none", "low", "medium", "high"]}
    fields = {k: slim(v) for k, v in full["properties"].items() if k != "reason"}
    step = {k: slim(v) for k, v in full["$defs"]["ActionChunkStep"]["properties"].items()}
    fields["risk"] = step["risk"] = risk
    fields["then"] = {
        "type": "array", "maxItems": MAX_CHUNK_STEPS - 1,
        "items": {"type": "object", "properties": step, "required": ["action"],
                  "additionalProperties": False}}
    return {"type": "object", "properties": fields, "required": ["action"],
            "additionalProperties": False}


COMPACT_DECISION_SCHEMA = _compact_schema()


# --- Wire: server -> phone -------------------------------------------------------------------

WireStepAction = Literal[
    "tap",
    "long_press",
    "type_text",
    "scroll_up",
    "scroll_down",
    "back",
    "home",
    "open_app",
    "open_intent",
    "slider_up",
    "slider_down",
    "wait",
    "vision_tap",
]


class WireStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: WireStepAction
    element_id: str | None = None
    text: str | None = None
    package: str | None = None
    intent: dict[str, Any] | None = None
    # Vision rung only: what the phone should ground with /vision/ground.
    target_description: str | None = None
    # Guide mode only: where the ring goes when the page does not name the target. Never pressed.
    point_norm: list[float] | None = Field(default=None, min_length=2, max_length=2)
    risk: RiskLevel = "none"
    label: str | None = None


class ConfirmDetails(BaseModel):
    """What the confirm card shows besides the question, so the user can check every part."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["send", "save", "press"]
    app: str | None = None
    to: str | None = None
    body: str | None = None
    when: str | None = None


class ActStepMsg(BaseModel):
    """`action_step` (run now) or `confirm_action` (ask the user first, fail closed)."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["action_step", "confirm_action"]
    seq: int
    run_id: str
    command_id: str
    snapshot_id: str
    rung: Literal["intent", "recipe", "tree", "vision"]
    steps: list[WireStep] = Field(min_length=1, max_length=MAX_CHUNK_STEPS)
    requires_confirm: bool = False
    # Guide mode: the user presses Send or Save herself; the phone rings it as a warning.
    warning: bool = False
    reason: str | None = None
    details: ConfirmDetails | None = None
    speech_text: str
    caption_text: str


class ActionDoneMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["action_done"] = "action_done"
    seq: int
    run_id: str
    outcome: Literal["done", "stopped", "refused", "failed", "ask_user"]
    reason_code: str
    speech_text: str
    caption_text: str
    teach_back_available: bool = False
    chips: list[str] = Field(default_factory=list)


class TeachBackStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    action: str
    speech_text: str
    caption_text: str


class TeachBackMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["action_teach_back"] = "action_teach_back"
    seq: int
    run_id: str
    steps: list[TeachBackStep]


# --- Wire: phone -> server -------------------------------------------------------------------


class NamedApp(BaseModel):
    """The one installed app whose name the phone found in the request."""

    model_config = ConfigDict(extra="forbid")

    package: str = Field(max_length=200, pattern=r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
    name: str = Field(min_length=1, max_length=60)


class ActionStartMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["action_start"] = "action_start"
    seq: int
    goal: str = Field(min_length=1, max_length=400)
    mode: RunMode = "action"
    language: str | None = None
    vision_consent: bool = False
    # The phone's local date and UTC offset, so "tomorrow" means the user's tomorrow.
    local_date: str | None = None
    app: NamedApp | None = None
    utc_offset_minutes: int | None = None
    screen: ScreenSnapshot | None = None


class ActionResultMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["action_result"] = "action_result"
    seq: int
    run_id: str
    command_id: str
    outcome: Literal["DONE", "REFUSED", "INVALID", "UNKNOWN"]
    executed: int = Field(default=0, ge=0, le=MAX_CHUNK_STEPS)
    reason_code: str | None = None
    confirm: Literal["approved", "denied", "timeout"] | None = None
    # How long the phone waited for the user: a "yes", or a question of Android itself.
    paused_ms: int = Field(default=0, ge=0)
    screen: ScreenSnapshot | None = None


class ActionControlMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["action_control"] = "action_control"
    seq: int
    run_id: str
    command: Literal["STOP", "STEER", "TEACH_BACK"]
    text: str | None = Field(default=None, max_length=200)


ActionClientMessage = ActionStartMsg | ActionResultMsg | ActionControlMsg

ACTION_CLIENT_TYPES = frozenset({"action_start", "action_result", "action_control"})


class ActionRun(BaseModel):
    """Server-side state of one action run (kept in SessionState.action_run)."""

    model_config = ConfigDict(extra="forbid")

    run_id: str
    goal: str
    mode: RunMode = "action"
    # The user's own words, when [goal] is a plainer restatement of them.
    spoken: str | None = None
    language: str = "en"
    vision_consent: bool = False
    status: Literal["running", "awaiting_result", "done", "stopped", "failed"] = "running"
    started_at: float = 0.0
    step_count: int = 0
    command_seq: int = 0
    invalid_streak: int = 0
    # Guide mode: seconds the user took for the steps, which are not run time.
    asked_at: float = 0.0
    waited_seconds: float = 0.0
    seen_signature: str | None = None
    # Steps in a row the phone could not even show; a wrong tap by the user is not one.
    unshown_steps: int = 0
    # "scroll_up" or "scroll_down", when the phone said that this page cannot scroll that way.
    dead_scroll: str | None = None
    pending_command_id: str | None = None
    pending_snapshot_id: str | None = None
    pending_steps: list[dict[str, Any]] = Field(default_factory=list)
    pending_rung: str | None = None
    pending_requires_confirm: bool = False
    signatures: list[str] = Field(default_factory=list)
    # Executed steps for teach-back: action kind and the target's visible label only.
    # Typed text is never stored.
    executed: list[dict[str, str]] = Field(default_factory=list)
    steering: list[str] = Field(default_factory=list)
    recipe_plan: dict[str, Any] | None = None
    recipe_step: int = 0
    # The WhatsApp message recipe stops for good once it meets a screen it does not know.
    messaging_off: bool = False
    # Likewise the search for a person to call in Contacts.
    calling_off: bool = False
    # Likewise the settings rung, once the page it opened is not one it knows.
    setting_off: bool = False
    initial_font_scale: float | None = None
    sum_off: bool = False
    notes_off: bool = False
    # The installed app that the request names, as the phone found it.
    app_package: str | None = None
    app_name: str | None = None
    # The usual way through the app for this task (route_hint.py), and how often it was asked for.
    route: dict[str, Any] | None = None
    route_calls: int = 0
    # Where Sico would press, when Android has no name for that place (guide mode only).
    point: list[float] | None = None
    # The request is still being worked out while the app opens.
    understanding: bool = False
    # Switches the model pressed, by name, so that none is pressed twice.
    pending_switch: str | None = None
    pressed_switches: list[str] = Field(default_factory=list)
    intent_used: bool = False
    intent_kind: str | None = None
    # What the intent prefilled, so the Save question can name it.
    intent_spec: dict[str, Any] | None = None
    llm_calls: int = 0
    rungs: dict[str, int] = Field(default_factory=dict)
    # Hashes of the labels each app showed at first, so that an old entry is not taken for a result.
    first_look: dict[str, list[str]] = Field(default_factory=dict)
    # "page|action|label" of presses after which the page was still the same.
    no_effect: list[str] = Field(default_factory=list)
    last_look: str | None = None
    # A nameless icon that was pressed ("search|page|place"), and those that did something else.
    icon_claim: str | None = None
    wrong_icons: list[str] = Field(default_factory=list)
    looks: list[str] = Field(default_factory=list)
    outcome: str | None = None
    reason_code: str | None = None
