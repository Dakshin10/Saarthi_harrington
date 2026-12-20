"""WhatsApp message recipe: the right person, a question when unsure, and never a silent send."""
from __future__ import annotations

import pytest

from app.agent.action_messaging import (
    MessageGoal,
    messaging_next,
    open_picker_step,
    parse_message_goal,
)
from app.agent.action_wording import confirm_details, confirm_question
from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot

SELF = MessageGoal("myself", "good morning")
RAVI = MessageGoal("Ravi", "good morning")


def el(i: int, text: str | None, top: float, *, desc: str | None = None, clickable: bool = False,
       anc: int | None = None, role: ElementRole = ElementRole.text) -> Element:
    return Element(id=f"e{i}", role=role, text=text, desc=desc, clickable=clickable,
                   clickable_ancestor_id=None if anc is None else f"e{anc}", visible=True,
                   region=ScreenRegion.middle_center, bounds_norm=[0.1, top, 0.9, top + 0.05])


def snap(*els: Element, package: str = "com.whatsapp") -> ScreenSnapshot:
    return ScreenSnapshot(
        snapshot_id="s", package=package, screen_signature="x", elements=list(els))


PICKER = snap(
    el(0, None, 0.04, desc="Back", clickable=True, role=ElementRole.image_button),
    el(1, "Send to\u2026", 0.05),
    el(2, None, 0.04, desc="Search", clickable=True, role=ElementRole.image_button),
    el(3, "[contact]", 0.2),
)


def search(query: str, *names: str, recipient: str | None = None) -> ScreenSnapshot:
    els = [el(1, query, 0.04, role=ElementRole.edit_text, clickable=True)]
    for n, name in enumerate(names):
        top = 0.15 + 0.08 * n
        els += [el(10 + 2 * n, "[contact]", top, clickable=True),
                el(11 + 2 * n, name, top, anc=10 + 2 * n)]
    if recipient is not None:
        els += [el(40, "good morning", 0.50, role=ElementRole.edit_text, clickable=True),
                el(41, recipient, 0.56),
                el(42, None, 0.55, desc="Send", clickable=True, role=ElementRole.image_button)]
    return snap(*els)


@pytest.mark.parametrize(("goal", "who", "message", "package"), [
    ("Send good morning to Ravi on WhatsApp", "Ravi", "good morning", "com.whatsapp"),
    ("please send a message saying I will be late to Ravi Kumar on whatsapp.", "Ravi Kumar",
     "I will be late", "com.whatsapp"),
    ("Send hi to Ravi on WhatsApp Business", "Ravi", "hi", "com.whatsapp.w4b"),
])
def test_parse(goal: str, who: str, message: str, package: str) -> None:
    assert parse_message_goal(goal) == MessageGoal(who, message, package)


@pytest.mark.parametrize("goal", [
    "Send a message to Ravi on WhatsApp", "Open WhatsApp", "Send 500 rupees to Ravi",
])
def test_not_a_complete_message_request(goal: str) -> None:
    assert parse_message_goal(goal) is None


def test_the_message_goes_to_whatsapps_own_list_first() -> None:
    assert open_picker_step(RAVI).intent == {
        "kind": "SEND_TEXT", "package": "com.whatsapp", "text": "good morning"}


def test_search_then_the_name() -> None:
    move = messaging_next(RAVI, PICKER)
    assert move and move.step and (move.step.action, move.step.element_id) == ("tap", "e2")
    move = messaging_next(RAVI, search("Name, number, @username"))
    assert move and move.step and (move.step.action, move.step.text) == ("type_text", "Ravi")


def test_picks_only_the_exact_person() -> None:
    move = messaging_next(RAVI, search("Ravi", "[contact]", "Ravi"))
    assert move and move.step and move.step.element_id == "e13"
    move = messaging_next(SELF, search("You", "(You)", "[contact]"))
    assert move and move.step and move.step.element_id == "e11"


def test_no_match_tries_a_similar_spelling_then_asks() -> None:
    move = messaging_next(RAVI, search("Ravi", "[contact]"))
    assert move and move.step and move.step.action == "wait"
    move = messaging_next(RAVI, search("Ravi", "[contact]"), waits=1)
    assert move and move.step and (move.step.action, move.step.text) == ("type_text", "Ra")
    move = messaging_next(RAVI, search("Ra", "[contact]"), waits=2)
    assert move and move.ask == "no_person"


