"""Requests about one person: names said in part, calls through Contacts, and WhatsApp guides."""
from __future__ import annotations

import pytest

from app.agent.action_calling import CONTACTS, calling_next, parse_call_goal
from app.agent.contact_guides import contact_guide_plan, match_contact_guide
from app.agent.nodes.intent import intent_node
from app.agent.nodes.plan import plan_node
from app.agent.nodes.safety import safety_node
from app.agent.person_names import best_names, fits_name
from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot
from app.agent.state import SessionState


@pytest.mark.parametrize(("label", "who", "fits"), [
    ("Nihil Mukkesh", "nihil", True),
    ("Nihil Mukkesh", "mukkesh", True),
    ("Grandson F Nihil", "my grandson", True),
    ("Nihil Mukkesh", "Nikhil", True),  # speech recognition's spelling
    ("Nihila", "nihi", False),  # part of a word is not a name
    ("Nihil Mukkesh", "Nihil Kumar", False),
    ("Nihil, Ravi", "nihil", False),  # a group of people
    ("Jason", "son", False),
    ("Ravi", "Rani", False),
])
def test_fits_name(label: str, who: str, fits: bool) -> None:
    assert fits_name(label, who) is fits


def test_the_closest_names_win() -> None:
    assert best_names(["Nihil", "Nihil Mukkesh"], "nihil") == ["Nihil"]
    assert best_names(["Nikhil Rao", "Nihil Mukkesh"], "nihil") == ["Nihil Mukkesh"]


@pytest.mark.parametrize(("goal", "who"), [
    ("Call my son", "son"), ("call nihil", "nihil"),
    ("Please call Nihil Mukkesh now", "Nihil Mukkesh"),
    ("Call 112", None), ("Call my son on WhatsApp", None), ("call settings", None),
])
def test_parse_call(goal: str, who: str | None) -> None:
    assert parse_call_goal(goal) == who


def contacts(*texts: tuple[str, ElementRole]) -> ScreenSnapshot:
    els = [Element(id=f"e{i}", role=role, text=text, clickable=True, visible=True,
                   region=ScreenRegion.middle_center,
                   bounds_norm=[0.1, 0.1 * i, 0.9, 0.1 * i + 0.05])
           for i, (text, role) in enumerate(texts)]
    return ScreenSnapshot(snapshot_id="s", package=CONTACTS, screen_signature="x", elements=els)


FIELD, TEXT = ElementRole.edit_text, ElementRole.text


def test_call_searches_then_opens_the_person_and_stops_at_the_call_button() -> None:
    move = calling_next("nihil", contacts(("Search", TEXT)), opened=None, waits=0)
    assert move and move.step and move.step.action == "tap"
    move = calling_next("nihil", contacts(("Search", FIELD)), opened=None, waits=0)
    assert move and move.step and (move.step.action, move.step.text) == ("type_text", "nihil")
    found = contacts(("Nihil Mukkesh", TEXT), ("nihil", FIELD))
    move = calling_next("nihil", found, opened=None, waits=0)
    assert move and move.step and move.step.label == "Nihil Mukkesh"
    card = contacts(("Nihil Mukkesh", TEXT), ("Call", TEXT))
    move = calling_next("nihil", card, opened="Nihil Mukkesh", waits=0)
    assert move and move.step is None and move.found == "Nihil Mukkesh"


def test_a_card_that_is_already_open_is_not_tapped_again() -> None:
    screen = contacts(("Nihil Mukkesh", TEXT), ("Call", TEXT), ("nihil", FIELD))
    move = calling_next("nihil", screen, opened=None, waits=0)
    assert move and move.step is None and move.found == "Nihil Mukkesh"


def test_call_asks_when_two_people_fit() -> None:
    two = contacts(("Nihil Mukkesh", TEXT), ("Nihil Kumar", TEXT), ("nihil", FIELD))
    move = calling_next("nihil", two, opened=None, waits=0)
    assert move and move.step is None and move.ask == "which_person"


