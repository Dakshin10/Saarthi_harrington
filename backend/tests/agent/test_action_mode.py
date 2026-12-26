"""Action mode ("Do it for me") backend tests: ladder, loop discipline, veto and intents.

Every model call is a stub: no network, no key.
"""
from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from structlog.testing import capture_logs

from app.agent import action_messages
from app.agent.action_intents import (
    match_calendar,
    match_intent,
    match_timer,
    parse_date,
    parse_time,
)
from app.agent.action_prompt import routine_navigation
from app.agent.action_schemas import ActionRun
from app.agent.graph import _route_event
from app.agent.nodes import action_agent as aa
from app.agent.nodes.action_agent import action_agent_node, validate_action_decision
from app.agent.nodes.safety import safety_node
from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot
from app.agent.state import SessionState
from app.core.config import get_settings
from app.safety.policy import action_step_verdict

TODAY = date(2026, 12, 18)  # a Friday


# --- fixtures ------------------------------------------------------------------------------


def el(
    el_id: str,
    text: str | None,
    *,
    role: ElementRole = ElementRole.button,
    clickable: bool = True,
    checked: bool | None = None,
    ancestor: str | None = None,
) -> Element:
    return Element(
        id=el_id,
        role=role,
        text=text,
        clickable=clickable,
        checked=checked,
        clickable_ancestor_id=ancestor,
        visible=True,
        region=ScreenRegion.middle_center,
        bounds_norm=[0.1, 0.2, 0.9, 0.3],
    )


def screen(
    sig: str, package: str, *elements: Element, snap_id: str | None = None
) -> dict[str, Any]:
    return ScreenSnapshot(
        snapshot_id=snap_id or f"snap_{sig}",
        package=package,
        screen_signature=sig,
        elements=list(elements),
    ).model_dump()


SETTINGS_HOME = screen(
    "settings_home", "com.android.settings",
    el("e0", "Network & internet", role=ElementRole.link_or_row),
    el("e1", "Connected devices", role=ElementRole.link_or_row),
    el("e2", "Apps", role=ElementRole.link_or_row),
)
NETWORK = screen(
    "network", "com.android.settings",
    el("e0", "Internet", role=ElementRole.link_or_row),
    el("e1", "SIMs", role=ElementRole.link_or_row),
)
INTERNET_OFF = screen(
    "internet_off", "com.android.settings",
    el("e0", "Wi-Fi", role=ElementRole.text, clickable=False),
    el("e1", None, role=ElementRole.switch, checked=False),
)
INTERNET_ON = screen(
    "internet_on", "com.android.settings",
    el("e0", "Wi-Fi", role=ElementRole.text, clickable=False),
    el("e1", None, role=ElementRole.switch, checked=True),
    el("e2", "HomeNet", role=ElementRole.list_item),
)
LAUNCHER_PAGE = screen(
    "launcher_page", "com.sec.android.app.launcher",
    el("e0", None, role=ElementRole.other),
    el("e1", "Phone"),
)
CHAT = screen(
    "wa_chat", "com.whatsapp",
    el("e0", "Type a message", role=ElementRole.edit_text),
    el("e1", "Send", role=ElementRole.image_button),
    el("e2", "Voice call", role=ElementRole.image_button),
    el("e3", "Attach", role=ElementRole.image_button),
)


def new_state(**kw: Any) -> SessionState:
    state = SessionState(session_id="sess_act", install_id="inst_act", mode="action")
    state.prefs = state.prefs.model_copy(update={"language": kw.pop("language", "en"),
                                                  "visual_fallback": kw.pop("visual", False)})
    return state


async def turn(state: SessionState, event_type: str, event: dict[str, Any],
               snap: dict[str, Any] | None) -> SessionState:
    """action_agent then safety, as the graph runs them."""
    state = state.model_copy(update={
        "event_type": event_type, "action_event": event, "snapshot": snap, "directive": None,
    })
    if event_type == "ACTION_START":
        state = state.model_copy(update={"transcript": event.get("goal"), "action_run": None})
    assert _route_event(state) == "action_agent"
    state = state.model_copy(update=await action_agent_node(state))
    return state.model_copy(update=await safety_node(state))


async def start(state: SessionState, goal: str, snap: dict[str, Any], **extra: Any) -> SessionState:
    return await turn(state, "ACTION_START",
                      {"type": "action_start", "goal": goal, "local_date": TODAY.isoformat(),
                       **extra}, snap)


async def result(state: SessionState, snap: dict[str, Any] | None, *, outcome: str = "DONE",
                 executed: int | None = None, **extra: Any) -> SessionState:
    run = state.action_run or {}
    n = len(run.get("pending_steps") or []) if executed is None else executed
    return await turn(state, "ACTION_RESULT", {
        "type": "action_result", "run_id": run.get("run_id"),
        "command_id": run.get("pending_command_id"),
        "outcome": outcome, "executed": n, **extra,
    }, snap)


