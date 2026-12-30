"""Action mode agent ("Do it for me"): one decision per screen, cheapest rung first.

Ladder (docs/ACTION_MODE_PLAN.md 1.3b):
1. Intent rung: an Android intent prefills the task (calendar entry, timer). No model call.
2. Recipe rung: a known local recipe's targets are matched on the live screen. No model call.
3. Tree rung: one structured model call names element ids (never coordinates); up to 3 steps.
4. Vision rung: only when the tree is sparse and vision consent is on; the phone grounds the
   described target with /vision/ground and validates the point itself.

Loop discipline: one pending command id at a time, results for other ids are ignored, a step
budget, loop detection on screen signatures, a wall-clock cap, and an UNKNOWN outcome stops the
run. Safety is applied after this node (safety_node) and again on the phone.

Logs carry reason codes, counts and timings only: never screen text, goal text or typed text.
"""
from __future__ import annotations

import inspect
import re
import time
import uuid
from dataclasses import replace
from typing import Any

from app.agent import decision_cache, route_hint
from app.agent.action_apps import (
    about_the_app,
    app_said,
    named_app_for,
    only_opens,
    opens_only_app,
)
from app.agent.action_brightness import (
    brightness_next,
    match_brightness,
    match_ring_volume,
    open_brightness_step,
    open_ring_volume_step,
    ring_volume_next,
)
from app.agent.action_calculator import CALCULATOR, answer_shown, match_sum, next_keys
from app.agent.action_calling import calling_next, open_contacts_step, parse_call_goal
from app.agent.action_dead_ends import (
    hides_its_page,
    look,
    note_effect,
    nothing_to_read,
    signature,
    step_failed,
    tried_in_vain,
    user_could_not,
)
from app.agent.action_email import (
    GMAIL,
    asks_for_empty_email,
    holds_a_secret,
    is_email_request,
)
from app.agent.action_intents import FINISHED_KINDS, IntentMatch, match_intent
from app.agent.action_known import local_day, recipe_plan_for, rung_knows
from app.agent.action_lookups import initial_search, match_search, quoted_comment
from app.agent.action_messages import msg
from app.agent.action_messaging import (
    MessagingMove,
    messaging_next,
    open_picker_step,
    parse_message_goal,
)
from app.agent.action_notes import match_note, notes_next, open_notes_step
from app.agent.action_prompt import (
    SYSTEM_PREFIX,
    all_listed,
    build_prompt,
    choose_elements,
    vision_may_help,
)
from app.agent.action_rides import fares_missing, looks_left, place_not_seen, ride_options_shown
from app.agent.action_schemas import (
    ACTION_DECISION_SCHEMA,
    COMPACT_DECISION_SCHEMA,
    MAX_CHUNK_STEPS,
    ActionChunkStep,
    ActionDecision,
    ActionRun,
    WireStep,
)
from app.agent.action_settings import (
    SETTINGS_PACKAGE,
    choice_as_asked,
    match_setting,
    open_page_step,
    page_verified,
    setting_next,
    switch_as_asked,
    switch_name,
)
from app.agent.action_text_size import match_text_size, open_text_size_step, size_changed, text_size_next
from app.agent.action_understanding import (
    forget,
    says_it_plainly,
    understand,
    understand_meanwhile,
    understood,
)
from app.agent.action_wording import (
    app_name,
    messaging_sentence,
    setting_sentence,
    step_sentence,
)
from app.agent.action_youtube import VIDEO_RUNG, video_playing, youtube_next
from app.agent.guide_checks import is_only_unnamed_button, person_not_listed, results_shown
from app.agent.guide_wording import guide_app_name, guide_sentence
from app.agent.guide_wording import say as guide_say
from app.agent.icon_evidence import icon_verdict, outcome_seen
from app.agent.nodes.live_agent import _COORDINATE_FORBIDDEN_KEYS
from app.agent.nodes.respond import lint_speech_text
from app.agent.outcome_proof import (
    alarm_enabled,
    asked_state,
    clock_package,
    not_proven,
    remember_first_look,
    stopwatch_open,
)
from app.agent.person_names import fits_name
from app.agent.prompts.action_rules import system_for
from app.agent.prompts.messages import get_message
from app.agent.schemas import Element, ScreenSnapshot
from app.agent.search_proof import (
    classify,
    goes_past_results,
    is_echo,
    loses_the_words,
    search_subject,
    spoken_words,
    surely_missing,
)
from app.agent.state import SessionState
from app.agent.task_plan import next_from_plan
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import budget, cost_ledger
from app.llm.model_router import Route, app_category, route_action, task_category
from app.safety.addresses import address_choice, is_address_page
from app.safety.emergency import is_emergency
from app.safety.policy import (
    FINAL_BUTTON,
    REMOTE_ACCESS_PACKAGES,
    action_step_verdict,
    compute_risk_tier,
    is_refused_intent,
)
from app.safety.private_numbers import mask_private

log = get_logger(__name__)

_SEARCH_RETRIES = 3
_WRONG_ICONS_KEPT = 8
_ADDRESS_BACKS = 2  # tries to close a page that asks for an address
_FEW_RESULTS = 6  # fewer texts than this below the header: tabs and menus, or a page still loading
_GUIDE_UNSHOWN = 6  # steps in a row that the phone could not show
_GUIDE_WAITS = 4  # looks in a row at a screen that is still loading
USER_TAPPED_OTHER = "user_tapped_other"
USER_STUCK = "user_stuck"
# The user did something else than was asked: no fault of the plan.
_USERS_DOING = frozenset({USER_TAPPED_OTHER, USER_STUCK, "typed_other"})

ACTION_EVENTS = frozenset({"ACTION_START", "ACTION_RESULT", "ACTION_CONTROL"})

_SAVE_LABELS = ("save", "done", "சேமி", "சேமிக்கவும்", "सहेजें", "सेव करें", "ಉಳಿಸಿ", "సేవ్", "സേവ്")


def _label(el: Element | None) -> str:
    if el is None:
        return ""
    return (el.text or el.desc or "").strip()


def _shows_how(step: dict[str, str]) -> bool:
    return step.get("action") in ("tap", "long_press", "type_text") and bool(step.get("label"))


def _refuse(run: ActionRun) -> dict[str, Any]:
    """Payments and secret codes: say what Saarthi never does, not only that it stops."""
    return _done(run, "refused", "refused_intent", run.language,
                 speech=get_message("refuse_sensitive", run.language)["speech"])


def _proved(run: ActionRun, snap: ScreenSnapshot | None, reason: str) -> bool:
    """Last gate shared by recipes, shortcuts, the model and both execution modes."""
    if snap is None or snap.sensitive:
        return False
    if run.steering:
        return False  # a correction needs a new goal before the old one may finish
    for goal in dict.fromkeys((run.spoken or run.goal, run.goal)):
        search = match_search(goal)
        if search:
            if search.get("play"):
                if not video_playing(snap, search["query"]):
                    return False
            elif (snap.package != search["package"] or snap.keyboard_visible
                  or classify(search["query"], snap).kind != "exact"):
                return False
        watch = stopwatch_open(goal, snap)
        if watch is False:
            return False
        setting = match_setting(goal)
        if setting and not setting.direction and not (setting.topic.rows or setting.topic.switch_row):
            if not page_verified(setting, snap):
                return False
        if setting and setting.direction and setting.topic.name in {"Bluetooth", "Do not disturb"}:
            verified = setting_next(setting, snap, run.executed)
            if verified is None or verified.kind != "done":
                return False
        size = match_text_size(goal)
        if size and not size_changed(size, run.initial_font_scale, snap):
            return False
        if match_brightness(goal) or match_ring_volume(goal):
            if reason != "slider_moved":
                return False
        if (expression := match_sum(goal)) and answer_shown(expression, snap) is not True:
            return False
    if (run.intent_spec or {}).get("kind") == "SET_ALARM":
        spec = run.intent_spec or {}
        return alarm_enabled(snap, spec.get("hour", -1), spec.get("minutes", -1))
    if run.intent_kind == "SET_TIMER":
        return clock_package(snap.package) and any(
            e.visible and _label(e).casefold() == "pause" for e in snap.elements
        )
    if run.intent_kind == "SET_TORCH":
        return reason == "intent_done" and bool(run.executed)
    return True


def _done(run: ActionRun, outcome: str, reason: str, language: str, *,
          proof: ScreenSnapshot | None = None, speech: str | None = None, chip_list: list[str] | None = None) -> dict[str, Any]:
    if outcome == "done" and not _proved(run, proof, reason):
        outcome, reason = "failed", "done_not_proven"
        speech = guide_say("unproven", language)
        chip_list = []
    run.status = "done" if outcome in ("done", "ask_user") else (
        "stopped" if outcome == "stopped" else "failed"
    )
    run.outcome = outcome
    run.reason_code = reason
    if outcome == "failed" and run.route is not None:
        route_hint.forget(run.goal)
    run.pending_command_id = None
    run.pending_steps = []
    code = outcome if outcome in ("done", "stopped", "refused") else "failed"
    if run.mode == "guide" and code in ("refused", "failed"):
        text = speech or guide_say(code, language)
    else:
        text = speech or msg(code, language)
    log.info(
        "action_run_end",
        outcome=outcome,
        reason=reason,
        steps=run.step_count,
        llm_calls=run.llm_calls,
        rungs=dict(run.rungs),
        ms=round((time.time() - run.started_at) * 1000.0, 1) if run.started_at else None,
    )
    cost_ledger.note_task(outcome, reason, model_calls=run.llm_calls, steps=run.step_count)
    return {
        "action_run": run.model_dump(),
        "phase": "done",
        "directive": {
            "type": "ACTION_DONE",
            "run_id": run.run_id,
            "outcome": outcome,
            "reason_code": reason,
            "speech_text": text,
            "caption_text": text,
            "teach_back_available": False,  # never offered: the user asked for it to be done
            "chips": chip_list or [],
        },
    }


def _state_speech(run: ActionRun, name: str | None, direction: str | None) -> str | None:
    """"Bluetooth is already on." or "Bluetooth is on now.", for a state that the screen has shown."""
    if not name or direction not in ("on", "off") or name.casefold() in ("on", "off"):
        return None
    pressed = any(s["action"] in ("tap", "long_press", "vision_tap") for s in run.executed)
    return msg(f"{'now' if pressed else 'already'}_{direction}", run.language).format(x=name)


def _stuck(run: ActionRun, snap: ScreenSnapshot | None, reason: str,
           speech: str | None = None) -> dict[str, Any]:
    """There is no way on. When most of the page cannot be read, the user should hear that."""
    if snap is not None and hides_its_page(snap):
        speech = msg("screen_hidden", run.language)
    return _done(run, "failed", reason, run.language, speech=speech)


