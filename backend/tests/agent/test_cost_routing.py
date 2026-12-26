"""Cheaper decisions keep every rule: routing, short prompts, plans without a model, reuse."""
from __future__ import annotations

import asyncio
from typing import Any

import pytest

from app.agent import decision_cache
from app.agent.action_lookups import quoted_comment
from app.agent.action_prompt import SYSTEM_PREFIX, build_prompt
from app.agent.action_schemas import (
    ACTION_DECISION_SCHEMA,
    COMPACT_DECISION_SCHEMA,
    ActionDecision,
    ActionRun,
)
from app.agent.action_understanding import says_it_plainly
from app.agent.element_resolver import resolve, resolve_field
from app.agent.nodes import action_agent as aa
from app.agent.prompts.action_rules import CORE, system_for
from app.agent.prompts.sanitization import UNTRUSTED_DATA_RULE
from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot
from app.agent.task_plan import next_from_plan, plan_for
from app.core.config import Settings, get_settings
from app.llm import cost_ledger
from app.llm.model_router import app_category, route_action, task_category

LITE = "gemini-3.1-flash-lite"
YT = "com.google.android.youtube"
GOAL = ("Open YouTube and search for Interstellar trailer, open the first video, open the comments "
        "and type 'Amazing!' in the comment box")
AFTER_VIDEO = [{"action": "open_intent", "label": "YouTube", "rung": "intent"},
               {"action": "tap", "label": "Interstellar trailer", "rung": "tree"}]


def item(i: int, text: str | None, role: ElementRole = ElementRole.button, **over: Any) -> Element:
    return Element(**{
        "id": f"e{i}", "role": role, "text": text, "clickable": role != ElementRole.text,
        "visible": True, "region": ScreenRegion.middle_center,
        "bounds_norm": [0.1, 0.1 + i / 20, 0.9, 0.14 + i / 20], **over})


def page(*items: Element, package: str = YT, **over: Any) -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id="s", package=package, elements=list(items), **over)


def a_run(goal: str = GOAL, **over: Any) -> ActionRun:
    return ActionRun(**{"run_id": "r", "goal": goal, "started_at": 1.0, **over})