@pytest.fixture
def no_model(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def boom(prompt: str, **kwargs: Any) -> dict[str, Any]:
        calls.append(prompt)
        raise AssertionError("the model must not be called on this path")

    monkeypatch.setattr(aa, "call_action_model", boom)
    return calls


# A One UI launcher exposes every page at once, "Settings" included (Galaxy S24 FE, Android 17).
LAUNCHER = screen(
    "launcher", "com.sec.android.app.launcher",
    el("e0", "Phone", role=ElementRole.list_item),
    el("e1", "Settings", role=ElementRole.list_item),
)


async def test_recipe_opens_its_app_instead_of_tapping_a_launcher_label(
    no_model: list[str],
) -> None:
    state = await start(new_state(), "Turn on Wi-Fi", LAUNCHER)
    steps = state.directive["steps"]
    assert [s["action"] for s in steps] == ["open_app"]
    assert steps[0]["package"] == "com.android.settings"
    assert no_model == []


async def test_recipe_opens_its_app_again_when_the_first_open_did_not_run(
    no_model: list[str],
) -> None:
    state = await start(new_state(), "Turn on Wi-Fi", LAUNCHER)
    state = await result(state, LAUNCHER, outcome="INVALID", executed=0)
    assert [s["action"] for s in state.directive["steps"]] == ["open_app"]
    assert no_model == []


def scripted(monkeypatch: pytest.MonkeyPatch, *replies: dict[str, Any] | None) -> list[str]:
    prompts: list[str] = []
    queue = list(replies)

    async def fake(prompt: str, **kwargs: Any) -> dict[str, Any] | None:
        prompts.append(prompt)
        return queue.pop(0) if queue else {"action": "done", "reason": "end"}

    monkeypatch.setattr(aa, "call_action_model", fake)
    return prompts


async def test_search_skips_rewrite_and_waits_locally_for_new_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def unexpected(*args: Any) -> str:
        raise AssertionError("explicit search needs no rewrite")

    monkeypatch.setattr(aa, "understand", unexpected)
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e0"})
    goal = "Search for blue birds on Spotify"
    st = await start(new_state(), goal, LAUNCHER)
    pkg = "com.spotify.music"
    assert st.action_run["pending_steps"][0]["package"] == pkg
    st = await result(st, screen("loading", pkg))
    assert st.action_run["pending_steps"][0]["action"] == "wait"
    assert not prompts
    await result(st, screen("ready", pkg, el("e0", "Search")))
    assert len(prompts) == 1 and goal in prompts[0]


async def test_no_outer_retry_without_a_decision(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, None)
    st = await start(new_state(), "open attach", CHAT)
    assert len(prompts) == 1
    assert (st.directive or {})["outcome"] == "failed"


async def test_multi_step_search_preserves_goal_and_escalates_invalid_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def unexpected(*args: Any) -> str:
        raise AssertionError("no rewrite before direct search")

    calls: list[bool] = []

    async def choose(prompt: str, *, navigation: bool = False) -> dict[str, Any]:
        assert goal in prompt
        calls.append(navigation)
        return {"action": "tap", "element_id": "missing" if navigation else "e1"}

    monkeypatch.setattr(get_settings(), "ai_routing_policy", "routine")
    monkeypatch.setattr(aa, "understand", unexpected)
    monkeypatch.setattr(aa, "call_action_model", choose)
    goal = ("Open YouTube and search for Interstellar trailer and open "
            "the comments section and type 'Amazing trailer!'")
    st = await start(new_state(), goal, LAUNCHER)
    step = (st.directive or {})["steps"][0]
    assert step["intent"] == {"kind": "SEARCH", "package": "com.google.android.youtube",
                              "query": "Interstellar trailer"}
    assert not calls
    st = await result(st, screen("results", "com.google.android.youtube",
                                 el("e1", "Interstellar trailer")))
    assert calls == [True, False]
    assert (st.directive or {})["steps"][0]["element_id"] == "e1"


@pytest.mark.parametrize(("observed", "reason"), [
    ("Amazing trailer!", "draft_verified"),
    ("Amazing", "draft_unverified"),
])
async def test_comment_draft_stops_without_post_or_verification_call(
    monkeypatch: pytest.MonkeyPatch, observed: str, reason: str,
) -> None:
    goal = ("Open YouTube and search for Interstellar trailer and open "
            "the comments section and type 'Amazing trailer!'")
    pkg = "com.google.android.youtube"
    prompts = scripted(monkeypatch, {
        "action": "type_text", "element_id": "e1", "text": "Amazing trailer!",
        "then": [{"action": "tap", "element_id": "e2"}],
    })
    st = await start(new_state(), goal, LAUNCHER)
    st = await result(st, screen("editor", pkg, el("e1", "Add a comment",
                                                role=ElementRole.edit_text), el("e2", "Post")))
    assert [s["action"] for s in (st.directive or {})["steps"]] == ["type_text"]
    st = await result(st, screen("after", pkg, el("e1", observed, role=ElementRole.edit_text)))
    assert (st.directive or {})["reason_code"] == reason
    assert len(prompts) == 1


async def test_search_launch_failure_never_completes(no_model: list[str]) -> None:
    goal = "Open YouTube and search for Interstellar trailer and play the video"
    st = await start(new_state(), goal, LAUNCHER)
    st = await result(st, LAUNCHER, outcome="REFUSED", executed=0,
                      reason_code="open_intent_failed")
    assert (st.directive or {})["outcome"] == "failed"


def test_sensitive_or_corrected_navigation_stays_on_main_model() -> None:
    run = ActionRun(run_id="r", goal="Open the trailer", started_at=1)
    snap = ScreenSnapshot.model_validate(LAUNCHER)
    assert routine_navigation(run, snap)
    assert not routine_navigation(run, snap.model_copy(update={"sensitive": True}))
    assert not routine_navigation(run.model_copy(update={"mode": "guide"}), snap)
    assert not routine_navigation(run.model_copy(update={"steering": ["another"]}), snap)
    assert not routine_navigation(run.model_copy(update={"goal": "Open and pay"}), snap)


# --- date and time parsing -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Mother's birthday on 14 March", date(2027, 3, 14)),  # past this year -> next year
        ("on March 14th", date(2027, 3, 14)),
        ("on 20 December", date(2026, 12, 20)),
        ("tomorrow", date(2026, 12, 19)),
        ("day after tomorrow", date(2026, 12, 20)),
        ("நாளை", date(2026, 12, 19)),
        ("naalai marunaal", date(2026, 12, 20)),
        ("आज", date(2026, 12, 18)),
        ("next monday", date(2026, 12, 21)),
        ("friday", date(2026, 12, 25)),  # said on a Friday: the next one
        ("on 5/1", date(2027, 1, 5)),  # day/month
        ("14 मार्च", date(2027, 3, 14)),
        ("14 மார்ச்", date(2027, 3, 14)),
        ("आने वाला कल", date(2026, 12, 19)),
    ],
)
def test_parse_date_relative_and_absolute(text: str, expected: date) -> None:
    res = parse_date(text, TODAY)
    assert res.value == expected
    assert not res.ambiguous