def _no_step(run: ActionRun, snap: ScreenSnapshot, why: str) -> dict[str, Any]:
    # A missing proposal does not establish an internet fault. Keep diagnostics
    # separate from the next useful instruction for the user.
    tried = bool(run.executed)
    speech = msg("page_changed" if tried else "no_safe_step", run.language)
    if tried:
        return _stuck(run, snap, why, speech=speech)
    return _done(run, "failed", why, run.language, speech=speech)


async def _understand_request(goal: str, language: str) -> str:
    from app.llm.factory import llm_provider

    settings = get_settings()
    if settings.sico_page_help and llm_provider(settings) == "sico":
        return goal
    return await understand(goal, language)


async def _page_help(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any] | None:
    from app.agent import page_help

    request = page_help.eligible(run, snap)
    if request is None:
        return None
    run.llm_calls += 1
    choice, reason = await page_help.suggest(request)
    if choice not in page_help.PAGES:
        return _no_step(run, snap, f"page_help_{reason}")
    # Only a task the user explicitly selects may start a fresh run.
    return _done(run, "ask_user", "suggest_settings_page", run.language,
                 speech=f"Would you like to open {choice} settings?", chip_list=[f"Open {choice} settings"])


def _named(step: WireStep) -> WireStep:
    """An app to open carries its name: the user is asked for it, and may not have it."""
    if step.action != "open_app" or step.label:
        return step
    return step.model_copy(update={"label": guide_app_name(step.package)})


def _command(run: ActionRun, snap: ScreenSnapshot, rung: str, steps: list[WireStep],
             speech: str | None = None) -> dict[str, Any]:
    """[speech] is the model's own sentence; other rungs get a sentence made for the step."""
    if run.mode == "guide":
        steps = [_named(steps[0])]
        speech = guide_sentence(steps[0].model_dump(), snap, run.language, speech or "")
        run.asked_at = time.time()
    elif speech is None:
        speech = step_sentence(steps[0].model_dump(), run.language) or msg("acting", run.language)
    run.command_seq += 1
    run.pending_command_id = f"{run.run_id}.c{run.command_seq}"
    run.pending_snapshot_id = snap.snapshot_id
    run.pending_steps = [s.model_dump() for s in steps]
    run.pending_rung = rung
    run.pending_requires_confirm = False
    run.status = "awaiting_result"
    run.rungs[rung] = run.rungs.get(rung, 0) + 1
    # Guide lines name what is on the screen, or the words to type: they are never shortened.
    text = speech if run.mode == "guide" else lint_speech_text(speech) if speech else ""
    return {
        "action_run": run.model_dump(),
        "phase": "guiding",
        "directive": {
            "type": "ACT_STEP",
            "run_id": run.run_id,
            "command_id": run.pending_command_id,
            "snapshot_id": snap.snapshot_id,
            "rung": rung,
            "steps": [s.model_dump() for s in steps],
            "requires_confirm": False,
            "reason": None,
            "speech_text": text,
            "caption_text": text,
        },
    }


def _intent_label(kind: str, spec: dict[str, Any]) -> str:
    """Never the user's search words: a label is checked by the safety rules as a button name."""
    return str(spec.get("title") or app_name(spec.get("package")) or kind)


# --- Rung 1: intent ---------------------------------------------------------------------------


_EDITOR_WAITS = 2


def _find_save_button(snap: ScreenSnapshot) -> Element | None:
    """The element that says "Save". Samsung's Calendar puts that label inside an unlabelled button:
    the phone presses the button around it, and can still check the label on the live screen."""
    return next((e for e in snap.elements if e.visible and _label(e).lower() in _SAVE_LABELS
                 and (e.clickable or e.clickable_ancestor_id)), None)


# --- Rung 2: recipe ---------------------------------------------------------------------------


def _matches(el: Element, labels: list[str]) -> bool:
    # Recipe roles are hints written for one OEM; labels decide (exact, case-insensitive).
    lbl = _label(el).lower()
    if not lbl:
        return False
    return any(lbl == str(x).strip().lower() for x in labels if x)


def _switch_in_row(label_el: Element, switches: list[Element]) -> Element | None:
    """The switch on the same row as a label (vertical centre inside the label's row)."""
    top, bottom = label_el.bounds_norm[1], label_el.bounds_norm[3]
    slack = max(0.01, (bottom - top) * 0.5)
    best: tuple[float, Element] | None = None
    label_mid = (top + bottom) / 2
    for sw in switches:
        mid = (sw.bounds_norm[1] + sw.bounds_norm[3]) / 2
        if top - slack <= mid <= bottom + slack:
            dist = abs(mid - label_mid)
            if best is None or dist < best[0]:
                best = (dist, sw)
    return best[1] if best else None


def recipe_next(run: ActionRun, snap: ScreenSnapshot) -> tuple[str, Any] | None:
    """Next recipe step on this screen: ("done", None), ("step", WireStep) or None (miss)."""
    plan = run.recipe_plan or {}
    steps: list[dict[str, Any]] = list(plan.get("steps") or [])
    direction = plan.get("_direction")
    if not steps:
        return None
    # Furthest-forward step whose target is on screen (the screen may skip ahead).
    for idx in range(len(steps) - 1, run.recipe_step - 1, -1):
        spec = steps[idx].get("target_spec") or {}
        labels = [str(x) for x in (spec.get("labels") or [])]
        is_toggle = str(steps[idx].get("action", "")).upper() == "TOGGLE"
        candidates = [el for el in snap.elements if el.visible and _matches(el, labels)]
        candidates.sort(key=lambda e: not e.clickable)
        if is_toggle:
            switches = [el for el in snap.elements if el.visible and el.role.value == "switch"]
            labelled = [el for el in candidates if el.role.value == "switch"]
            if not labelled and candidates:
                paired = _switch_in_row(candidates[0], switches)
                labelled = [paired] if paired is not None else (
                    switches if len(switches) == 1 else []
                )
            if not labelled:
                continue
            sw = labelled[0]
            want = direction == "on"
            if sw.checked is not None and sw.checked == want:
                return ("done", None)
            target = sw if sw.clickable else next(
                (e for e in snap.elements if e.id == sw.clickable_ancestor_id and e.clickable), sw
            )
            run.recipe_step = idx
            return ("step", WireStep(action="tap", element_id=target.id, label=_label(sw)))
        if not candidates:
            continue
        el = candidates[0]
        if not el.clickable:
            anc = next((e for e in snap.elements if e.id == el.clickable_ancestor_id), None)
            if anc is None or not anc.clickable:
                continue
            el_id = anc.id
        else:
            el_id = el.id
        run.recipe_step = idx + 1
        return ("step", WireStep(action="tap", element_id=el_id, label=_label(el)))
    return None


def _in_recipe_app(run: ActionRun, snap: ScreenSnapshot) -> bool:
    return snap.package == (run.recipe_plan or {}).get("app_package")


def recipe_open_step(run: ActionRun) -> WireStep | None:
    plan = run.recipe_plan or {}
    steps = plan.get("steps") or []
    if not steps:
        return None
    assist = steps[0].get("assist") or {}
    if assist.get("type") == "OPEN_SETTINGS" and assist.get("action"):
        return WireStep(action="open_intent", intent={"kind": "OPEN_SETTINGS",
                                                      "action": assist["action"]})
    pkg = assist.get("package") or plan.get("app_package")
    if pkg:
        return WireStep(action="open_app", package=str(pkg))
    return None


# --- Rung 3/4: tree and vision ----------------------------------------------------------------


def _gemini_client_for(model: str) -> Any:
    from app.llm.cloud_guard import forbid_cloud_model
    from app.llm.gemini import GeminiLLMClient

    forbid_cloud_model("Gemini")  # also when a client was kept from before
    settings = get_settings()
    cached = _CLIENTS.get(model)
    if cached is None:
        cached = GeminiLLMClient(settings=settings.model_copy(update={"gemini_model": model}))
        _CLIENTS[model] = cached
    return cached


_CLIENTS: dict[str, Any] = {}


async def call_action_model(
    prompt: str, *, timeout_seconds: float | None = None, navigation: bool = False,
    system: str | None = None,
) -> dict[str, Any] | None:
    """One structured action decision from the configured provider (no provider substitution)."""
    from app.llm.factory import get_llm_client, llm_provider

    settings = get_settings()
    timeout = timeout_seconds or settings.action_step_timeout_seconds
    client: Any
    if llm_provider(settings) == "gemini":
        client = _gemini_client_for(settings.action_step_model or settings.gemini_model)
    else:
        client = get_llm_client()
    try:
        result = await client.structured(
            prompt,
            ACTION_DECISION_SCHEMA if system is None else COMPACT_DECISION_SCHEMA,
            tier="fast",
            timeout_seconds=timeout,
            reasoning_effort="low",
            system_prefix=system or SYSTEM_PREFIX,
            schema_name="action_navigation" if navigation else "action_decision",
        )
    except Exception as exc:  # reason code only
        log.info("action_model_error", error_type=type(exc).__name__)
        return None
    return result if isinstance(result, dict) else None


async def _invoke_model(prompt: str, *, navigation: bool,
                        system: str | None = None) -> dict[str, Any] | None:
    # Looked up at call time so tests can swap in a stub (sync or async).
    extra: dict[str, Any] = {"navigation": True} if navigation else {}
    if system is not None:
        extra["system"] = system
    result: Any = call_action_model(prompt, **extra)
    if inspect.isawaitable(result):
        result = await result
    return result if isinstance(result, dict) else None


# A target with no text cannot be checked by the label rules, and the model may have guessed it.
# A switch and a text field are known by their role.
_LARGEST_ROW = 0.25  # share of the screen height: anything taller is a page or a panel
_UNLABELLED_OK = frozenset({"switch", "checkbox", "radio", "edit_text"})
_NO_LABEL = ("element_id '{}' has no label. Use an element whose text names the target, or "
             "open_app to open an app. If it is an icon without text whose place shows what it does, set "
             "target_description to one of: search, back, close, menu, clear, filter, save")


def _resolve_target(
    el_id: str | None, by_id: dict[str, Element]
) -> tuple[Element | None, str | None]:
    if not el_id or el_id not in by_id:
        return None, f"element_id '{el_id}' does not exist on this screen"
    el = by_id[el_id]
    return el, None


def _harmless(name: str, package: str) -> bool:
    return action_step_verdict(action="tap", label=name, role=None, package=package,
                               typed_text=None, model_risk="none")[0] == "allow"