@pytest.fixture
def wide(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_routing_policy", "wide")
    monkeypatch.setattr(get_settings(), "action_step_model", "")


# --- Which model --------------------------------------------------------------------------------


def test_a_harmless_first_decision_is_cheap_in_every_language(wide: None) -> None:
    snap = page(item(0, "Eye care"), package="org.example.health")
    for goal, language in (("Open the article on eye care", "en"), ("கண் பராமரிப்பு திற", "ta"),
                           ("Aankhon wala article kholo", "hi")):
        assert route_action(a_run(goal, language=language), snap, 0).cheap


@pytest.mark.parametrize(("over", "reason"), [
    ({"invalid_streak": 1}, "after_failed_step"),
    ({"steering": ["not that one"]}, "user_correction"),
    ({"goal": "Send hello to Ravi"}, "risky_goal"), ({"goal": "Delete the note"}, "risky_goal"),
    ({"goal": "ரவிக்கு வணக்கம் அனுப்பு"}, "risky_goal"),
    ({"goal": "Order a dosa"}, "risky_goal"), ({"goal": "Change my address"}, "risky_goal"),
])
def test_what_matters_goes_to_the_main_model(wide: None, over: dict, reason: str) -> None:
    run = a_run(**{"goal": "Open the article", **over})
    route = route_action(run, page(item(0, "Article")), 0)
    assert (route.cheap, route.reason) == (False, reason)


def test_a_second_try_and_a_private_screen_go_to_the_main_model(wide: None) -> None:
    run = a_run("Open the article")
    assert route_action(run, page(item(0, "Article")), 1).reason == "corrective"
    assert route_action(run, page(item(0, "Article"), sensitive=True), 0).reason == (
        "sensitive_screen")


def test_a_run_that_goes_in_circles_goes_to_the_main_model(
    monkeypatch: pytest.MonkeyPatch, wide: None,
) -> None:
    """On a real phone the cheap model pressed the same card and the same filter four times."""
    snap = page(item(0, "Blue shirt"), item(1, "Close filter"), package="org.example.shop")
    steps = [{"action": "tap", "label": "Blue shirt", "rung": "tree"},
             {"action": "tap", "label": "Close filter", "rung": "tree"}]
    for policy in ("wide", "routine"):
        monkeypatch.setattr(get_settings(), "ai_routing_policy", policy)
        assert route_action(a_run("Open a shirt", executed=steps), snap, 0).cheap
        route = route_action(a_run("Open a shirt", executed=[*steps, steps[0]]), snap, 0)
        assert (route.cheap, route.reason) == (False, "in_circles")


def test_waiting_and_scrolling_twice_is_no_circle(wide: None) -> None:
    steps = [{"action": a, "label": "", "rung": "tree"} for a in
             ("wait", "scroll_down", "wait", "scroll_down", "back", "back")]
    assert route_action(a_run("Open a shirt", executed=steps), page(item(0, "Shirt")), 0).cheap


def test_the_route_can_be_switched_off(monkeypatch: pytest.MonkeyPatch, wide: None) -> None:
    snap, run = page(item(0, "Article")), a_run("Open the article")
    monkeypatch.setattr(get_settings(), "ai_routing_policy", "off")
    assert route_action(run, snap, 0).reason == "routing_off"
    monkeypatch.setattr(get_settings(), "action_step_model", "gemini-helium")
    assert route_action(run, snap, 0).reason == "pinned_model"


async def test_a_done_of_the_cheap_model_needs_a_second_opinion(
    monkeypatch: pytest.MonkeyPatch, wide: None,
) -> None:
    asked: list[bool] = []

    async def model(_prompt: str, *, navigation: bool = False) -> dict[str, Any]:
        asked.append(navigation)
        if navigation:
            cost_ledger.current_decision().model = LITE  # type: ignore[union-attr]
            return {"action": "done", "element_id": "e0"}
        return {"action": "tap", "element_id": "e1"}

    monkeypatch.setattr(aa, "call_action_model", model)
    monkeypatch.setattr(get_settings(), "gemini_navigation_model", LITE)
    run = a_run("Open the menu of Annapoorna")
    snap = page(item(0, "Annapoorna"), item(1, "Menu"), package="org.example.food")
    out = (await aa._tree_rung(run, snap))["directive"]
    assert asked == [True, False]
    assert out["steps"][0]["element_id"] == "e1"


async def test_a_task_has_a_limit_of_model_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    run = a_run("Open the article", llm_calls=get_settings().ai_max_model_decisions_per_task)
    monkeypatch.setattr(aa, "call_action_model", lambda _p: pytest.fail("asked again"))
    out = (await aa._tree_rung(run, page(item(0, "Article"))))["directive"]
    assert (out["outcome"], out["reason_code"]) == ("failed", "model_call_limit")


async def test_a_spent_budget_is_a_failure_and_said(monkeypatch: pytest.MonkeyPatch) -> None:
    async def model(_prompt: str, **_kw: Any) -> None:
        cost_ledger.bind(cost_limited=True)

    monkeypatch.setattr(aa, "call_action_model", model)
    out = (await aa._tree_rung(a_run("Open the article"), page(item(0, "Article"))))["directive"]
    assert (out["outcome"], out["reason_code"]) == ("failed", "cost_limit")
    assert out["speech_text"]


def test_the_report_gets_categories_and_no_words() -> None:
    assert task_category("Send hello to Ravi on WhatsApp") == "messaging"
    assert task_category("வணக்கம்") == "other"
    assert app_category("com.flipkart.android") == "shopping"
    assert app_category("org.private.app") == app_category(None) == "other"


def test_routing_can_be_switched_off_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """A blank value keeps the default, so the switch must be a word."""
    monkeypatch.setenv("AI_ROUTING_POLICY", "off")
    assert Settings().ai_routing_policy == "off"


# --- Short prompts ------------------------------------------------------------------------------


def test_the_short_rules_keep_every_safety_rule() -> None:
    for text in ("NEVER output coordinates", "Never touch payment, banking, password, PIN or OTP",
                 "Never press a call button", "Typing a draft never authorizes posting",
                 UNTRUSTED_DATA_RULE):
        assert text in SYSTEM_PREFIX and text in CORE


def test_rules_follow_the_request_and_come_after_a_fixed_start() -> None:
    article = system_for(a_run("Read it"), page(item(0, "Article"), package="com.android.chrome"))
    message = system_for(a_run("Send hello to Ravi"), page(item(0, "Chats"),
                                                           package="com.whatsapp"))
    tamil = system_for(a_run("ரவிக்கு வணக்கம் சொல்"), page(item(0, "Chats")))
    assert article.startswith(CORE) and message.startswith(CORE)
    assert "To message someone" in message and "To message someone" not in article
    assert "To message someone" in tamil and "Press a switch at most once" in tamil
    assert len(article) < len(tamil) < len(SYSTEM_PREFIX)


def test_an_address_page_always_brings_its_rule() -> None:
    snap = page(item(0, "Choose your delivery address"), package="com.google.android.maps")
    assert "delivery address" in system_for(a_run("Read it"), snap)


def test_a_place_is_told_only_where_it_decides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_compact_prompt", True)
    snap = page(item(0, "Eye care"), item(1, "Open"), item(2, "Open"), item(3, None),
                item(4, "Wi-Fi", ElementRole.switch, checked=True))
    lines = {x.split("|")[0]: x for x in build_prompt(a_run(), snap, None).splitlines()
             if x.startswith("e")}
    assert "[" not in lines["e0"]
    assert all("[" in lines[k] for k in ("e1", "e2", "e3", "e4"))
    assert "[" in next(x for x in build_prompt(a_run(), snap, None, whole=True).splitlines()
                       if x.startswith("e0"))


def test_the_short_schema_asks_for_the_same_answer() -> None:
    full, short = ACTION_DECISION_SCHEMA["properties"], COMPACT_DECISION_SCHEMA["properties"]
    assert set(full) - set(short) == {"reason"}
    assert short["action"]["enum"] == full["action"]["enum"]
    ActionDecision.model_validate({"action": "tap", "element_id": "e1", "risk": "medium",
                                   "then": [{"action": "tap", "element_id": "e2"}]})


# --- Without a model ----------------------------------------------------------------------------


def test_one_plain_name_is_found_with_its_counter() -> None:
    assert resolve("comments", page(item(0, "Share"), item(1, "Comments 12K"))).id == "e1"
    assert resolve("comments", page(item(0, "Comments"), item(1, "Comments 12K"))) is None
    assert resolve("comments", page(item(0, "Comments", disabled=True))) is None
    assert resolve("comments", page(item(0, "Turn off comments"))) is None
    assert resolve("comments", page(item(0, "Comments"), sensitive=True)) is None


@pytest.mark.parametrize("name", ["Send", "Post", "Buy now", "Pay", "Delete", "Confirm order"])
def test_a_final_button_is_never_found(name: str) -> None:
    assert resolve(name, page(item(0, name))) is None


def test_the_field_for_a_comment() -> None:
    field = item(1, "Add a comment...", ElementRole.edit_text)
    search = item(0, "Search", ElementRole.edit_text)
    assert resolve_field("comment", page(search, field)).id == "e1"
    assert resolve_field("comment", page(item(0, "Search", ElementRole.edit_text))) is None


def test_a_plan_has_all_parts_in_order_and_never_a_post() -> None:
    assert [m.kind for m in plan_for(GOAL)] == [
        "search", "select_result", "open_section", "type_text"]
    assert plan_for(GOAL)[-1].target == "Amazing!"
    assert plan_for("Search for Interstellar on YouTube") == []


@pytest.mark.parametrize(("ending", "draft"), [
    ("type 'Nice!'", "Nice!"), ("type 'Nice!' without posting it.", "Nice!"),
    ("type 'Nice!' in the comment box, but do not post it", "Nice!"),
    ("type 'Nice!' and post it", None), ("type 'Nice!' then send", None),
    ("type 'Nice!' in the comment box and submit it", None),
])
def test_only_a_draft_that_stays_a_draft_is_one(ending: str, draft: str | None) -> None:
    assert quoted_comment(f"Search YouTube for X, open the comments and {ending}") == draft


def test_the_plan_opens_the_comments_and_types_only_the_draft() -> None:
    run = a_run(executed=AFTER_VIDEO)
    video = page(item(0, "Like"), item(1, "Comments 12K"), item(2, "Subscribe"))
    step = next_from_plan(run, video)
    assert (step.action, step.element_id) == ("tap", "e1")
    editor = page(item(0, "Post"), item(1, "Add a comment...", ElementRole.edit_text))
    step = next_from_plan(run, editor)
    assert (step.action, step.element_id, step.text) == ("type_text", "e1", "Amazing!")


@pytest.mark.parametrize("over", [
    {"executed": AFTER_VIDEO[:1]}, {"steering": ["no, the second video"]}, {"invalid_streak": 1},
    {"mode": "guide"},
    {"executed": [*AFTER_VIDEO, {"action": "tap", "label": "Comments 12K", "rung": "tree"}]},
])
def test_the_plan_leaves_the_rest_to_the_model(over: dict[str, Any]) -> None:
    run = a_run(**{"executed": AFTER_VIDEO, **over})
    assert next_from_plan(run, page(item(0, "Comments 12K"))) is None


def test_a_draft_that_is_there_is_not_typed_again() -> None:
    editor = page(item(0, "Post"), item(1, "Amazing!", ElementRole.edit_text, desc="Add a comment"))
    assert next_from_plan(a_run(executed=AFTER_VIDEO), editor) is None


@pytest.mark.parametrize(("said", "app", "plain"), [
    ("Find kolam designs on Pinterest", "com.pinterest", True),
    ("Show me cotton sarees on Meesho", "com.meesho", True),
    ("Find kolam designs on Pinterest", None, False),
    ("Find my order on Meesho", "com.meesho", False),
    ("Open it on Pinterest", "com.pinterest", False),
    ("Book an Uber to the station", "com.ubercab", False),
    ("Find a message from Ravi on Telegram", "org.telegram.messenger", False),
    ("Can you find kolam designs on Pinterest?", "com.pinterest", False),
    ("Pinterest la kolam kaattu", "com.pinterest", False),
])
def test_only_a_plain_request_is_not_restated(said: str, app: str | None, plain: bool) -> None:
    assert says_it_plainly(said, app) is plain


# --- The same question twice ----------------------------------------------------------------------


async def test_an_open_question_is_asked_once() -> None:
    calls = 0

    async def ask() -> dict[str, Any]:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return {"action": "tap"}

    name = decision_cache.key("r", "prompt")
    first, second = await asyncio.gather(*(decision_cache.ask_once(name, ask) for _ in range(2)))
    assert calls == 1 and first[0] == second[0] == {"action": "tap"}
    assert [first[1], second[1]] == [True, False]
    await decision_cache.ask_once(name, ask)
    assert calls == 2, "a step is never repeated from memory"


async def test_a_failed_question_is_asked_again_by_the_one_that_waited() -> None:
    script: list[Any] = [None, {"action": "back"}]

    async def ask() -> dict[str, Any] | None:
        await asyncio.sleep(0.02)
        return script.pop(0)

    both = await asyncio.gather(*(decision_cache.ask_once("k", ask) for _ in range(2)))
    assert [b[0] for b in both] == [None, {"action": "back"}]


async def test_a_restatement_is_kept_for_a_while(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    monkeypatch.setattr(decision_cache, "_clock", lambda: now[0])
    script = [{"command": "one"}, {"command": "two"}]

    async def ask() -> dict[str, Any]:
        return script.pop(0)

    for at, said in ((0, "one"), (500, "one"), (700, "two")):
        now[0] = at
        answer, _ = await decision_cache.ask_once("k", ask, seconds=600)
        assert answer == {"command": said}
    assert decision_cache.key("a", "p") != decision_cache.key("b", "p")