@pytest.mark.parametrize("text", ["कल 9 बजे", "kal doctor", "परसों", "on 31 February"])
def test_parse_date_ambiguous_or_invalid_asks(text: str) -> None:
    res = parse_date(text, TODAY)
    assert res.value is None and res.ambiguous


@pytest.mark.parametrize(
    ("text", "hm"),
    [("9 am", (9, 0)), ("5:30 pm", (17, 30)), ("12 am", (0, 0)), ("at 18:45", (18, 45)),
     ("subah 9 baje", (9, 0)), ("शाम 7 बजे", (19, 0)), ("காலை 9 மணிக்கு", (9, 0)),
     ("maalai 6 mani", (18, 0))],
)
def test_parse_time(text: str, hm: tuple[int, int]) -> None:
    res = parse_time(text)
    assert (res.hour, res.minute) == hm and not res.ambiguous


def test_parse_time_without_part_of_day_is_ambiguous() -> None:
    assert parse_time("9 baje").ambiguous
    assert parse_time("at 9").ambiguous
    assert parse_time("no time here").hour is None


# --- intent builders -----------------------------------------------------------------------


def test_calendar_intent_spec_for_birthday() -> None:
    m = match_calendar("Add Mother's birthday on 14 March at 9 am", TODAY)
    assert m is not None and m.question is None
    assert m.spec == {
        "kind": "OPEN_CALENDAR_EVENT", "title": "Mother's birthday", "date": "2027-03-14",
        "all_day": False, "time": "09:00", "duration_minutes": 60,
    }


def test_calendar_intent_all_day_and_tamil() -> None:
    m = match_calendar("add dentist on 14 March", TODAY)
    assert m is not None and m.spec["all_day"] is True and m.spec["title"] == "Dentist"
    ta = match_calendar("நாளை காலை 9 மணிக்கு டாக்டர் சந்திப்பு", TODAY, "ta")
    assert ta is not None and ta.spec["date"] == "2026-12-19" and ta.spec["time"] == "09:00"


def test_calendar_intent_asks_in_users_language_and_answer_resolves() -> None:
    m = match_calendar("kal 9 baje doctor appointment", TODAY, "hi")
    assert m is not None and m.question == "कौन सा दिन रखूँ?"
    follow = match_calendar(f"kal 9 baje doctor appointment {m.options[0]}", TODAY, "hi")
    assert follow is not None and follow.question == "सुबह या शाम?"
    final = match_calendar(f"kal 9 baje doctor appointment {m.options[0]} {follow.options[0]}",
                           TODAY, "hi")
    assert final is not None and final.spec["date"] == "2026-12-19"
    assert final.spec["time"] == "09:00"
    assert "kal" not in final.spec["title"].lower()


def test_timer_intent_and_non_matches() -> None:
    assert match_timer("set a timer for 10 minutes") is not None
    assert match_timer("set a timer for 10 minutes").spec == {"kind": "SET_TIMER",  # type: ignore[union-attr]
                                                              "seconds": 600}
    assert match_timer("5 मिनट का टाइमर लगाओ").spec["seconds"] == 300  # type: ignore[union-attr]
    asked = match_timer("set a timer", "ta")
    assert asked is not None and asked.question and asked.options[0] == "5 நிமிடம்"
    assert match_intent("turn on wifi", TODAY) is None
    assert match_intent("send good morning on whatsapp", TODAY) is None


