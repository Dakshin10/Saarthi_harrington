"""`SICO_PLANNER=gemini`: Gemini names the way once, from words only. Sico looks and decides."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.agent import route_hint, sico_step
from app.agent.action_schemas import ActionRun
from app.agent.schemas import Element, ElementRole, ScreenSnapshot
from app.core.config import get_settings
from app.llm import factory
from app.llm.cloud_guard import CloudModelForbiddenError
from app.llm.gemini import GeminiLLMClient
from tests.agent.test_action_mode import el, screen
from tests.llm.test_sico import answers, at, go, tap, the_step

WAY = {
    "app": "PhotoBox",
    "package": "com.example.photobox",
    "steps": ["menu icon", "Settings", "Theme", "Light"],
}
HOME = screen("home", "com.example.home")


@pytest.fixture(autouse=True)
def planner(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[list[str]]:
    s = get_settings()
    for name, value in {
        "llm_provider": "sico",
        "sico_planner": "gemini",
        "gemini_api_key": "test",
        "sico_routes_path": str(tmp_path / "routes.json"),
        "local_model_log_path": str(tmp_path / "steps.jsonl"),
    }.items():
        monkeypatch.setattr(s, name, value)
    monkeypatch.setattr(sico_step, "take_picture", lambda: b"jpeg")
    monkeypatch.setattr(sico_step, "own_cards", list)
    asked: list[str] = []

    async def plan(prompt: str) -> dict[str, Any]:
        asked.append(prompt)
        return dict(WAY)

    monkeypatch.setattr(route_hint, "call_planner", plan)
    route_hint.reset()
    yield asked
    route_hint.reset()
    factory.set_llm_client(None)


def a_run(goal: str = "Change PhotoBox to light mode") -> ActionRun:
    return ActionRun(run_id="r", goal=goal, mode="guide")


@pytest.mark.parametrize("mode", ["guide", "action"])
async def test_the_named_app_is_opened_and_nobody_looks_for_its_icon(
    mode: str, planner: list[str]
) -> None:
    sent: list[dict[str, Any]] = []
    answers(tap(600, 300), "Change PhotoBox to light mode", sent)
    step = the_step(await go("how to change photobox to light mode", HOME, mode))
    assert (step["action"], step["package"]) == ("open_app", "com.example.photobox")
    assert not [b for b in sent if isinstance(b["messages"][-1]["content"], list)]
    assert len(planner) == 1


async def test_an_app_that_nobody_named_is_not_opened() -> None:
    run = a_run("Make the pictures light")
    way = await route_hint.way_for(run)
    assert way is not None and route_hint.app_to_open(run, way) is None


async def test_the_way_is_asked_for_once_and_sico_is_not_told(planner: list[str]) -> None:
    """Told the way, Sico chose worse on the same screens."""
    run = a_run()
    await route_hint.way_for(run)
    await route_hint.way_for(run)
    assert route_hint.steps_left(run) == WAY["steps"]
    run.executed = [{"action": "tap", "label": "Settings", "rung": "tree"}]
    assert route_hint.steps_left(run) == ["Theme", "Light"]
    page = ScreenSnapshot.model_validate(screen("p", "com.example.photobox", el("e0", "Album")))
    assert "Theme" not in sico_step.question(run, page)
    route_hint.reset()  # a new start of the server: read from the file
    await route_hint.way_for(a_run("change photobox to light mode!"))
    assert len(planner) == 1


async def test_a_step_that_android_names_needs_no_look_by_sico() -> None:
    sent: list[dict[str, Any]] = []
    answers(tap(500, 300), "Change PhotoBox to light mode", sent)
    page = screen(
        "p",
        "com.example.photobox",
        at(el("e0", "Album"), 0.2, 0.4),
        at(el("e1", "Menu"), 0.05, 0.1),
    )
    assert the_step(await go("change photobox to light mode", page))["element_id"] == "e1"
    assert not [b for b in sent if isinstance(b["messages"][-1]["content"], list)]


@pytest.mark.parametrize(
    "items",
    [
        (el("e0", "Theme"), el("e1", "Theme")),  # two with the name
        (el("e0", "Theme", checked=False, role=ElementRole.switch),),  # its state must be read
        (el("e0", "Themes and wallpapers"),),  # not the same name
    ],
)
async def test_an_unclear_step_is_left_to_sico(items: tuple[Element, ...]) -> None:
    run = a_run()
    await route_hint.way_for(run)
    run.executed = [{"action": "tap", "label": "Settings", "rung": "tree"}]
    page = ScreenSnapshot.model_validate(screen("p", "com.example.photobox", *items))
    assert route_hint.next_by_name(run, page) is None


def named(*names: str) -> ScreenSnapshot:
    """Rows as Compose apps send them: a box with checked=False around the name."""
    items = []
    for n, name in enumerate(names):
        items.append(at(el(f"e{2 * n}", None, checked=False), 0.1 * n, 0.1 * n + 0.08))
        items.append(
            at(
                el(f"e{2 * n + 1}", name, checked=False, clickable=False, ancestor=f"e{2 * n}"),
                0.1 * n,
                0.1 * n + 0.08,
            )
        )
    return ScreenSnapshot.model_validate(screen("p", "com.example.photobox", *items))


async def test_a_name_with_one_more_word_and_unset_marks_is_still_the_step() -> None:
    """ "Settings" was called "Account settings", and every row said checked=False."""
    run = a_run()
    run.route = {**WAY, "steps": ["Profile picture|Navigation menu", "Settings", "Theme|Colors"]}
    for page, pressed in (
        (named("Navigation menu", "Attachment"), "Navigation menu"),
        (named("Close navigation menu", "Library", "Account settings"), "Account settings"),
        (named("Search settings", "General", "Colors"), "Colors"),
    ):
        step = route_hint.next_by_name(run, page)
        assert step is not None and step.label == pressed
        run.executed.append({"action": "tap", "label": pressed, "rung": "recipe"})
    assert route_hint.steps_left(run) == []


@pytest.mark.parametrize("name", ["Close settings", "Delete settings", "Search in all settings"])
async def test_a_longer_name_that_means_something_else_is_not_the_step(name: str) -> None:
    run = a_run()
    run.route = {**WAY, "steps": ["Settings"]}
    assert route_hint.next_by_name(run, named(name)) is None


async def test_a_tap_on_the_keyboard_puts_it_away() -> None:
    answers(tap(490, 680), "Make the pictures light")
    page = {**PICTURES, "keyboard_visible": True}
    assert the_step(await go("make the pictures light", page, "guide"))["action"] == "back"


async def test_the_way_is_not_followed_in_another_app() -> None:
    run = a_run()
    await route_hint.way_for(run)
    page = ScreenSnapshot.model_validate(screen("p", "com.other.app", el("e0", "Menu")))
    assert route_hint.next_by_name(run, page) is None


async def test_a_way_that_leads_nowhere_is_asked_for_once_more_and_never_again(
    planner: list[str],
) -> None:
    run = a_run()
    await route_hint.way_for(run)
    run.no_effect = ["a", "b"]
    for _ in range(4):
        await route_hint.way_for(run)
    assert len(planner) == route_hint.MAX_CALLS
    assert "did not work" in planner[1]


@pytest.mark.parametrize(
    "goal",
    [
        "Send hi to Ravi on WhatsApp",
        "Call Ravi",
        "Open the chat with Ravi",
        "Write a note that says 'x'",
        "Pay the electricity bill",
        "Search for 98765 43210",
        "Search for \"my secret\"",
        "ரவிக்கு போன் பண்ணு",
    ],
)
async def test_private_requests_never_leave_the_computer(goal: str, planner: list[str]) -> None:
    assert await route_hint.way_for(a_run(goal)) is None
    assert planner == []


async def test_only_words_of_the_request_are_sent(planner: list[str]) -> None:
    run = a_run()
    run.executed = [{"action": "tap", "label": "Name on the screen", "rung": "tree"}]
    await route_hint.way_for(run)
    assert planner == ["Task: Change PhotoBox to light mode"]


async def test_the_way_ends_before_a_button_that_books_or_pays(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def plan(_: str) -> dict[str, Any]:
        return {**WAY, "steps": ["Where to?", "Airport", "Confirm UberX", "Pay"]}

    monkeypatch.setattr(route_hint, "call_planner", plan)
    way = await route_hint.way_for(a_run())
    assert way is not None and way.steps == ["Where to?", "Airport"]


async def test_without_an_answer_sico_goes_on_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    async def broken(_: str) -> dict[str, Any]:
        raise RuntimeError

    monkeypatch.setattr(route_hint, "call_planner", broken)
    answers(tap(500, 300), "Change PhotoBox to light mode")
    page = screen("p", "com.example.photobox", at(el("e0", "Settings"), 0.2, 0.4))
    assert the_step(await go("change photobox to light mode", page))["element_id"] == "e0"


def test_the_guard_opens_for_the_way_only(monkeypatch: pytest.MonkeyPatch) -> None:
    GeminiLLMClient(purpose="route")
    with pytest.raises(CloudModelForbiddenError):
        GeminiLLMClient()
    monkeypatch.setattr(get_settings(), "sico_planner", "off")
    with pytest.raises(CloudModelForbiddenError):
        GeminiLLMClient(purpose="route")


# --- A place without a name ---------------------------------------------------------------------

PICTURES = screen("pics", "com.example.photobox", at(el("e0", "Album"), 0.05, 0.1))


async def test_guide_puts_a_ring_where_the_page_has_no_name() -> None:
    answers(tap(600, 300), "Change PhotoBox to light mode")
    done = await go("change photobox to light mode", PICTURES, "guide")
    step = the_step(done)
    assert (step["action"], step["point_norm"]) == ("vision_tap", [0.6, 0.3])
    assert "check" in done["speech_text"].lower()


async def test_action_never_presses_a_place_without_a_name() -> None:
    answers(tap(600, 300), "Change PhotoBox to light mode")
    done = await go("change photobox to light mode", PICTURES, "action")
    assert all(not s.get("point_norm") for s in done.get("steps", []))


@pytest.mark.parametrize("mode", ["guide", "action"])
async def test_what_lies_behind_saarthis_card_is_never_the_target(
    mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sico_step, "own_cards", lambda: [[0.0, 0.8, 1.0, 0.95]])
    answers(tap(500, 900), "Change PhotoBox to light mode")
    page = screen("p", "com.example.photobox", at(el("e0", "Theme"), 0.85, 0.95))
    done = await go("change photobox to light mode", page, mode)
    assert all(s.get("element_id") != "e0" for s in done.get("steps", []))


def test_saarthis_windows_are_read_from_androids_list() -> None:
    def window(n: int, package: str, kind: str, frame: str, more: str = "") -> str:
        return (
            f"  Window #{n} Window{{1 u0 x}}:\n    package={package} appop=NONE\n"
            f"    mAttrs={{ty={kind} fmt=TRANSLUCENT\n      fl=NOT_FOCUSABLE {more}}}\n"
            f"    Frames: containing=[0,0][1000,2000] display=[0,0][1000,2000]\n"
            f"    mFrame={frame} last={frame}\n    isOnScreen=true\n"
        )

    ours, kind = "ai.saarthi.action.dev", "ACCESSIBILITY_OVERLAY"
    listed = "WINDOW MANAGER WINDOWS\n" + "".join(
        [
            window(0, ours, kind, "[0,1600][1000,1900]"),
            window(1, ours, kind, "[0,0][1000,2000]", "NOT_TOUCHABLE"),  # the ring
            window(2, ours, "BASE_APPLICATION", "[0,0][1000,500]"),
            window(3, "com.other", kind, "[0,0][1000,500]"),
        ]
    )
    assert sico_step.cards_in(listed) == [[0.0, 0.8, 1.0, 0.95]]