@pytest.mark.parametrize(("goal", "who", "message"), [
    ("Tell my son I reached safely", "son", "I reached safely"),
    ("Tell my son I reached safely on WhatsApp", "son", "I reached safely"),
    ("Tell Nihil that I'm on the way.", "Nihil", "I'm on the way"),
])
def test_tell_someone(goal: str, who: str, message: str) -> None:
    assert parse_message_goal(goal) == MessageGoal(who, message)


@pytest.mark.parametrize("goal", [
    "Tell me how I can call", "Tell him I am late", "Tell Ravi I am late on telegram",
])
def test_tell_without_a_whatsapp_person(goal: str) -> None:
    assert parse_message_goal(goal) is None


NIHIL = MessageGoal("nihil", "good morning")


def test_a_first_name_finds_the_full_contact() -> None:
    move = messaging_next(NIHIL, search("nihil", "Nihil Mukkesh"))
    assert move and move.step and (move.step.action, move.step.label) == ("tap", "Nihil Mukkesh")


def test_two_people_with_that_first_name_ask() -> None:
    move = messaging_next(NIHIL, search("nihil", "Nihil Mukkesh", "Nihil Kumar"))
    assert move and move.step is None and move.ask == "which_person"


def test_send_needs_the_person_that_was_picked() -> None:
    screen = search("nihil", "Nihil Kumar", recipient="Nihil Kumar")
    move = messaging_next(NIHIL, screen, chosen="Nihil Mukkesh")
    assert move and move.step is None and move.ask == "wrong_person"
    move = messaging_next(NIHIL, screen, chosen="Nihil Kumar")
    assert move and move.step and move.step.label == "Send"


def test_two_people_with_the_same_name_ask() -> None:
    move = messaging_next(RAVI, search("Ravi", "Ravi", "Ravi"))
    assert move and move.step is None and move.ask == "which_person"


def test_send_only_when_the_recipient_line_shows_that_person() -> None:
    move = messaging_next(RAVI, search("Ravi", "Ravi", recipient="Ravi"))
    assert move and move.step and (move.step.element_id, move.step.risk) == ("e42", "medium")
    # The row still shows Ravi, but somebody else is selected as well.
    move = messaging_next(RAVI, search("Ravi", "Ravi", recipient="[contact]"))
    assert move and move.step is None and move.ask == "wrong_person"


def test_the_masked_message_box_counts_as_our_own_text() -> None:
    screen = search("You", "(You)", recipient="(You)")
    masked = screen.model_copy(update={"elements": [
        e.model_copy(update={"text": "[chat_row]"}) if e.text == "good morning" else e
        for e in screen.elements]})
    move = messaging_next(SELF, masked)
    assert move and move.step and move.step.element_id == "e42"
    details = confirm_details({"label": "Send"}, masked, "en", opened=["(You)"],
                              handed="good morning")
    assert details.model_dump() == {
        "kind": "send", "app": "WhatsApp", "to": "your own chat", "body": "good morning",
        "when": None}
    question = confirm_question(details, "en")
    assert question == "Send “good morning” to your own chat on WhatsApp?"


def test_a_long_message_is_whole_on_the_card_and_short_when_spoken() -> None:
    long = "word " * 40
    screen = search("You", "(You)", recipient="(You)")
    masked = screen.model_copy(update={"elements": [
        e.model_copy(update={"text": "[chat_row]"}) if e.text == "good morning" else e
        for e in screen.elements]})
    details = confirm_details({"label": "Send"}, masked, "en", opened=["(You)"], handed=long)
    assert details.body == long
    assert len(confirm_question(details, "en")) < 110


def test_a_calendar_entry_shows_its_title_and_time() -> None:
    details = confirm_details({"label": "Save"}, None, "en", calendar={
        "title": "Doctor", "date": "2027-03-14", "time": "09:00"})
    assert (details.kind, details.body, details.when) == ("save", "Doctor", "14 March 2027, 9 am")
    assert confirm_question(details, "en") == "Save “Doctor” on 14 March 2027, 9 am?"


def test_any_other_button_only_names_the_button() -> None:
    details = confirm_details({"label": "Delete"}, None, "en")
    assert (details.kind, details.body, details.to) == ("press", "Delete", None)
    assert confirm_question(details, "en") == "Shall I press “Delete”?"


def test_a_quoted_message_may_contain_to() -> None:
    goal = "Send “I want to meet” to Ravi on WhatsApp"
    assert parse_message_goal(goal) == MessageGoal("Ravi", "I want to meet")


def test_other_apps_are_left_to_the_model() -> None:
    assert messaging_next(RAVI, snap(el(0, "Ravi", 0.3), package="com.other")) is None