# --- rung 1: intent ------------------------------------------------------------------------


async def test_calendar_goal_uses_intent_rung_then_confirms_save(no_model: list[str]) -> None:
    home = screen("launcher", "com.android.launcher", el("e0", "Phone"), el("e1", "Calendar"))
    st = await start(new_state(), "Add Mother's birthday on 14 March at 9 am", home)
    d = st.directive or {}
    assert d["type"] == "ACT_STEP" and d["rung"] == "intent"
    assert d["steps"][0]["action"] == "open_intent"
    assert d["steps"][0]["intent"]["date"] == "2027-03-14"

    editor = screen("cal_edit", "com.google.android.calendar",
                    el("e0", "Mother's birthday", role=ElementRole.edit_text),
                    el("e1", "Save"), el("e2", "Cancel"))
    st = await result(st, editor)
    d = st.directive or {}
    # Saving is irreversible enough to ask: the run stops at the confirm card.
    assert d["type"] == "CONFIRM_ACTION" and d["requires_confirm"] is True
    assert d["steps"] == [d["steps"][0]] and d["steps"][0]["element_id"] == "e1"

    # The user says no: the run stops, nothing saved.
    st = await result(st, editor, outcome="REFUSED", executed=0, confirm="denied")
    assert st.directive is not None and st.directive["type"] == "ACTION_DONE"
    assert st.directive["outcome"] == "stopped"
    assert (st.action_run or {})["llm_calls"] == 0
    assert no_model == []


async def test_ambiguous_intent_asks_instead_of_guessing(no_model: list[str]) -> None:
    st = await start(new_state(language="hi"), "kal 9 baje doctor appointment",
                     screen("l", "com.android.launcher", el("e0", "Phone")))
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["outcome"] == "ask_user"
    assert d["speech_text"] == "कौन सा दिन रखूँ?" and len(d["chips"]) == 2


# --- rung 2: recipe (zero LLM) -------------------------------------------------------------


async def test_wifi_recipe_runs_with_zero_model_calls(no_model: list[str]) -> None:
    launcher = screen("launcher", "com.android.launcher", el("e0", "Phone"), el("e1", "Camera"))
    st = await start(new_state(), "turn on wifi", launcher)
    d = st.directive or {}
    assert d["rung"] == "recipe" and d["steps"][0] == {
        **d["steps"][0], "action": "open_app", "package": "com.android.settings"}

    st = await result(st, SETTINGS_HOME)
    assert (st.directive or {})["steps"][0]["label"] == "Network & internet"
    st = await result(st, NETWORK)
    assert (st.directive or {})["steps"][0]["label"] == "Internet"
    st = await result(st, INTERNET_OFF)
    step = (st.directive or {})["steps"][0]
    assert step["action"] == "tap" and step["element_id"] == "e1"  # the switch, not the label
    st = await result(st, INTERNET_ON)
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["outcome"] == "done"
    assert d["reason_code"] == "recipe_complete" and d["teach_back_available"] is False
    run = st.action_run or {}
    assert run["llm_calls"] == 0 and run["rungs"] == {"recipe": 4}
    assert no_model == []


async def test_recipe_already_satisfied_is_done_without_tapping(no_model: list[str]) -> None:
    st = await start(new_state(), "turn on wifi", INTERNET_ON)
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["reason_code"] == "already_satisfied"


async def test_recipe_miss_falls_through_to_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e0", "reason": "r"})
    st = await start(new_state(), "turn on wifi", SETTINGS_HOME)
    odd = screen("odd", "com.android.settings", el("e0", "Search settings"))
    st = await result(st, odd)
    assert (st.directive or {})["rung"] == "tree" and len(prompts) == 1


# --- rung 3: tree --------------------------------------------------------------------------


async def test_tree_rung_chunk_and_confirm_before_send(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {
        "action": "type_text", "element_id": "e0", "text": "good morning", "reason": "type",
        "then": [{"action": "tap", "element_id": "e1", "risk": "medium"}],
    })
    st = await start(new_state(), "wish Ravi good morning on WhatsApp", CHAT)
    d = st.directive or {}
    # Typing is allowed; Send needs a yes, so the chunk is cut before it.
    assert d["type"] == "ACT_STEP" and [s["action"] for s in d["steps"]] == ["type_text"]
    assert (st.action_run or {})["pending_steps"] == d["steps"]