def _name_inside(el: Element, by_id: dict[str, Element], package: str) -> Element:
    """A tab or a row is often a nameless box around its names: the topmost one stands for it.

    With several names inside, each of them must be harmless: a tap on the box is a tap on all.
    """
    if _label(el) or not el.clickable:
        return el
    named = [e for e in by_id.values() if e.clickable_ancestor_id == el.id and _label(e)]
    if not named:
        return el
    if len({_label(e) for e in named}) > 1 and (
            el.bounds_norm[3] - el.bounds_norm[1] >= _LARGEST_ROW
            or not all(_harmless(_label(e), package) for e in named)):
        return el
    return min(named, key=lambda e: (e.bounds_norm[1], e.bounds_norm[0]))


_OPENS_A_PAGE = frozenset({"open_app", "open_intent", "tap", "back", "type_text"})
_MOVES_ABOUT = re.compile(
    r"\W*(?:(?:go |navigate )?back|navigate up|close|dismiss|search|menu|open menu|next page|previous page)"
    r"(?: button| icon)?\W*", re.IGNORECASE)


def _named_for_screen_readers(el: Element) -> bool:
    """Rapido's rides and its Back button are neither buttons nor clickable, but each has a spoken
    name of its own. In Guide the user looks at it and taps it herself; Action presses only the
    ones that move through pages ([_MOVES_ABOUT]).
    """
    return (el.role.value == "other" and bool(el.desc) and not el.text
            and el.clickable_ancestor_id is None
            and el.bounds_norm[3] - el.bounds_norm[1] < _LARGEST_ROW)


_READS_AS_INPUT = re.compile(
    r"^\W*(?:enter|type|search|find|where|add|choose|select|pick)\b"
    r"|\b(?:search|location|destination|address|drop|pick[- ]?up)\b", re.IGNORECASE)


def _reads_as_input(el: Element) -> bool:
    """A drawn field ("Where do you want to go?", "Enter drop location"): neither marked as a text
    field nor as clickable, but its name asks for something. A tap opens the real field."""
    return (el.role.value != "text" and el.clickable_ancestor_id is None
            and el.bounds_norm[3] - el.bounds_norm[1] < _LARGEST_ROW
            and _READS_AS_INPUT.search(_label(el)) is not None)


def _is_unmarked_button(el: Element) -> bool:
    """Some apps draw a button without marking it clickable (Rapido: "Where do you want to go?").

    The phone presses its place on the screen, so the mark is not needed when it has a name.
    The button that books is let through whatever its role: the safety check stops there politely.
    """
    return ((el.role.value in ("button", "image_button", "edit_text")
             or FINAL_BUTTON.search(_label(el)) is not None)
            and el.clickable_ancestor_id is None and bool(_label(el)))


def validate_action_decision(
    raw: dict[str, Any] | None, snap: ScreenSnapshot, *, vision_ok: bool, guided: bool = False
) -> tuple[ActionDecision | None, list[WireStep], str | None]:
    """Strict validation. Returns (decision, wire steps, error). Never trusts coordinates."""
    if raw is None:
        return None, [], "empty or invalid JSON response"
    keys = {k.lower() for k in raw}
    bad = _COORDINATE_FORBIDDEN_KEYS.intersection(keys)
    if bad:
        return None, [], f"coordinates are forbidden: {sorted(bad)}"
    for item in raw.get("then") or []:
        if isinstance(item, dict) and _COORDINATE_FORBIDDEN_KEYS.intersection(
            {k.lower() for k in item}
        ):
            return None, [], "coordinates are forbidden in then"
    try:
        decision = ActionDecision.model_validate(raw)
    except Exception as exc:
        return None, [], f"schema validation error: {type(exc).__name__}"

    by_id = {el.id: el for el in snap.elements}
    if decision.action in ("ask_user", "done"):
        return decision, [], None

    def to_wire(action: str, el_id: str | None, text: str | None, risk: str,
                package: str | None = None) -> tuple[WireStep | None, str | None]:
        if action in ("tap", "long_press"):
            el, err = _resolve_target(el_id, by_id)
            if el is None:
                return None, err
            el = _name_inside(el, by_id, snap.package)
            if not el.clickable and not _is_unmarked_button(el) and not _reads_as_input(el) and not (
                    _named_for_screen_readers(el)
                    and (guided or _MOVES_ABOUT.fullmatch(_label(el)))):
                anc = by_id.get(el.clickable_ancestor_id or "")
                if anc is None or not anc.clickable:
                    return None, f"element_id '{el_id}' is not clickable"
                if not (_label(el) or _label(anc)):
                    return None, _NO_LABEL.format(el_id)
                return WireStep(action=action, element_id=anc.id, risk=risk,  # type: ignore[arg-type]
                                label=_label(el) or _label(anc)), None
            if guided and is_only_unnamed_button(el, snap):
                # It may be the one that saves: the user is told to check first.
                return WireStep(action=action, element_id=el.id, risk="medium"), None  # type: ignore[arg-type]
            if not _label(el) and el.role.value not in _UNLABELLED_OK:
                icon = icon_verdict(el, decision.target_description, snap) if action == "tap" else None
                if icon is None:
                    return None, _NO_LABEL.format(el_id)
                # The phone checks the purpose like a name, and finds the icon again by its place.
                return WireStep(action="tap", element_id=el.id, label=icon.purpose.capitalize(),
                                risk="medium" if icon.verdict == "confirm" else risk), None  # type: ignore[arg-type]
            return WireStep(action=action, element_id=el.id, risk=risk,  # type: ignore[arg-type]
                            label=_label(el)), None
        if action == "type_text":
            el, err = _resolve_target(el_id, by_id)
            if el is None:
                return None, err
            if el.role.value != "edit_text":
                if _reads_as_input(el):  # the text goes into the field that the tap opens
                    return to_wire("tap", el_id, None, risk)
                return None, f"element_id '{el_id}' is not a text field"
            if not text:
                return None, "type_text needs text"
            return WireStep(action="type_text", element_id=el.id, text=text, risk=risk,  # type: ignore[arg-type]
                            label=_label(el)), None
        if action in ("slider_up", "slider_down"):
            el, err = _resolve_target(el_id, by_id)
            if el is None:
                return None, err
            if not _label(el):
                return None, _NO_LABEL.format(el_id)
            return WireStep(action=action, element_id=el.id, risk=risk,  # type: ignore[arg-type]
                            label=_label(el)), None
        if action in ("scroll_up", "scroll_down", "back", "home", "wait"):
            return WireStep(action=action, risk=risk), None  # type: ignore[arg-type]
        if action == "open_app":
            if not package:
                return None, "open_app needs package"
            return WireStep(action="open_app", package=package, risk=risk), None  # type: ignore[arg-type]
        return None, f"unsupported action {action}"

    steps: list[WireStep] = []
    if decision.action in ("tap", "long_press") and not decision.element_id:
        final = not guided and FINAL_BUTTON.search(decision.target_description or "") is not None
        if decision.target_description and (vision_ok or final):
            steps.append(WireStep(action="vision_tap", risk=decision.risk,
                                  target_description=decision.target_description,
                                  label=decision.target_description))
            return decision, steps, None
        return None, [], _NOT_LISTED
    first, err = to_wire(decision.action, decision.element_id, decision.text, decision.risk,
                         decision.package)
    if first is None:
        return None, [], err
    steps.append(first)
    for extra in decision.then[: MAX_CHUNK_STEPS - 1]:
        chunk = ActionChunkStep.model_validate(extra)
        wire, err = to_wire(chunk.action, chunk.element_id, chunk.text, chunk.risk)
        if wire is None:
            break  # keep the valid prefix; the rest is re-planned on the next screen
        steps.append(wire)
    if decision.action == "type_text" and first.action == "tap":
        steps = steps[:1]  # what follows was meant for after the typing
    return decision, steps, None


_SECOND_PRESS = ("the switch '{}' was already pressed once. Answer done if it shows what the goal "
                 "asks, otherwise wait")
_NEEDLESS_QUESTION = ("do not ask which app or which way to use. Start the task yourself, for "
                      "example with open_app")


def _asks_before_starting(run: ActionRun, snap: ScreenSnapshot) -> bool:
    """A question on the home screen, before anything was tried."""
    return not run.executed and "launcher" in snap.package


def _stop_at_switch(
    run: ActionRun, steps: list[WireStep], snap: ScreenSnapshot
) -> tuple[list[WireStep], str | None, str | None]:
    """The steps up to the first switch, its name, and an error when it was pressed before.

    A switch needs a moment to change: nothing is planned after it, and a second press would undo
    the first.
    """
    for i, step in enumerate(steps):
        name = switch_name(step.element_id, snap) if step.action == "tap" else None
        if name is None:
            continue
        # In guide mode the user may have pressed it twice: the screen decides, not the count.
        if name not in run.pressed_switches or run.mode == "guide":
            return steps[: i + 1], name, None
        return steps[:i], None, None if i else _SECOND_PRESS.format(name)
    return steps, None, None


def _under_floating_bar(element_id: str | None, snap: ScreenSnapshot) -> bool:
    """Samsung's Settings float a Search bar over the rows: a tap on such a row opens Search."""
    row = next((e for e in snap.elements if e.id == element_id), None)
    if row is None or snap.package != SETTINGS_PACKAGE:
        return False
    x = (row.bounds_norm[0] + row.bounds_norm[2]) / 2
    y = (row.bounds_norm[1] + row.bounds_norm[3]) / 2
    # A row's own switch lies inside the row; a bar over it begins above it.
    return any(e.visible and e.clickable and e.id != row.id
               and e.bounds_norm[0] <= x <= e.bounds_norm[2]
               and e.bounds_norm[1] < row.bounds_norm[1]
               and y <= e.bounds_norm[3] < row.bounds_norm[3]
               for e in snap.elements)


_MODEL_TRIES = 2
_BLIND_SCROLLS = 3  # scrolls in a row that look for something nobody has seen yet
_NOT_LISTED = "tap needs an element_id from the Elements list"
_LOOK_AGAIN = ("your target was not among the items you got. The list now has every item of this "
               "page: choose from it, or leave element_id empty again")
_TRY_ANOTHER_WAY = ("your target is not on this page, and the page has no more items. Go another "
                    "way (back, a menu, a tab), or leave element_id empty again")
_CANNOT_SEE = re.compile(
    r"\b(?:can(?:no|')?t|could not|couldn't|unable to|do(?:es)? not|don't)\s+"
    r"(?:see|find|locate|have an?|appear)\b|\bnot (?:visible|on (?:the|this) screen|available)\b",
    re.IGNORECASE)


def _reports_missing(decision: ActionDecision) -> bool:
    """"I cannot see the button" is not a question: nobody but Saarthi can do something about it."""
    if decision.action != "ask_user" or any(o.strip() for o in decision.options):
        return False
    return "?" not in decision.say or _CANNOT_SEE.search(decision.say) is not None