@pytest.mark.parametrize(("text", "kind", "who"), [
    ("Call my grandson on video", "video_call", "grandson"),
    ("Call my grandson in WhatsApp, a video call maybe.", "video_call", "grandson"),
    ("Video call nihil", "video_call", "nihil"),
    ("WhatsApp call Nihil", "voice_call", "Nihil"),
    ("Send the photo I just took to my daughter", "send_photo", "daughter"),
    ("Block this number", "block", None),
    ("Block an unknown contact on WhatsApp", "block", None),
])
def test_contact_guide(text: str, kind: str, who: str | None) -> None:
    guide = match_contact_guide(text)
    assert guide and (guide.kind, guide.who) == (kind, who)
    plan = contact_guide_plan(guide, text)
    assert plan.steps[0].assist and plan.steps[0].assist.package == "com.whatsapp"


@pytest.mark.parametrize("text", [
    "Call my son", "Pay Ramesh 500", "block notifications on whatsapp", "video call settings",
    "send photo to my daughter and son",
])
def test_not_a_contact_guide(text: str) -> None:
    assert match_contact_guide(text) is None


async def test_video_call_is_planned_without_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_model(*_: object, **__: object) -> None:
        raise AssertionError("the model must not be called")

    monkeypatch.setattr("app.agent.nodes.intent.call_groq_structured", no_model)
    state = SessionState(session_id="s", transcript="Call my grandson on video",
                         event={"type": "UTTERANCE", "transcript": "Call my grandson on video"})
    state = state.model_copy(update=await intent_node(state))
    assert state.intent_class == "task"
    assert state.goal == "Call your grandson on video"
    out = await plan_node(state)
    assert [s["step_id"] for s in out["plan"]["steps"]] == ["open", "chat", "call"]


def test_a_photo_guide_is_not_finished_by_an_open_chat() -> None:
    guide = match_contact_guide("Send a photo to Nihil")
    assert guide
    plan = contact_guide_plan(guide, "x")
    assert plan.goal_post and "Attach" not in plan.goal_post.any_of_labels  # type: ignore[union-attr]


def test_the_block_menu_is_the_one_in_a_chat() -> None:
    guide = match_contact_guide("Block this number")
    assert guide
    menu = next(s for s in contact_guide_plan(guide, "x").steps if s.step_id == "menu")
    assert menu.target_spec.context and "Voice call" in menu.target_spec.context.sibling_text_any
    assert "three dots" not in menu.speech_text and menu.target_spec.position_prior != "top_right"


@pytest.mark.parametrize("text", ["Pay Ramesh ₹500", "Share my OTP with the bank"])
async def test_a_refusal_is_spoken_in_english(text: str) -> None:
    state = SessionState(session_id="s", transcript=text)
    state.prefs.language = "en"
    directive = (await safety_node(state))["directive"]
    assert directive["speech_text"].startswith("Sorry, I cannot help with payments")


def test_a_misheard_call_is_still_a_call() -> None:
    assert parse_call_goal("Khol Nihal.") == "Nihal"
    assert parse_call_goal("Khol YouTube") is None


def test_a_name_heard_differently_is_found_by_its_first_letters() -> None:
    nobody = contacts(("No results found", TEXT), ("Nihal", FIELD))
    move = calling_next("Nihal", nobody, opened=None, waits=1)
    assert move and move.step and move.step.text == "ni"
    move = calling_next("Nihal", contacts(("Grandson F Nihil", TEXT), ("ni", FIELD)),
                        opened=None, waits=1)
    assert move and move.step and move.step.label == "Grandson F Nihil"


def test_the_no_results_line_is_not_a_person() -> None:
    assert not fits_name("No results found for 'Nihal'", "Nihal")
    assert fits_name("Grandson F Nihil", "Nihal") and fits_name("Sean O'Brien", "Sean")


@pytest.mark.parametrize(("text", "found"), [
    ("Video call Nihal", True), ("Video call Nikhil", True), ("Block Nihal on WhatsApp", False)])
def test_a_guide_knows_close_spellings_but_never_to_block(text: str, found: bool) -> None:
    guide = match_contact_guide(text)
    assert guide
    chat = next(s for s in contact_guide_plan(guide, "x").steps if s.step_id == "chat")
    assert ("Nihil" in chat.target_spec.labels) is found