async def test_send_alone_becomes_confirm_action(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e1", "reason": "send"})
    st = await start(new_state(language="ta"), "send good morning to Ravi", CHAT)
    d = st.directive or {}
    assert d["type"] == "CONFIRM_ACTION" and d["reason"] == "irreversible_label"
    assert d["speech_text"] == "“Send” அழுத்தட்டுமா?"  # no name or message is readable here


async def test_call_button_is_never_pressed(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e2", "reason": "call"})
    st = await start(new_state(), "call Ravi on whatsapp", CHAT)
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["reason_code"] == "veto:call_button"
    assert "call button yourself" in d["speech_text"]


async def test_coordinates_rejected_then_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch,
                       {"action": "tap", "x": 100, "y": 200, "reason": "r"},
                       {"action": "tap", "element_id": "e1", "bounds": [1, 2, 3, 4], "reason": "r"})
    st = await start(new_state(), "open attach", CHAT)
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["reason_code"] == "model_invalid"
    assert "coordinates are forbidden" in prompts[1]


def test_validate_rejects_coordinates_inside_then_and_unknown_ids() -> None:
    snap = ScreenSnapshot.model_validate(CHAT)
    _, _, err = validate_action_decision(
        {"action": "tap", "element_id": "e3", "reason": "r",
         "then": [{"action": "tap", "x": 1, "y": 2}]}, snap, vision_ok=False)
    assert err == "coordinates are forbidden in then"
    _, _, err = validate_action_decision({"action": "tap", "element_id": "e9", "reason": "r"},
                                         snap, vision_ok=False)
    assert err is not None and "does not exist" in err
    _, _, err = validate_action_decision(
        {"action": "type_text", "element_id": "e1", "text": "hi", "reason": "r"}, snap,
        vision_ok=False)
    assert err is not None and "not a text field" in err


def test_validate_keeps_valid_prefix_of_chunk() -> None:
    snap = ScreenSnapshot.model_validate(CHAT)
    dec, steps, err = validate_action_decision(
        {"action": "tap", "element_id": "e3", "reason": "r",
         "then": [{"action": "scroll_down"}, {"action": "tap", "element_id": "e42"}]},
        snap, vision_ok=False)
    assert err is None and dec is not None
    assert [s.action for s in steps] == ["tap", "scroll_down"]


def test_clickable_ancestor_substitution() -> None:
    snap = ScreenSnapshot.model_validate(screen(
        "rows", "com.android.settings",
        el("e0", "Display", role=ElementRole.text, clickable=False, ancestor="e1"),
        el("e1", None, role=ElementRole.link_or_row)))
    _, steps, err = validate_action_decision({"action": "tap", "element_id": "e0", "reason": "r"},
                                             snap, vision_ok=False)
    assert err is None and steps[0].element_id == "e1" and steps[0].label == "Display"


# --- rung 4: vision ------------------------------------------------------------------------


SPARSE = screen("game", "com.example.game", el("e0", None, role=ElementRole.unlabeled))


@pytest.fixture
def cloud_vision(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "vision_cloud_enabled", True)


async def test_vision_costs_no_step_while_the_server_has_it_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "vision_cloud_enabled", False)
    prompts = scripted(monkeypatch, {"action": "back", "say": "Going back"})
    await start(new_state(visual=True), "press play", SPARSE, vision_consent=True)
    assert "Vision available: False" in prompts[0]