def _may_scroll_on(run: ActionRun, snap: ScreenSnapshot) -> bool:
    if not snap.can_scroll_down or run.dead_scroll == "scroll_down":
        return False
    last = [s["action"] for s in run.executed[-_BLIND_SCROLLS:]]
    return last != ["scroll_down"] * _BLIND_SCROLLS


_IN_VAIN = "'{}' was tried here and did not work: choose another way"
_CANNOT_SCROLL = "this page cannot scroll that way ({}): choose something else"


def _guide_finds(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any] | None:
    """What the screen settles by itself in guide mode, before the model is asked."""
    if results_shown(run, snap):
        return _done(run, "done", "results_shown", run.language, proof=snap)
    last = run.executed[-1]["action"] if run.executed else ""
    who = person_not_listed(run, snap)
    if who is None:
        return None
    if last != "wait":
        return _command(run, snap, "tree", [WireStep(action="wait")])  # still searching
    return _done(run, "ask_user", "no_person", run.language, chip_list=[],
                 speech=messaging_sentence("no_person", run.language, who, to_self=False))


def _asks_to_book(run: ActionRun, decision: ActionDecision) -> bool:
    """"Should I book it?": Action never books, so it must not offer to."""
    return run.mode == "action" and any(
        FINAL_BUTTON.search(t) for t in (decision.say or "", *decision.options))


_PATIENT_WAITS = 5  # more than any rule here waits by itself
_COUNTING_LIMIT = 9  # presses in a row on one page where only numbers change
_EMPTY_LOOKS = 2  # looks at a page without a word before the model is asked about it


def _just_waited(run: ActionRun, times: int) -> bool:
    last = run.executed[-times:]
    return len(last) == times and all(s["action"] == "wait" for s in last)


def _wait_for_fares(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any]:
    """The last button is there and the prices are not: look again, then say so."""
    if looks_left(run.executed):
        return _command(run, snap, "tree", [WireStep(action="wait")])
    return _done(run, "failed", "no_fares", run.language, speech=msg("no_fares", run.language))


_ADDRESS_IS_THE_USERS = (
    "'{}' chooses a delivery address, and that belongs to the user. Close this sheet, or go on with "
    "something that needs no address. Only when there is no other way, answer with the same tap "
    "again: the user is then asked")
_OTHER_WORDS = "type the words of the goal: '{}' is not what the user asked for"
_ONLY_SUGGESTIONS = ("these are suggestions under the keyboard, not the results. Open the results. If "
                     "this app shows its results here, answer done again with the result")
_NOT_NAMED = ("no result on this page names '{}'. If a result is the same thing under another name, "
              "answer done again with that result and match exact. If '{}' is a name or a model that "
              "is not here, answer done with match similar")
_NOT_A_RESULT = "element '{}' is only the search words. Name a result, or go on with the task"


_WRONG_ICON = ("the icon without a name that was pressed last was not {}: this is another page. Go back "
               "if it does not help, and choose another way")


def _nameless(step: WireStep, snap: ScreenSnapshot) -> Element | None:
    el = next((e for e in snap.elements if e.id == step.element_id), None)
    if step.action != "tap" or el is None or _label(el) or el.role.value in _UNLABELLED_OK:
        return None
    return el


def _icon_key(el: Element, snap: ScreenSnapshot) -> str:
    return f"{signature(snap)}|{[round(x, 2) for x in el.bounds_norm]}"


def _icon_was_wrong(run: ActionRun, snap: ScreenSnapshot) -> str | None:
    """What the icon pressed last was taken for, when the page after it shows something else."""
    claim, run.icon_claim = run.icon_claim, None
    if claim is None or not run.executed or run.executed[-1]["action"] != "tap":
        return None
    purpose, key = claim.split("|", 1)
    if outcome_seen(purpose, key.rsplit("|", 1)[0], snap):
        return None
    run.wrong_icons = [*run.wrong_icons, key][-_WRONG_ICONS_KEPT:]
    return purpose


def _searched(run: ActionRun) -> str | None:
    """What was searched for in this run, once its words were sent."""
    subject = search_subject(run.goal)
    sent = run.intent_kind == "SEARCH" or any(s["action"] == "type_text" for s in run.executed)
    return subject if subject and sent else None


def _not_found(run: ActionRun, subject: str, *, nothing: bool) -> dict[str, Any]:
    """The search was done and what was asked for is not there: said plainly, never "done"."""
    code = "no_results" if nothing else "no_exact_match"
    return _done(run, "stopped", code, run.language,
                 speech=msg(code, run.language).format(x=subject))


def _judge_search(run: ActionRun, decision: ActionDecision, snap: ScreenSnapshot, *, told: bool,
                  ) -> tuple[dict[str, Any] | None, str | None]:
    """The end of a search that found something else, or why "done" is not accepted yet."""
    subject = _searched(run)
    if subject is None or "launcher" in snap.package or goes_past_results(run.goal):
        return None, None
    found = classify(subject, snap)
    if (found.kind in ("similar", "unrelated") and found.results < _FEW_RESULTS and run.executed
            and run.executed[-1]["action"] in _OPENS_A_PAGE and not snap.keyboard_visible
            and decision.match != "exact"):
        return _command(run, snap, "tree", [WireStep(action="wait")]), None  # they may still load
    if found.kind == "none" or decision.match == "none":
        return _not_found(run, subject, nothing=True), None
    if snap.keyboard_visible and not told:
        return None, _ONLY_SUGGESTIONS
    if found.kind == "exact":
        return None, None
    if surely_missing(found) or decision.match == "similar":
        return _not_found(run, subject, nothing=False), None
    proof = next((e for e in snap.elements if e.id == decision.element_id), None)
    if proof is None or is_echo(proof, snap, subject):
        return None, _NOT_A_RESULT.format(decision.element_id)
    if not told or decision.match is None:
        words = spoken_words(subject, found.missing)
        return None, _NOT_NAMED.format(words, words)
    return None, None


def _chooses_address(step: WireStep, snap: ScreenSnapshot) -> bool:
    return step.action in ("tap", "long_press", "type_text") and address_choice(
        step.element_id, step.label, [e.model_dump() for e in snap.elements])


def _asks_for_address(snap: ScreenSnapshot) -> bool:
    return is_address_page([t for e in snap.elements if e.visible for t in (e.text, e.desc) if t])


def _leave_the_address(run: ActionRun) -> dict[str, Any]:
    """The app does not go on without an address, and which one is the user's choice."""
    return _done(run, "ask_user", "choose_address", run.language,
                 speech=msg("choose_address", run.language), chip_list=[])


def _backs(run: ActionRun) -> int:
    return sum(s["action"] == "back" for s in run.executed)


def _page_proves_it(run: ActionRun, snap: ScreenSnapshot) -> bool:
    """A search whose results name the thing, or a switch as asked, needs no second opinion."""
    subject = _searched(run)
    if subject is not None and not goes_past_results(run.goal):
        return classify(subject, snap).kind == "exact"
    return asked_state(run.goal, snap.package) is not None  # its switch was just checked


