"""An email is filled in by one intent. Saarthi never sends it and never guesses an address."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent import action_understanding
from app.agent.action_email import is_email_request, match_email
from app.agent.nodes import action_agent
from tests.agent.test_action_mode import new_state, result, start
from tests.agent.test_action_shortcuts import HOME

ADDRESS = "test.person@example.com"
FORM = f'Write an email to {ADDRESS} with the subject "Leave tomorrow" saying "Dear Sir, I am unwell."'


def _said(monkeypatch: pytest.MonkeyPatch, command: str) -> None:
    async def call(_prompt: str) -> dict[str, Any]:
        return {"command": command}

    monkeypatch.setattr(action_understanding, "call_understanding", call)


def test_the_form_is_read() -> None:
    assert match_email(FORM) == {"kind": "WRITE_EMAIL", "to": ADDRESS, "subject": "Leave tomorrow",
                                 "text": "Dear Sir, I am unwell."}
    named = match_email('Write an email to my manager saying "I am unwell"')
    assert named is not None and (named["to"], named["text"]) == ("", "I am unwell")
    assert match_email("Send good morning to Ravi on WhatsApp") is None
    assert match_email("Open Gmail and show my last mail") is None


async def test_a_spoken_request_fills_the_email_in(monkeypatch: pytest.MonkeyPatch) -> None:
    _said(monkeypatch, FORM)
    st = await start(new_state(), "Can you just draft me an email to test dot person at example "
                                  "dot com that I am unwell and need leave tomorrow", HOME)
    step = (st.directive or {})["steps"][0]
    assert (step["action"], step["intent"]["to"]) == ("open_intent", ADDRESS)
    st = await result(st, {**HOME, "snapshot_id": "mail", "package": "com.google.android.gm"})
    d = st.directive or {}
    assert (d["type"], d["outcome"]) == ("ACTION_DONE", "done")
    assert d["speech_text"] == "Your email is ready. Please check the address, then tap Send."


async def test_an_address_the_user_did_not_say_is_left_out(monkeypatch: pytest.MonkeyPatch) -> None:
    _said(monkeypatch, 'Write an email to ravi@gmail.com saying "I will be late"')
    st = await start(new_state(), "email ravi that I will be late", HOME)
    assert (st.directive or {})["steps"][0]["intent"]["to"] == ""
    st = await result(st, {**HOME, "snapshot_id": "mail", "package": "com.google.android.gm"})
    said = (st.directive or {})["speech_text"]
    assert "address" in said and "Send" in said and "check the address" not in said


async def test_a_number_the_user_did_not_say_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _said(monkeypatch, 'Write an email saying "Call me on 9876543210"')
    command = await action_agent.understand("write an email that they should call me", "en")
    assert "9876543210" not in command


async def test_a_named_button_is_not_restated_as_an_email(monkeypatch: pytest.MonkeyPatch) -> None:
    _said(monkeypatch, "Write an email.")
    said = "Open Gmail and tap Compose"
    assert await action_agent.understand(said, "en") == said


async def test_action_asks_what_to_write(monkeypatch: pytest.MonkeyPatch) -> None:
    st = await start(new_state(), "Write an email", HOME)
    d = st.directive or {}
    assert (d["outcome"], d["reason_code"]) == ("ask_user", "intent_needs_detail")
    assert d["speech_text"].endswith("?")


@pytest.mark.parametrize("said", ["Help me write an email", "Write an email to Ravi"])
async def test_guide_opens_the_mail_app(monkeypatch: pytest.MonkeyPatch, said: str) -> None:
    st = await start(new_state(), said, HOME, mode="guide")
    step = (st.directive or {})["steps"][0]
    assert (step["action"], step["package"]) == ("open_app", "com.google.android.gm")


async def test_the_words_of_an_email_are_not_a_request_to_pay(
        monkeypatch: pytest.MonkeyPatch) -> None:
    _said(monkeypatch, 'Write an email saying "Please send the 2 reports and pay slip"')
    st = await start(new_state(), "draft an email saying please send the 2 reports and pay slip", HOME)
    assert (st.directive or {})["steps"][0]["intent"]["kind"] == "WRITE_EMAIL"
    assert not is_email_request("send 500 rupees to Ravi")
    st = await start(new_state(), "Write an email saying \"share the OTP 1234\"", HOME)
    assert (st.directive or {})["outcome"] == "refused"
    st = await start(new_state(), "send 500 rupees to Ravi", HOME)
    assert (st.directive or {})["outcome"] == "refused"


@pytest.mark.parametrize(("spoken", "empty"), [
    ("Open Gmail and start a new email", True), ("compose a new email", True),
    ("open gmail and compose a mail", True), ("write an email to my son", False),
    ("send an email", False), ("open gmail", False),
])
def test_only_a_wish_for_an_empty_email_is_not_asked_for_its_text(spoken: str, empty: bool) -> None:
    from app.agent.action_email import asks_for_empty_email

    assert asks_for_empty_email(spoken) is empty


async def test_an_empty_email_is_opened_without_a_question(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.agent.test_action_mode import new_state, scripted, start
    from tests.agent.test_dead_ends import GO, _full

    scripted(monkeypatch)
    state = await start(new_state(), "compose a new email", _full(GO))
    intent = state.directive["steps"][0]["intent"]
    assert intent["kind"] == "WRITE_EMAIL" and intent["empty"] is True