@pytest.mark.usefixtures("cloud_vision")
async def test_vision_rung_only_with_consent_and_sparse_tree(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reply = {"action": "tap", "target_description": "the big green play button", "reason": "r"}
    scripted(monkeypatch, reply)
    st = await start(new_state(visual=True), "press play", SPARSE, vision_consent=True)
    d = st.directive or {}
    assert d["rung"] == "vision" and d["steps"][0]["action"] == "vision_tap"
    assert "element_id" not in d["steps"][0] or d["steps"][0]["element_id"] is None

    scripted(monkeypatch, reply, reply)
    st = await start(new_state(visual=True), "press play", SPARSE, vision_consent=False)
    assert (st.directive or {})["reason_code"] == "target_not_found"


@pytest.mark.usefixtures("cloud_vision")
async def test_vision_may_look_at_a_screen_with_a_nameless_button(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shown = [el(f"e{i}", name) for i, name in enumerate(("Home", "Search", "Library", "Shorts"))]
    reply = {"action": "tap", "target_description": "the play icon", "reason": "r"}
    scripted(monkeypatch, reply)
    nameless = screen("player", "com.example.player", *shown, el("e9", None))
    st = await start(new_state(visual=True), "press play", nameless, vision_consent=True)
    assert (st.directive or {})["rung"] == "vision"

    scripted(monkeypatch, reply, reply)
    named = screen("player2", "com.example.player", *shown)
    st = await start(new_state(visual=True), "press play", named, vision_consent=True)
    assert (st.directive or {})["reason_code"] == "target_not_found"


@pytest.mark.usefixtures("cloud_vision")
async def test_vision_that_found_nothing_is_not_asked_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reply = {"action": "tap", "target_description": "the play icon", "reason": "r"}
    scripted(monkeypatch, reply)
    st = await start(new_state(visual=True), "press play", SPARSE, vision_consent=True)
    run = st.action_run or {}
    scripted(monkeypatch, {"action": "back", "say": "Going back"})
    st = st.model_copy(update={
        "event_type": "ACTION_RESULT", "snapshot": SPARSE,
        "action_event": {"run_id": run["run_id"], "command_id": run["pending_command_id"],
                         "outcome": "INVALID", "executed": 0,
                         "reason_code": "vision_not_grounded"}})
    out = await action_agent_node(st)
    assert out["action_run"]["vision_consent"] is False
    assert out["action_run"]["pending_steps"][0]["action"] == "back"


# --- loop discipline -----------------------------------------------------------------------


async def test_named_app_is_opened_first_without_a_model_call(no_model: list[str]) -> None:
    # On the phone the launcher listed no WhatsApp icon and the model tapped a widget instead.
    st = await start(new_state(), "Open WhatsApp and show my chats", LAUNCHER_PAGE)
    step = (st.directive or {})["steps"][0]
    assert (step["action"], step["package"]) == ("open_app", "com.whatsapp")
    assert no_model == []


@pytest.mark.parametrize("goal", [
    "Uninstall WhatsApp", "Turn off WhatsApp notifications", "Open the phone",
    "Send a mail to Ravi",
])
def test_named_app_is_not_opened_for_other_goals(goal: str) -> None:
    assert aa.named_app_for(goal) is None


async def test_named_app_already_open_goes_straight_to_the_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e3", "say": "ok"})
    st = await start(new_state(), "Open WhatsApp and show my chats", CHAT)
    assert (st.directive or {})["steps"][0]["action"] == "tap"


async def test_app_that_cannot_open_is_a_failure_not_a_refusal(no_model: list[str]) -> None:
    st = await start(new_state(), "Open WhatsApp", LAUNCHER_PAGE)
    st = await result(st, LAUNCHER_PAGE, outcome="REFUSED", executed=0,
                      reason_code="open_app_failed")
    assert (st.directive or {})["outcome"] == "failed"


def test_tap_on_an_unlabelled_target_is_rejected() -> None:
    snap = ScreenSnapshot.model_validate(LAUNCHER_PAGE)
    _, steps, err = validate_action_decision(
        {"action": "tap", "element_id": "e0", "say": "Opening WhatsApp"}, snap, vision_ok=False)
    assert steps == [] and err is not None and "no label" in err


async def test_stale_command_id_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e3", "reason": "r"})
    st = await start(new_state(), "open attach", CHAT)
    run_id = (st.action_run or {})["run_id"]
    before = st.action_run
    st = await turn(st, "ACTION_RESULT", {"type": "action_result", "run_id": run_id,
                                          "command_id": f"{run_id}.c0", "outcome": "DONE",
                                          "executed": 1}, CHAT)
    assert st.directive is None and st.action_run == before


async def test_unknown_outcome_stops_the_run(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e3", "reason": "r"})
    st = await start(new_state(), "open attach", CHAT)
    st = await result(st, CHAT, outcome="UNKNOWN", executed=0)
    d = st.directive or {}
    assert d["outcome"] == "failed" and d["reason_code"] == "unknown_outcome"


async def test_phone_veto_is_respected(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e3", "reason": "r"})
    st = await start(new_state(), "open attach", CHAT)
    st = await result(st, CHAT, outcome="REFUSED", executed=0, reason_code="secure_field")
    assert (st.directive or {})["reason_code"] == "phone_veto:secure_field"


async def test_loop_detection_on_same_screen(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e3", "reason": "r"}] * 5)
    st = await start(new_state(), "open attach", CHAT)
    st = await result(st, CHAT)
    assert (st.directive or {})["type"] == "ACT_STEP"
    st = await result(st, CHAT)
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["reason_code"] == "loop_detected"


async def test_step_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "scroll_down", "reason": "r"}] * 20)
    st = await start(new_state(), "find something", screen("p0", "com.example", el("e0", "A")))
    for i in range(1, 30):
        st = await result(st, screen(f"p{i}", "com.example", el("e0", f"A{i}")))
        if (st.directive or {}).get("type") == "ACTION_DONE":
            break
    d = st.directive or {}
    assert d["reason_code"] == "step_budget" and (st.action_run or {})["step_count"] == 12


async def test_invalid_streak_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e0", "reason": "r"}] * 5)
    st = await start(new_state(), "open a", screen("q0", "com.example", el("e0", "A")))
    for i in range(1, 4):
        st = await result(st, screen(f"q{i}", "com.example", el("e0", f"A{i}")),
                          outcome="INVALID", executed=0)
    assert (st.directive or {})["reason_code"] == "invalid_repeated"


async def test_stop_steer_and_teach_back(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = scripted(monkeypatch, {"action": "tap", "element_id": "e3", "reason": "r"},
                       {"action": "tap", "element_id": "e0", "reason": "r"})
    st = await start(new_state(), "open attach", CHAT)
    run_id = (st.action_run or {})["run_id"]
    st = await turn(st, "ACTION_CONTROL", {"type": "action_control", "run_id": run_id,
                                           "command": "STEER", "text": "use the paperclip"}, None)
    assert (st.action_run or {})["steering"] == ["use the paperclip"]
    st = await result(st, CHAT)
    assert "use the paperclip" in prompts[-1]
    st = await turn(st, "ACTION_CONTROL", {"type": "action_control", "run_id": run_id,
                                           "command": "STOP"}, None)
    d = st.directive or {}
    assert d["outcome"] == "stopped" and d["speech_text"] == "Stopped."
    st = await turn(st, "ACTION_CONTROL", {"type": "action_control", "run_id": run_id,
                                           "command": "TEACH_BACK"}, None)
    tb = st.directive or {}
    assert tb["type"] == "TEACH_BACK" and tb["steps"][0]["label"] == "Attach"


@pytest.mark.parametrize("lang", ["en", "ta", "ta_mixed", "hi", "kn", "te", "ml"])
async def test_stop_speaks_in_users_language(lang: str, monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e3", "reason": "r"})
    st = await start(new_state(language=lang), "open attach", CHAT, language=lang)
    run_id = (st.action_run or {})["run_id"]
    st = await turn(st, "ACTION_CONTROL", {"type": "action_control", "run_id": run_id,
                                           "command": "STOP"}, None)
    assert (st.directive or {})["speech_text"] == action_messages._MSG["stopped"][lang]


# --- safety --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kwargs", "verdict"),
    [
        ({"action": "tap", "label": "Pay now", "role": "button", "package": "com.x"}, "refuse"),
        ({"action": "tap", "label": "OK", "role": "button", "package": "com.phonepe.app"},
         "refuse"),
        ({"action": "open_app", "label": None, "role": None, "package": "net.one97.paytm"},
         "refuse"),
        ({"action": "type_text", "label": "Enter OTP", "role": "edit_text", "package": "com.x",
          "typed_text": "1234"}, "refuse"),
        ({"action": "type_text", "label": "Password", "role": "edit_text", "package": "com.x",
          "typed_text": "x"}, "refuse"),
        ({"action": "tap", "label": "Delete chat", "role": "button", "package": "com.whatsapp"},
         "refuse"),
        ({"action": "tap", "label": "Uninstall", "role": "button",
          "package": "com.android.vending"},
         "confirm"),
        ({"action": "tap", "label": "Screen lock", "role": "link_or_row",
          "package": "com.android.settings"}, "confirm"),
        ({"action": "tap", "label": "Display", "role": "link_or_row",
          "package": "com.android.settings", "model_risk": "high"}, "confirm"),
        ({"action": "tap", "label": "Display", "role": "link_or_row",
          "package": "com.android.settings"}, "allow"),
        ({"action": "back", "label": None, "role": None, "package": "com.x",
          "screen_sensitive": True}, "refuse"),
    ],
)
def test_action_step_verdict(kwargs: dict[str, Any], verdict: str) -> None:
    assert action_step_verdict(**kwargs)[0] == verdict


async def test_emergency_goal_is_refused_with_112(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "tap", "element_id": "e3", "reason": "r"})
    st = await start(new_state(language="hi"), "heart attack help ambulance", CHAT)
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and "112" in d["speech_text"]


async def test_refused_intent_never_starts() -> None:
    st = await start(new_state(), "send money to my son on PhonePe", CHAT)
    assert (st.directive or {})["outcome"] == "refused"


# --- routing and logging -------------------------------------------------------------------


def test_guide_sessions_never_route_to_action_agent() -> None:
    guide = SessionState(session_id="s", install_id="i", event_type="ACTION_START")
    assert _route_event(guide) != "action_agent"
    utter = SessionState(session_id="s", install_id="i", event_type="UTTERANCE", mode="action")
    assert _route_event(utter) != "action_agent"


async def test_logs_carry_no_goal_or_typed_text(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted(monkeypatch, {"action": "type_text", "element_id": "e0",
                           "text": "secret words here", "reason": "r"})
    with capture_logs() as logs:
        st = await start(new_state(), "send secret words here to Ravi", CHAT)
        await turn(st, "ACTION_CONTROL", {"type": "action_control",
                                          "run_id": (st.action_run or {})["run_id"],
                                          "command": "STOP"}, None)
    blob = repr(logs)
    assert "secret words" not in blob and "Ravi" not in blob
    assert any(e.get("event") == "action_run_end" for e in logs)
    run = ActionRun.model_validate(st.action_run)
    assert all("text" not in s for s in run.executed)


async def test_timer_intent_finishes_after_it_opens(no_model: list[str]) -> None:
    st = await start(new_state(language="hi"), "10 मिनट का टाइमर लगाओ",
                     screen("l", "com.android.launcher", el("e0", "Clock")))
    d = st.directive or {}
    assert d["rung"] == "intent" and d["steps"][0]["intent"] == {"kind": "SET_TIMER",
                                                                   "seconds": 600}
    st = await result(st, screen("timer", "com.google.android.deskclock", el("e0", "Pause")))
    d = st.directive or {}
    assert d["type"] == "ACTION_DONE" and d["reason_code"] == "intent_done"


def _row(el_id: str, text: str | None, role: ElementRole, row: int, *,
         checked: bool | None = None) -> Element:
    x0, x1 = (0.8, 0.95) if role == ElementRole.switch else (0.05, 0.75)
    return Element(id=el_id, role=role, text=text, clickable=role == ElementRole.switch,
                   checked=checked, visible=True, region=ScreenRegion.middle_center,
                   bounds_norm=[x0, 0.1 + 0.08 * row, x1, 0.16 + 0.08 * row])


async def test_recipe_toggle_pairs_switch_on_the_labels_row(no_model: list[str]) -> None:
    conn = ScreenSnapshot(snapshot_id="c", package="com.android.settings",
                          screen_signature="conn", elements=[
                              _row("e0", "Bluetooth", ElementRole.text, 0),
                              _row("e1", None, ElementRole.switch, 0, checked=False),
                              _row("e2", "Wi-Fi", ElementRole.text, 1),
                              _row("e3", None, ElementRole.switch, 1, checked=False),
                          ]).model_dump()
    st = await start(new_state(), "turn on wifi", conn)
    step = (st.directive or {})["steps"][0]
    assert step["element_id"] == "e3"  # the Wi-Fi row's switch, not Bluetooth's


# --- wording: step sentences and confirm questions --------------------------------------------


def _bar(el_id: str, text: str | None, desc: str | None = None) -> Element:
    return Element(id=el_id, role=ElementRole.text, text=text, desc=desc, clickable=True,
                   visible=True, region=ScreenRegion.top_center, bounds_norm=[0.1, 0.04, 0.8, 0.09])


CHAT_READY = screen(
    "wa_chat_ready", "com.whatsapp",
    _bar("e0", None, "Back"),
    _bar("e1", "Send to…"),
    el("e2", "Ravi", role=ElementRole.text).model_copy(
        update={"bounds_norm": [0.1, 0.9, 0.5, 0.97]}),
    el("e3", "Good morning", role=ElementRole.edit_text).model_copy(
        update={"bounds_norm": [0.1, 0.9, 0.8, 0.95]}),
    el("e4", "Send", role=ElementRole.image_button),
)


async def test_send_question_names_the_message_the_person_and_the_app(
    no_model: list[str],
) -> None:
    st = await start(new_state(), "Send good morning to Ravi on WhatsApp", LAUNCHER_PAGE)
    assert (st.directive or {})["steps"][0]["intent"]["kind"] == "SEND_TEXT"
    st = await result(st, CHAT_READY)
    d = st.directive or {}
    assert d["type"] == "CONFIRM_ACTION"
    assert d["speech_text"] == "Send “Good morning” to Ravi on WhatsApp?"
    chat = screen("wa_chat", "com.whatsapp", _bar("e0", "Ravi"),
                  el("e1", "Message", role=ElementRole.edit_text))
    for after, expected in ((chat, ("done", "message_sent")),
                            (CHAT_READY, ("failed", "send_not_confirmed"))):
        d = (await result(st, after, confirm="approved")).directive or {}
        assert (d["outcome"], d["reason_code"]) == expected


async def test_save_question_names_the_event_and_day(no_model: list[str]) -> None:
    editor = screen("cal", "com.samsung.android.calendar", el("e0", "Save"))
    st = await start(new_state(), "Add Mother's birthday on 14 March at 9 am", LAUNCHER_PAGE)
    assert (st.directive or {})["speech_text"] == "Opening your calendar."
    st = await result(st, LAUNCHER_PAGE)  # the editor is still opening: look again, no model call
    assert (st.directive or {})["steps"][0]["action"] == "wait"
    st = await result(st, editor)
    d = st.directive or {}
    assert d["type"] == "CONFIRM_ACTION"
    assert d["speech_text"] == "Save “Mother's birthday” on 14 March 2027, 9 am?"
    assert no_model == []


async def test_saved_is_only_said_when_the_editor_has_closed(no_model: list[str]) -> None:
    goal = "Add Mother's birthday on 14 March at 9 am"
    # Samsung: the word is inside an unlabelled button. The step must carry the word, because an
    # unlabelled button can only be found again by its position.
    word = el("e2", "Save").model_copy(update={"clickable": False, "clickable_ancestor_id": "e1"})
    editor = screen("cal", "com.samsung.android.calendar", el("e1", None), word)
    st = await result(await start(new_state(), goal, LAUNCHER_PAGE), editor)
    step = (st.directive or {})["steps"][0]
    assert (step["element_id"], step["label"]) == ("e2", "Save")
    discard = screen("cal_q", "com.samsung.android.calendar",
                     el("e0", "Cancel"), el("e1", "Discard"), el("e2", "Save"))
    month = screen("cal_m", "com.samsung.android.calendar", el("e0", "March"))
    for after, expected in ((discard, ("failed", "save_not_confirmed")),
                            (month, ("done", "intent_saved"))):
        d = (await result(st, after, confirm="approved")).directive or {}
        assert (d["outcome"], d["reason_code"]) == expected


async def test_steps_without_a_model_are_described_in_the_users_language(
    no_model: list[str],
) -> None:
    st = await start(new_state(language="hi"), "turn on wifi", LAUNCHER_PAGE)
    assert (st.directive or {})["speech_text"] == "सेटिंग्स खोल रहा हूँ।"


async def test_waiting_for_the_users_answer_is_not_run_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [10_000.0]
    monkeypatch.setattr(aa.time, "time", lambda: now[0])
    scripted(monkeypatch, *[{"action": "tap", "element_id": "e3"}] * 3)
    state = await start(new_state(), "do a strange thing", CHAT)
    now[0] += 280
    state = await result(state, CHAT, paused_ms=90_000)
    assert state.directive["type"] == "ACT_STEP", "90 of the 280 seconds were the user's"
    now[0] += 280
    state = await result(state, CHAT)
    assert state.directive["reason_code"] == "wall_clock"