async def _ask_local_model(run: ActionRun, snap: ScreenSnapshot, prompt: str,
                           earlier: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The same decision from a small local model, which only picks from a short list."""
    from app.llm import pick_model
    from app.llm.factory import get_llm_client

    if earlier and pick_model.is_not_there(earlier[-1]):
        return dict(earlier[-1])  # the same screen and the same question: the same answer
    client: Any = get_llm_client()
    raw, asked_now = await decision_cache.ask_once(
        decision_cache.key(run.run_id, "pick", prompt, len(earlier)),
        lambda: pick_model.pick(client, run, snap, earlier))
    run.llm_calls += asked_now
    if raw is not None:
        earlier.append(raw)
    return raw


async def _ask_model(run: ActionRun, snap: ScreenSnapshot, prompt: str, route: Route,
                     earlier: list[dict[str, Any]] | None = None, *, refusal: str | None = None) -> dict[str, Any] | None:
    """The model's answer. A repeat of a question that is still open shares its answer.

    [earlier] collects the answers that were turned down for this screen (local model only).
    """
    from app.llm.factory import llm_provider

    settings = get_settings()
    if llm_provider(settings) == "sico":
        if settings.sico_page_help:
            # Page suggestions are text only. Never fall through to USB capture.
            return None
        from app.agent import sico_step

        return await sico_step.decide(run, snap, [] if earlier is None else earlier, refusal=refusal)
    if llm_provider(settings) == "ollama":
        return await _ask_local_model(run, snap, prompt, [] if earlier is None else earlier)
    system = system_for(run, snap) if settings.ai_compact_prompt else None
    name = decision_cache.key(run.run_id, prompt, system, route.cheap)
    started = time.perf_counter()
    raw, asked_now = await decision_cache.ask_once(
        name, lambda: _invoke_model(prompt, navigation=route.cheap, system=system))
    run.llm_calls += asked_now
    if not asked_now and (asked := cost_ledger.current_decision()) is not None:
        # Shared with a request that is still open: it is as trustworthy as the model behind it.
        asked.model = settings.gemini_navigation_model.strip() if route.cheap else None
    log.info("action_model_call", ok=raw is not None, reused=not asked_now,
             ms=round((time.perf_counter() - started) * 1000.0, 1),
             route="navigation" if route.cheap else "standard", why=route.reason)
    return raw


def _private_for_sico(snap: ScreenSnapshot) -> bool:
    """Sico gets a picture, so a page that only the server knows as private is refused before it."""
    from app.agent.nodes.safety import _is_payment_or_otp_screen
    from app.llm.factory import llm_provider

    return (llm_provider() == "sico" or get_settings().sico_page_help) and _is_payment_or_otp_screen(snap.model_dump())[0]


async def _planned_step(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any] | None:
    """What the usual way through the app settles without a look at the screen by Sico.

    First the app itself: the phone keeps its home page and its list of apps to itself, so nobody
    could look for the icon there. Then every step that Android names exactly once.
    """
    if not route_hint.enabled() or (way := await route_hint.way_for(run)) is None:
        return None
    step = route_hint.next_by_name(run, snap)
    if step is not None and not _under_floating_bar(step.element_id, snap):
        return _command(run, snap, "recipe", [step])
    if run.executed or _named_app(run) is not None:
        return None
    package = route_hint.app_to_open(run, way)
    if package is None or package == snap.package:
        return None
    if (compute_risk_tier(None, None, package, "none") == "high"
            or package in REMOTE_ACCESS_PACKAGES):
        return None
    run.app_package, run.app_name = package, way.app or None
    return _command(run, snap, "intent", [_open_app(run, package)])


_MARKED = "the marked place"


def _marked_place(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any] | None:
    """Guide mode: a ring where Sico would press, when the page has no name for that place.

    Nothing is pressed. The name cannot be checked, so the user is told to check first.
    """
    point, run.point = run.point, None
    if run.mode != "guide" or point is None or snap.sensitive:
        return None
    step = WireStep(action="vision_tap", point_norm=point, risk="medium", label=_MARKED)
    if tried_in_vain(run, step, snap):
        return None
    return _command(run, snap, "vision", [step])


async def _tree_rung(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any]:
    if run.mode == "action" and ride_options_shown(run.goal, snap):
        speech = msg("ride_options", run.language)
        if place := place_not_seen(run.goal, snap):
            speech = f"{speech} {msg('check_place', run.language).format(place=place)}"
        return _done(run, "done", "ride_options", run.language, proof=snap, speech=speech, chip_list=[])
    if run.pressed_switches and switch_as_asked(run.goal, run.pressed_switches[-1], snap):
        return _done(run, "done", "switch_set", run.language, proof=snap, speech=_state_speech(
            run, run.pressed_switches[-1], asked_state(run.goal, snap.package)))
    if choice_as_asked(run.goal, snap):
        return _done(run, "done", "setting_done", run.language, proof=snap)
    if run.mode == "guide" and (found := _guide_finds(run, snap)) is not None:
        return found
    settings = get_settings()
    vision_ok = vision_may_help(run, snap)
    if (run.executed and not vision_ok and nothing_to_read(snap)
            and not _just_waited(run, _EMPTY_LOOKS)):
        return _command(run, snap, "tree", [WireStep(action="wait")])
    err = _CANNOT_SCROLL.format(run.dead_scroll) if run.dead_scroll else None
    if _backs(run) >= _ADDRESS_BACKS and _asks_for_address(snap):
        return _leave_the_address(run)
    if (wrong := _icon_was_wrong(run, snap)) is not None:
        err = _WRONG_ICON.format(wrong)
    draft = quoted_comment(run.goal) if run.mode == "action" and initial_search(run.goal) else None
    unproven = False
    whole = False
    doubted = False
    if settings.ai_milestones_enabled and (step := next_from_plan(run, snap)) is not None:
        return _command(run, snap, "recipe", [step])
    if snap.sensitive or _private_for_sico(snap):
        # The phone marked this page as private (a PIN, a code, a bank). Every step on it is refused
        # anyway, so its text is not sent to a model first.
        return _done(run, "refused", "veto:sensitive_screen", run.language, chip_list=[])
    if (planned := await _planned_step(run, snap)) is not None:
        return planned
    told = False  # a search that looks unfinished is questioned once, with one more try
    raw: dict[str, Any] | None = None
    earlier: list[dict[str, Any]] = []
    for attempt in range(_MODEL_TRIES + 1):
        if attempt >= _MODEL_TRIES + told:
            break
        if run.llm_calls >= settings.ai_max_model_decisions_per_task:
            return _done(run, "failed", "model_call_limit", run.language,
                         speech=msg("budget", run.language))
        if attempt and budget.is_low():
            return _done(run, "failed", "out_of_time", run.language)
        prompt = build_prompt(run, snap, err, whole=whole)
        route = Route(False, "second_opinion") if doubted else route_action(run, snap, attempt)
        with cost_ledger.decision("guide_step" if run.mode == "guide" else "action_step",
                                  route.reason) as asked:
            raw = await _ask_model(run, snap, prompt, route, earlier, refusal=err)
        # Provider retries are already bounded. Only a concrete proposal can be corrected.
        if raw is None:
            cost_ledger.note_decision("no_answer", asked=asked)
            break
        decision, steps, err = validate_action_decision(raw, snap, vision_ok=vision_ok,
                                                        guided=run.mode == "guide")
        cost_ledger.note_decision("invalid" if decision is None else "valid", asked=asked,
                                  action=decision.action if decision else None)
        if not steps and err is not None and (marked := _marked_place(run, snap)) is not None:
            return marked
        if err == _NOT_LISTED or (decision is not None and _reports_missing(decision)):
            if not earlier and not whole and not all_listed(snap, choose_elements(run, snap, whole=False)):
                whole, err = True, _LOOK_AGAIN
                continue
            if _may_scroll_on(run, snap):
                return _command(run, snap, "tree", [WireStep(action="scroll_down")])
            if run.executed and run.executed[-1]["action"] in _OPENS_A_PAGE:
                # Letterboxd shows its tabs first and the rest a second later: the page was read early.
                return _command(run, snap, "tree", [WireStep(action="wait")])
            if attempt == 0:
                err = _TRY_ANOTHER_WAY
                continue
            return _stuck(run, snap, "target_not_found")
        if decision is None:
            continue
        if draft is not None:
            # No tap after typing, including a model-batched Post. The next
            # snapshot must show the exact draft before we report completion.
            if decision.action == "done":
                err = "The requested comment has not been verified in the editor yet."
                unproven = True
                continue
            steps = steps[:1]
            if any(s.action == "tap" and (s.label or "").strip().lower() in
                   ("post", "send", "publish") for s in steps):
                err = "The user asked for a draft only. Never submit it."
                continue
            if (steps and steps[0].action == "type_text" and
                    (steps[0].text != draft or "comment" not in (steps[0].label or "").lower())):
                err = "Type the exact quoted draft only in the comment field."
                continue
        if run.dead_scroll and decision.action == run.dead_scroll:
            err = _CANNOT_SCROLL.format(run.dead_scroll)
            continue
        if decision.action == "done":
            err = not_proven(run, decision, snap)
            if err is not None:
                unproven = True
                continue
            ended, err = _judge_search(run, decision, snap, told=told)
            if ended is not None:
                return ended
            if err is not None:
                unproven = told = True
                continue
            if (route.cheap and asked.model == settings.gemini_navigation_model.strip()
                    and settings.ai_verify_cheap_done and not _page_proves_it(run, snap)):
                doubted = True  # the main model is asked the same: a wrong "done" is the worst end
                continue
            shown = next((e for e in snap.elements if e.id == decision.element_id), None)
            name = switch_name(decision.element_id, snap) or _label(shown)
            return _done(run, "done", "model_done", run.language, proof=snap, speech=_state_speech(
                run, name, asked_state(run.goal, snap.package)))
        if decision.action == "ask_user":
            if attempt == 0 and _asks_before_starting(run, snap):
                err = _NEEDLESS_QUESTION
                continue
            if attempt == 0 and not _backs(run) and _asks_for_address(snap):
                err = _ADDRESS_IS_THE_USERS.format("Asking now")
                continue
            if _asks_to_book(run, decision):
                if fares_missing(run.goal, snap):
                    return _wait_for_fares(run, snap)
                return _done(run, "stopped", "final_button", run.language,
                             speech=msg("final_button", run.language), chip_list=[])
            q = lint_speech_text(decision.say or msg("failed", run.language))
            return _done(run, "ask_user", "model_ask_user", run.language, speech=q,
                         chip_list=[o for o in decision.options if o.strip()][:3])
        if steps[0].action == "tap" and _under_floating_bar(steps[0].element_id, snap):
            steps = [WireStep(action="scroll_down")]
        if attempt == 0 and _chooses_address(steps[0], snap):
            err = _ADDRESS_IS_THE_USERS.format(mask_private(steps[0].label or "this"))
            continue
        typed = next((s.text for s in steps if s.action == "type_text"), None)
        if typed and attempt == 0 and loses_the_words(run.goal, typed):
            err = _OTHER_WORDS.format(typed)
            continue
        if tried_in_vain(run, steps[0], snap):
            err = _IN_VAIN.format(steps[0].label)
            continue
        icon = _nameless(steps[0], snap)
        if icon is not None and steps[0].label:
            if _icon_key(icon, snap) in run.wrong_icons:
                err = _IN_VAIN.format("the icon")
                continue
            run.icon_claim = f"{steps[0].label.lower()}|{_icon_key(icon, snap)}"
            steps = steps[:1]  # what follows depends on what the icon really does
        steps, run.pending_switch, err = _stop_at_switch(run, steps, snap)
        if err is not None:
            continue
        if (run.mode == "action" and steps and FINAL_BUTTON.search(steps[0].label or "")
                and fares_missing(run.goal, snap)):
            return _wait_for_fares(run, snap)
        rung = "vision" if steps and steps[0].action == "vision_tap" else "tree"
        said = decision.say or (None if settings.ai_compact_prompt
                                else msg("acting", run.language))
        return _command(run, snap, rung, steps, said)
    if told and run.executed and run.executed[-1]["action"] in _OPENS_A_PAGE:
        return _command(run, snap, "tree", [WireStep(action="wait")])  # the results may still load
    if told and not snap.keyboard_visible and not goes_past_results(run.goal):
        # Pictures without words, or a page the model cannot name a result on: said, not claimed.
        return _done(run, "stopped", "results_not_read", run.language,
                     speech=msg("results_not_read", run.language))
    if unproven:
        return _done(run, "failed", "done_not_proven", run.language,
                     speech=guide_say("unproven", run.language))
    if raw is None:  # no answer at all (no credit, no network): the page is not to blame
        if cost_ledger.scope().get("cost_limited"):
            return _done(run, "failed", "cost_limit", run.language, speech=msg("budget", run.language))
        return _no_step(run, snap, "model_unavailable")
    return _stuck(run, snap, "model_invalid")


# --- The node ---------------------------------------------------------------------------------


def _refused(goal: str) -> bool:
    """A request to pay or to share a secret. "Pay slip" in an email is not a request to pay."""
    if is_email_request(goal) and not holds_a_secret(goal):
        return False
    return is_refused_intent(goal)


def _start_run(state: SessionState, event: dict[str, Any]) -> ActionRun:
    goal = str(event.get("goal") or state.transcript or "").strip()
    language = str(event.get("language") or state.prefs.language or "en")
    guided = event.get("mode") == "guide"
    app = event.get("app") or {}
    if app and (compute_risk_tier(None, None, app["package"], "none") == "high"
                or app["package"] in REMOTE_ACCESS_PACKAGES or about_the_app(goal)):
        app = {}  # never opened, or not where the task is done
    return ActionRun(
        app_package=app.get("package"),
        app_name=app.get("name"),
        mode="guide" if guided else "action",
        # WhatsApp's "Send to..." list comes with the message filled in: that is doing it for her.
        messaging_off=guided,
        run_id=f"run_{uuid.uuid4().hex[:10]}",
        goal=goal,
        language=language,
        # The phone's current choice; /vision/ground checks the stored consent again.
        vision_consent=bool(event.get("vision_consent")) and not guided,
        started_at=time.time(),
    )


def _notes_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """"Make a note saying ..."; None hands over to the next rung."""
    words = None if run.notes_off else match_note(run.goal)
    if words is None:
        return None
    if first:
        return _command(run, snap, "recipe", [open_notes_step()])
    move = notes_next(words, snap, run.executed)
    if move is None:
        run.notes_off = True
        log.info("action_notes_miss", step=run.step_count)
        return None
    if move.kind == "unsure":
        return _done(run, "failed", "note_not_confirmed", run.language,
                     speech=msg("unknown", run.language))
    if move.step is None:
        return _done(run, "done", "note_written", run.language, proof=snap)
    return _command(run, snap, "recipe", [move.step])


def _messaging_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """Rungs 1 and 2 for "send <message> to <person> on WhatsApp"; None hands over to the model."""
    goal = None if run.messaging_off else parse_message_goal(run.goal)
    if goal is None:
        return None
    if first:
        return _command(run, snap, "intent", [open_picker_step(goal)])
    if run.executed and run.executed[-1].get("label") == "Send":
        again = messaging_next(goal, snap)
        if again is not None and again.step is not None and again.step.label == "Send":
            return _done(run, "failed", "send_not_confirmed", run.language,
                         speech=msg("unknown", run.language))
        return _done(run, "done", "message_sent", run.language, proof=snap,
                     speech=messaging_sentence("sent", run.language, goal.who, to_self=False))
    waits = sum(1 for s in run.executed if s["action"] == "wait")
    chosen = next((str(s.get("label")) for s in reversed(run.executed)
                   if s["action"] == "tap" and goal.is_person(str(s.get("label") or ""))), None)
    move = messaging_next(goal, snap, waits=waits, chosen=chosen)
    if move is None and snap.package != goal.package and waits < _EDITOR_WAITS:
        move = MessagingMove(WireStep(action="wait"), say="finding")  # WhatsApp is still opening
    if move is None:
        run.messaging_off = True
        log.info("action_messaging_miss", step=run.step_count)
        return None

    def say(code: str) -> str:
        return messaging_sentence(code, run.language, goal.who, to_self=goal.to_self)

    if move.ask is not None:
        return _done(run, "ask_user", move.ask, run.language, speech=say(move.ask), chip_list=[])
    assert move.step is not None
    return _command(run, snap, "recipe", [move.step], say(move.say) if move.say else None)


def _calling_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """"Call Nihil": finds the person in Contacts and leaves the call button to the user."""
    who = None if run.calling_off else parse_call_goal(run.goal)
    if who is None:
        return None
    if first:
        return _command(run, snap, "recipe", [open_contacts_step()])
    opened = next((str(s.get("label")) for s in reversed(run.executed)
                   if s["action"] == "tap" and fits_name(str(s.get("label") or ""), who)), None)
    waits = sum(1 for s in run.executed if s["action"] == "wait")
    move = calling_next(who, snap, opened=opened, waits=waits)
    tapped = any(s["action"] == "tap" for s in run.executed)
    if move is None and not tapped and waits < _EDITOR_WAITS:
        return _command(run, snap, "recipe", [WireStep(action="wait")])  # still opening
    if move is None:
        run.calling_off = True
        log.info("action_calling_miss", step=run.step_count)
        return None
    if move.found is not None:
        return _done(run, "done", "ready_to_call", run.language, proof=snap,
                     speech=messaging_sentence("ready_to_call", run.language, move.found,
                                               to_self=False))
    if move.ask is not None:
        return _done(run, "ask_user", move.ask, run.language, chip_list=[],
                     speech=messaging_sentence(move.ask, run.language, who, to_self=False))
    assert move.step is not None
    return _command(run, snap, "recipe", [move.step],
                    messaging_sentence("finding", run.language, who, to_self=False))


MAIN_SETTINGS = "android.settings.SETTINGS"


def _setting_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """One switch or page of the phone's Settings; None hands over to the next rung."""
    goal = None if run.setting_off or run.recipe_plan is not None else match_setting(run.goal)
    size = None if run.setting_off or goal is not None else match_text_size(run.goal)
    if goal is None and size is None:
        return None
    if first:
        opening = open_text_size_step() if goal is None else open_page_step(goal)
        return _command(run, snap, "recipe", [opening])
    if size and run.initial_font_scale is None and snap.package == "com.android.settings":
        run.initial_font_scale = snap.font_scale
    move = (setting_next(goal, snap, run.executed) if goal is not None
            else text_size_next(size, snap, run.executed, run.initial_font_scale))
    if move is None:
        run.setting_off = True
        log.info("action_setting_miss", step=run.step_count)
        return None
    if move.kind == "done":
        speech = None
        if goal is not None:
            speech = (_state_speech(run, goal.topic.name, goal.direction) if goal.direction
                      else msg("page_open", run.language).format(x=goal.topic.name))
        return _done(run, "done", "setting_done", run.language, proof=snap, speech=speech)
    if move.kind == "locked" and goal is not None:
        return _done(run, "failed", "setting_locked", run.language,
                     speech=msg("setting_locked", run.language).format(x=goal.topic.name))
    if move.kind == "unsure" and run.mode == "guide" and goal is not None:
        # The user has not changed it, or changed it back: ask again, claim nothing.
        move = setting_next(goal, snap, []) or move
    if move.step is not None and move.step.action == run.dead_scroll:
        run.setting_off = True
        return None
    if move.kind == "unsure" or move.step is None:
        return _done(run, "failed", "switch_not_confirmed", run.language,
                     speech=msg("unknown", run.language))
    scrolled = any(s["action"] == "scroll_down" for s in run.executed)
    on_a_long_page = goal is not None and bool(goal.topic.rows or goal.topic.switch_row)
    if (move.step.action == "tap" and on_a_long_page and not scrolled
            and _under_floating_bar(move.step.element_id, snap)):
        return _command(run, snap, "recipe", [WireStep(action="scroll_down")])
    say = (setting_sentence(goal.topic.name, goal.direction, run.language)
           if goal is not None and goal.direction and move.step.label == goal.topic.name else None)
    return _command(run, snap, "recipe", [move.step], say)


def _opened_settings_page(run: ActionRun) -> bool:
    """The step that failed opened a page of Settings, for the first time in this run."""
    step = run.pending_steps[0] if run.pending_steps else {}
    return not run.setting_off and (step.get("intent") or {}).get("kind") == "OPEN_SETTINGS"


def _open_main_settings(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any]:
    """This phone has no such page: the model finds the way from the front page of Settings."""
    run.setting_off = True
    run.recipe_plan = None
    log.info("action_setting_page_missing")
    return _command(run, snap, "recipe", [WireStep(
        action="open_intent", label="Settings",
        intent={"kind": "OPEN_SETTINGS", "action": MAIN_SETTINGS})])


def _slider_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """Moves the brightness or ringtone slider once (in guide mode the user slides it herself);
    None hands over to the next rung."""
    screen_way = None if run.setting_off else match_brightness(run.goal)
    ring_way = None if run.setting_off or screen_way else match_ring_volume(run.goal)
    if screen_way is not None:
        opening, move = open_brightness_step(), brightness_next(screen_way, snap, run.executed)
    elif ring_way is not None:
        opening, move = open_ring_volume_step(), ring_volume_next(ring_way, snap, run.executed)
    else:
        return None
    if first:
        return _command(run, snap, "recipe", [opening])
    if move is None:
        run.setting_off = True
        log.info("action_slider_miss", step=run.step_count)
        return None
    if move.kind == "unsure":
        return _done(run, "failed", "slider_unverified", run.language)
    if move.kind == "done":
        return _done(run, "done", "slider_moved", run.language, proof=snap)
    return _command(run, snap, "recipe", [move.step])


def _youtube_rung(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any] | None:
    """A YouTube search step by step, or the video of a search that is open already (action mode).
    None hands over to the next rung.
    """
    move = youtube_next(run, snap)
    if move is None:
        return None
    if move.kind == "playing":
        return _done(run, "done", "video_opened", run.language, proof=snap,
                     speech=msg("video_open", run.language))
    if move.step is None:
        return _done(run, "ask_user", "video_choice_needed", run.language,
                     speech=guide_say("choose_video", run.language))
    cmd = _command(run, snap, "recipe", [move.step])
    if move.kind == "video":
        run.pending_rung = VIDEO_RUNG
        cmd["action_run"] = run.model_dump()
    return cmd


def _sum_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """A sum pressed on the phone's calculator; None hands over to the next rung."""
    keys = None if run.sum_off else match_sum(run.goal)
    if keys is None:
        return None
    if first:
        return _command(run, snap, "recipe", [WireStep(action="open_app", package=CALCULATOR)])
    pressed = sum(1 for s in run.executed if s["action"] == "tap")
    right = answer_shown(keys, snap) if pressed >= len(keys) else None
    if pressed >= len(keys) and right is not True:
        # Another number is there, or the display is hidden and the user may have pressed a key twice.
        return _done(run, "failed", "sum_not_checked", run.language,
                     speech=guide_say("unproven", run.language))
    if pressed >= len(keys):
        return _done(run, "done", "sum_done", run.language, proof=snap)
    steps = next_keys(keys, pressed, snap)
    if steps is not None:
        return _command(run, snap, "recipe", steps)
    if sum(1 for s in run.executed if s["action"] == "wait") < _EDITOR_WAITS:
        return _command(run, snap, "recipe", [WireStep(action="wait")])
    run.sum_off = True
    return None


def _only_opens(run: ActionRun) -> str | None:
    """The app to open when that is the whole request."""
    if run.app_package and run.app_name and opens_only_app(run.goal, run.app_name):
        return run.app_package
    return only_opens(run.goal)


def _named_app(run: ActionRun) -> str | None:
    """The app the request names: from the names the server knows, or the phone's own apps."""
    return named_app_for(run.goal) or run.app_package


def _open_app(run: ActionRun, package: str) -> WireStep:
    name = run.app_name if package == run.app_package else app_name(package)
    return WireStep(action="open_app", package=package, label=name)


def _open_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """"Open my photos": finished as soon as an app is on the screen."""
    package = _only_opens(run)
    if package is None:
        return None
    if first:
        return _command(run, snap, "intent", [_open_app(run, package)])
    if [s["action"] for s in run.executed] != ["open_app"] or snap.package != package:
        return None
    return _done(run, "done", "app_opened", run.language, proof=snap)


_GUIDE_APPS = {
    "SET_ALARM": "com.google.android.deskclock",
    "SET_TIMER": "com.google.android.deskclock",
    "OPEN_CALENDAR_EVENT": "com.google.android.calendar",
    "DIAL": "com.google.android.dialer",
    "WRITE_EMAIL": GMAIL,
}


def _kept_spec(match: IntentMatch) -> dict[str, Any]:
    """What the run remembers of the intent. The text of an email is not stored."""
    if match.kind != "WRITE_EMAIL":
        return match.spec
    return {"kind": match.kind, "has_address": bool(match.spec.get("to"))}


def _left_to_user(run: ActionRun) -> str | None:
    """The last tap that Saarthi leaves to the user after an intent, said in one line."""
    if run.intent_kind == "DIAL":
        return msg("call_button", run.language)
    if run.intent_kind == "WRITE_EMAIL":
        known = bool((run.intent_spec or {}).get("has_address"))
        return msg("email_ready" if known else "email_no_address", run.language)
    return None


def _guide_opening(match: IntentMatch) -> WireStep | None:
    """The app where the user does herself what the intent would have done for her."""
    package = _GUIDE_APPS.get(match.kind) or (match.spec or {}).get("package")
    return WireStep(action="open_app", package=str(package)) if package else None


def _bounds_itself(run: ActionRun) -> bool:
    """Rungs that stay on one screen on purpose and count their own steps."""
    return (not run.sum_off and match_sum(run.goal) is not None) or (
        not run.setting_off and run.recipe_plan is None
        and (match_setting(run.goal) is not None or match_text_size(run.goal) is not None
             or match_brightness(run.goal) is not None
             or match_ring_volume(run.goal) is not None)) or (
        not run.notes_off and match_note(run.goal) is not None)


async def _next_decision(run: ActionRun, snap: ScreenSnapshot, event: dict[str, Any],
                         first: bool) -> dict[str, Any]:
    settings = get_settings()
    if (run.intent_spec or {}).get("kind") == "SET_ALARM":
        if alarm_enabled(snap, run.intent_spec["hour"], run.intent_spec["minutes"]):
            return _done(run, "done", "alarm_verified", run.language, proof=snap)
    if stopwatch_open(run.goal, snap):
        return _done(run, "done", "stopwatch_open", run.language, proof=snap)
    if (query := match_search(run.goal)) and query.get("play") and video_playing(snap, query["query"]):
        return _done(run, "done", "video_opened", run.language, proof=snap,
                     speech=msg("video_open", run.language))
    remember_first_look(run, snap)
    # Rung 1: intent (only as the first move of a run).
    if first:
        match = match_intent(run.goal, local_day(event), run.language)
        if match is not None:
            writes_herself = run.mode == "guide" and match.kind == "WRITE_EMAIL"
            if (match.kind == "WRITE_EMAIL" and match.question
                    and asks_for_empty_email(run.spoken or run.goal)):
                match = replace(match, question=None, spec={**match.spec, "empty": True})
            if match.question and not writes_herself:
                return _done(run, "ask_user", "intent_needs_detail", run.language,
                             speech=match.question, chip_list=match.options)
            if run.mode == "guide" and match.kind == "SET_TORCH":
                # Its button is in the panel above every app. The phone only waits until the torch
                # is as asked: WAIT_TORCH, never SET_TORCH, which would switch it.
                run.intent_kind = match.kind
                wait_for = {**(match.spec or {}), "kind": "WAIT_TORCH"}
                return _command(run, snap, "intent",
                                [WireStep(action="open_intent", intent=wait_for, label="Torch")])
            if run.mode == "guide" and match.kind == "SET_ALARM":
                run.intent_spec = _kept_spec(match)
            if run.mode == "guide" and (guide_open := _guide_opening(match)) is not None:
                return _command(run, snap, "intent", [guide_open])
        if match is not None and run.mode == "action":
            run.intent_used = True
            run.intent_kind = match.kind
            run.intent_spec = _kept_spec(match)
            return _command(run, snap, "intent",
                            [WireStep(action="open_intent", intent=match.spec,
                                      label=_intent_label(match.kind, match.spec))])
        plan = recipe_plan_for(run.goal)
        if plan is None and (opening := _setting_rung(run, snap, first=True)
                             or _slider_rung(run, snap, first=True)
                             or _notes_rung(run, snap, first=True)
                             or _sum_rung(run, snap, first=True)) is not None:
            return opening
        if plan is None and (sending := _messaging_rung(run, snap, first=True)) is not None:
            return sending
        if plan is None and (calling := _calling_rung(run, snap, first=True)) is not None:
            return calling
        if plan is None and (opened := _open_rung(run, snap, first=True)) is not None:
            return opened
        app = _named_app(run) if plan is None else None
        if app is not None and app != snap.package:
            return _command(run, snap, "intent", [_open_app(run, app)])
        if plan is not None:
            run.recipe_plan = plan
            open_step = recipe_open_step(run)
            # Outside the recipe's own app, its labels may match something unrelated (a launcher
            # lists every icon, hidden pages included), so the app is opened first.
            if open_step is not None and not _in_recipe_app(run, snap):
                return _command(run, snap, "recipe", [open_step])
            nxt = recipe_next(run, snap)
            if nxt is not None and nxt[0] == "done":
                return _done(run, "done", "already_satisfied", run.language, proof=snap)
            if nxt is not None and isinstance(nxt[1], WireStep):
                return _command(run, snap, "recipe", [nxt[1]])
            if open_step is not None:
                return _command(run, snap, "recipe", [open_step])
    if not first and (own := _setting_rung(run, snap, first=False)
                      or _slider_rung(run, snap, first=False)
                      or _notes_rung(run, snap, first=False)
                      or _sum_rung(run, snap, first=False)) is not None:
        return own
    if not first and (tube := _youtube_rung(run, snap)) is not None:
        return tube
    if not first and (move := _messaging_rung(run, snap, first=False)) is not None:
        return move
    if not first and (calling := _calling_rung(run, snap, first=False)) is not None:
        return calling
    if not first and (opened := _open_rung(run, snap, first=False)) is not None:
        return opened
    # After an intent opened a prefilled editor: the only step left is Save (confirmed).
    if run.intent_used and not first:
        last = run.executed[-1]["action"] if run.executed else ""
        if last == "tap" and run.executed[-1].get("rung") == "intent_save":
            # "Save" is still there: the editor, or its "save or discard?" question, did not close.
            if _find_save_button(snap) is not None:
                return _done(run, "failed", "save_not_confirmed", run.language,
                             speech=msg("unknown", run.language))
            return _done(run, "done", "intent_saved", run.language, proof=snap)
        save = _find_save_button(snap)
        if save is not None:
            cmd = _command(run, snap, "intent",
                           [WireStep(action="tap", element_id=save.id, label=_label(save),
                                     risk="medium")],
                           msg("confirm", run.language))
            run.pending_rung = "intent_save"
            cmd["action_run"] = run.model_dump()
            return cmd
        # The editor opens with an animation: look again before paying for a model call.
        waits = sum(1 for s in run.executed if s["action"] == "wait")
        if waits < _EDITOR_WAITS and len(run.executed) == waits + 1:
            return _command(run, snap, "intent", [WireStep(action="wait")],
                            step_sentence({"action": "open_intent", "intent": run.intent_spec},
                                          run.language))
    # Rung 2: recipe, while it keeps matching the live screen.
    if run.recipe_plan is not None and not first:
        open_step = recipe_open_step(run)
        if open_step is not None and not run.executed and not _in_recipe_app(run, snap):
            return _command(run, snap, "recipe", [open_step])
        nxt = recipe_next(run, snap)
        if nxt is not None and nxt[0] == "done":
            return _done(run, "done", "recipe_complete", run.language, proof=snap)
        if nxt is not None and isinstance(nxt[1], WireStep):
            return _command(run, snap, "recipe", [nxt[1]])
        log.info("action_recipe_miss", step=run.recipe_step)
        run.recipe_plan = None  # fall through to the tree rung for the rest
    if not settings.action_mode_enabled:
        return _done(run, "failed", "action_mode_disabled", run.language)
    return await _tree_rung(run, snap)


def _search_opened(run: ActionRun, snap: ScreenSnapshot | None) -> dict[str, Any] | None:
    """An intent opened the results of a search. Opening them proves nothing: they are read first.

    None leaves a page that does not name what was asked for to the model.
    """
    spec = run.intent_spec or {}
    subject = str(spec.get("query") or "")
    if snap is None:
        return _done(run, "stopped", "results_not_read", run.language,
                     speech=msg("results_not_read", run.language))
    if snap.package == spec.get("package"):
        found = classify(subject, snap)
        if found.kind == "exact":
            return _done(run, "done", "intent_done", run.language, proof=snap)
        if found.kind == "none":
            return _not_found(run, subject, nothing=True)
    if not _just_waited(run, _EDITOR_WAITS):
        return _command(run, snap, "intent", [WireStep(action="wait")])
    run.intent_used = False  # what follows is the model's work on this page
    return None


def _counts_as_invalid(run: ActionRun, event: dict[str, Any], snap: ScreenSnapshot | None) -> bool:
    """In guide mode only a step that fails again on an unchanged screen is a fault of ours."""
    if run.mode == "action":
        return True
    if event.get("reason_code") in _USERS_DOING:
        return False
    return snap is None or signature(snap) == run.seen_signature


def _leave_the_known_way(run: ActionRun) -> None:
    """The fixed ways would ask for the same step again: the model looks for another one."""
    run.setting_off = run.notes_off = run.sum_off = run.messaging_off = run.calling_off = True
    run.recipe_plan = None


def _only_waited(run: ActionRun) -> bool:
    last = run.executed[-_GUIDE_WAITS:]
    return len(last) == _GUIDE_WAITS and all(s["action"] == "wait" for s in last)


def _restated(run: ActionRun, goal: str) -> ActionRun:
    return run if goal == run.goal else run.model_copy(update={"goal": goal, "spoken": run.goal})


_TYPING_FAILED = frozenset({"type_not_confirmed", "type_no_focus", "type_focus_not_editable",
                            "type_commit_failed", "type_set_text_failed"})


def _phone_refused(run: ActionRun, why: str) -> dict[str, Any]:
    """The phone did not do the step. A missing app ends quietly, with its name."""
    if why in ("app_not_installed", "app_store_page"):
        name = str((run.pending_steps or [{}])[0].get("label") or "")
        return _done(run, "stopped", why, run.language,
                     speech=guide_say(why, run.language, x=name))
    name = str((run.pending_steps or [{}])[0].get("label") or "") or app_said(run.goal) or ""
    if why == "open_app_failed" and name:
        return _done(run, "failed", why, run.language,
                     speech=msg("app_did_not_open", run.language).format(x=name))
    # Only the phone's own safety check is a refusal; an app that will not open is a failure.
    ended = "refused" if why.startswith("local_veto") else "failed"
    return _done(run, ended, f"phone_veto:{why}", run.language)


def _describe_work(run: ActionRun, snap: ScreenSnapshot | None) -> None:
    """For the cost report: categories and the run's random id, nothing of the request."""
    cost_ledger.bind(task_id=run.run_id, mode=run.mode, language=run.language,
                     task_category=task_category(run.goal), cost_limited=False,
                     app_category=app_category(snap.package if snap else None))


async def action_agent_node(state: SessionState) -> dict[str, Any]:
    """Entry for ACTION_START / ACTION_RESULT / ACTION_CONTROL events in action mode."""
    settings = get_settings()
    event = dict(state.action_event or {})
    run = ActionRun.model_validate(state.action_run) if state.action_run else None
    snap = ScreenSnapshot.model_validate(state.snapshot) if state.snapshot else None

    if state.event_type == "ACTION_START":
        run = _start_run(state, event)
        if snap is not None and (snap.sensitive or _private_for_sico(snap)):
            return _done(run, "refused", "veto:sensitive_screen", run.language, chip_list=[])
        _describe_work(run, snap)
        log.info("action_run_start", run_id=run.run_id, has_screen=snap is not None)
        if not run.goal:
            return _done(run, "ask_user", "empty_goal", run.language,
                         speech=msg("failed", run.language))
        if is_emergency(run.goal):  # before any model call
            return _done(run, "refused", "emergency", run.language,
                         speech=msg("emergency", run.language))
        if _refused(run.goal):
            return _refuse(run)
        if snap is None:
            return _done(run, "failed", "no_screen", run.language)
        run.signatures.append(signature(snap))
        run.last_look = look(snap)
        run.looks.append(run.last_look)
        # SEARCH normally ends the run. For a search followed by another task,
        # leave intent_kind unset and resume from the results with the full goal.
        if run.mode == "action" and (search := initial_search(run.goal)) is not None:
            return _command(run, snap, "intent", [
                WireStep(action="open_intent", intent=search, label=_intent_label("SEARCH", search))
            ])
        app = _named_app(run)
        known = rung_knows(run.goal, local_day(event), run.language) or _only_opens(run) is not None
        if (settings.sico_page_help and not known and app is None and
                run.llm_calls < settings.ai_max_model_decisions_per_task):
            suggestion = await _page_help(run, snap)
            if suggestion is not None:
                return suggestion
        if (not known
                and not (settings.ai_skip_clear_requests and says_it_plainly(run.goal, app))):
            if app is not None and app != snap.package:
                # The app opens meanwhile, so nobody waits for the model.
                run.understanding = True
                understand_meanwhile(run.run_id, understand(run.goal, run.language))
                return _command(run, snap, "intent", [_open_app(run, app)])
            run = _restated(run, await _understand_request(run.goal, run.language))
            if _refused(run.goal):
                return _refuse(run)
        return await _next_decision(run, snap, event, first=True)

    if run is None:
        return {}
    _describe_work(run, snap)
    lang = run.language

    if state.event_type == "ACTION_CONTROL":
        if event.get("run_id") != run.run_id:
            return {}
        command = event.get("command")
        if command == "STOP":
            forget(run.run_id)
            return _done(run, "stopped", "user_stop", lang)
        if command == "STEER":
            text = str(event.get("text") or "").strip()
            if text:
                run.steering = [*run.steering, text][-3:]
            return {"action_run": run.model_dump()}
        if command == "TEACH_BACK":
            steps = [
                {
                    "label": s.get("label") or s.get("action", ""),
                    "action": s.get("action", "tap"),
                    "speech_text": lint_speech_text(f"Tap {s.get('label')}")
                    if s.get("label") else "",
                    "caption_text": f"Tap {s.get('label')}" if s.get("label") else "",
                }
                for s in run.executed
                if _shows_how(s)
            ]
            return {"directive": {"type": "TEACH_BACK", "run_id": run.run_id, "steps": steps}}
        return {}

    # ACTION_RESULT
    if run.status not in ("awaiting_result", "running"):
        return {}
    if event.get("run_id") != run.run_id or event.get("command_id") != run.pending_command_id:
        log.info("action_result_ignored", reason="stale_command_id")
        return {}
    if event.get("confirm") in ("denied", "timeout"):
        return _done(run, "stopped", f"user_{event['confirm']}", lang, speech=msg("denied", lang))
    if snap is not None and (snap.sensitive or _private_for_sico(snap)):
        return _done(run, "refused", "veto:sensitive_screen", lang, chip_list=[])
    # The rungs without a model could not be tried before the request was understood.
    just_understood = run.understanding
    if run.understanding:
        run.understanding = False
        if event.get("outcome") == "REFUSED":
            forget(run.run_id)  # the app did not open: nothing is left to work out
            return _phone_refused(run, str(event.get("reason_code") or "unknown"))
        goal = await understood(run.run_id) or await understand(run.goal, lang)
        run = _restated(run, goal)
        if _refused(run.goal):
            return _refuse(run)
    first = (just_understood and run.mode == "action" and _only_opens(run) is None
             and rung_knows(run.goal, local_day(event), lang))
    outcome = event.get("outcome")
    executed = int(event.get("executed") or 0)
    if outcome == "UNKNOWN":
        return _done(run, "failed", "unknown_outcome", lang, speech=msg("unknown", lang))
    if outcome == "REFUSED":
        why = str(event.get("reason_code") or "unknown")
        if why == "open_intent_failed" and snap is not None and _opened_settings_page(run):
            return _open_main_settings(run, snap)
        if why not in _TYPING_FAILED or snap is None or run.mode == "guide":
            return _phone_refused(run, why)
        # The words did not arrive. That refuses nothing: the page is planned again, as after any
        # step without an effect, and three failures in a row still end the run.
        step_failed(run, snap)
        outcome = "INVALID"
    # DONE (possibly a partial chunk) or INVALID (stale / unknown target): record what ran.
    for step in run.pending_steps[:executed]:
        run.executed.append({
            "action": str(step.get("action")),
            "label": str(step.get("label") or "")[:60],
            "rung": str(run.pending_rung or ""),
        })
    run.step_count += executed
    failed_step = str(run.pending_steps[0].get("action")) if run.pending_steps else None
    if (outcome == "DONE" and executed == 1 and run.mode == "action"
            and run.pending_steps and run.pending_steps[0].get("action") == "type_text"
            and (search := initial_search(run.goal)) is not None
            and (draft := quoted_comment(run.goal)) is not None
            and run.pending_steps[0].get("text") == draft):
        if (snap is not None and snap.package == search["package"]
                and snap.snapshot_id != run.pending_snapshot_id
                and not snap.sensitive and not run.steering
                and any(e.visible and e.role.value == "edit_text" and e.text == draft
                        and e.id == run.pending_steps[0].get("element_id") for e in snap.elements)):
            return _done(run, "done", "draft_verified", lang, proof=snap)
        return _done(run, "failed", "draft_unverified", lang, speech=msg("unknown", lang))
    if run.mode == "guide":
        run.waited_seconds += max(0.0, time.time() - run.asked_at)
        waits = sum(step.get("action") == "wait" for step in run.pending_steps[:executed])
        run.step_count -= waits
    else:
        run.waited_seconds += float(event.get("paused_ms") or 0) / 1000.0
    if run.mode == "action" and outcome == "DONE":
        note_effect(run, snap, executed)
    if run.pending_switch and executed and executed == len(run.pending_steps):
        run.pressed_switches = [*run.pressed_switches, run.pending_switch]
    run.pending_switch = None
    run.pending_command_id = None
    run.status = "running"
    if outcome == "INVALID":
        run.invalid_streak += 1 if _counts_as_invalid(run, event, snap) else 0
        if str(event.get("reason_code") or "") == "vision_not_grounded":
            run.vision_consent = False  # vision cannot help in this run: choose a named element
        # Only for the page it was said about: any other answer may come from another page.
        run.dead_scroll = failed_step if event.get("reason_code") == "cannot_scroll" else None
        wrong_tap = event.get("reason_code") == USER_TAPPED_OTHER
        run.unshown_steps = (0 if event.get("reason_code") in _USERS_DOING
                             else run.unshown_steps + 1)
        if event.get("reason_code") == USER_STUCK and snap is not None:
            user_could_not(run, snap)
            _leave_the_known_way(run)
        if wrong_tap and match_sum(run.goal) is not None:
            # A wrong key is on the display now: begin again at "clear".
            run.executed = [s for s in run.executed if s["action"] != "tap"]
        if run.invalid_streak >= 3 or (run.mode == "guide"
                                       and run.unshown_steps >= _GUIDE_UNSHOWN):
            return _stuck(run, snap, "invalid_repeated")
    else:
        run.invalid_streak = 0
        run.unshown_steps = 0
        run.dead_scroll = None
    to_play = bool((run.intent_spec or {}).get("play"))  # the video itself is still to be opened
    if outcome == "DONE" and run.intent_kind == "SEARCH" and run.executed and not to_play:
        shown = _search_opened(run, snap)
        if shown is not None:
            return shown
    elif outcome == "DONE" and run.intent_kind in FINISHED_KINDS and run.executed and not to_play:
        # A handoff is not proof that a call was made or an email sent.
        speech = _left_to_user(run)
        if run.intent_kind in {"DIAL", "WRITE_EMAIL"}:
            return _done(run, "stopped", "user_handoff", lang, speech=speech)
        return _done(run, "done", "intent_done", lang, proof=snap, speech=speech)
    if snap is None:
        return _done(run, "failed", "no_screen", lang)
    guided = run.mode == "guide"
    if guided and run.step_count >= settings.guide_step_budget:
        return _done(run, "failed", "step_budget", lang, speech=msg("budget", lang))
    if guided and _only_waited(run):
        return _done(run, "failed", "still_loading", lang)
    if not guided and run.step_count >= settings.action_step_budget and not _bounds_itself(run):
        return _done(run, "failed", "step_budget", lang, speech=msg("budget", lang))
    spent = time.time() - run.started_at - run.waited_seconds
    if run.started_at and spent > settings.action_run_wall_clock_seconds:
        return _done(run, "failed", "wall_clock", lang, speech=msg("budget", lang))
    sig = signature(snap)
    run.seen_signature = sig
    if guided and not (executed and run.executed[-1]["action"] != "wait"):
        # The user is still finding the place, or the page is loading: not a loop.
        return await _next_decision(run, snap, event, first=False)
    if not guided and _just_waited(run, 1) and not _just_waited(run, _PATIENT_WAITS):
        return await _next_decision(run, snap, event, first=False)  # still loading: not a loop
    run.signatures = [*run.signatures, sig][-10:]
    limit = settings.action_loop_repeat_limit
    if parse_call_goal(run.goal) or parse_message_goal(run.goal):
        limit += _SEARCH_RETRIES  # searching again for another spelling stays on one screen
    run.looks = [*run.looks, look(snap)][-10:]
    if len(set(run.looks[-limit:])) == limit:
        limit = _COUNTING_LIMIT  # a counter goes up with every press ("add 5"): that is progress
    last = run.signatures[-limit:]
    if len(last) == limit and len(set(last)) == 1 and not _bounds_itself(run):
        if _backs(run) and _asks_for_address(snap):
            return _leave_the_address(run)
        return _stuck(run, snap, "loop_detected", msg("loop", lang))
    return await _next_decision(run, snap, event, first=first)
