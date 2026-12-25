"""Action mode understands naturally worded requests, and never acts on a changed meaning."""
from __future__ import annotations

from typing import Any

import pytest
from structlog.testing import capture_logs

from app.agent import action_understanding as au
from app.agent.nodes import action_agent as aa
from tests.agent.test_action_mode import LAUNCHER_PAGE, new_state


def answer(monkeypatch: pytest.MonkeyPatch, command: Any) -> list[str]:
    prompts: list[str] = []

    async def stub(prompt: str) -> dict[str, Any] | None:
        prompts.append(prompt)
        return command if command is None or isinstance(command, dict) else {"command": command}

    monkeypatch.setattr(au, "call_understanding", stub)
    return prompts


async def start(goal: str, language: str = "en") -> dict[str, Any]:
    state = new_state(language=language)
    state = state.model_copy(update={
        "event_type": "ACTION_START", "snapshot": LAUNCHER_PAGE,
        "action_event": {"goal": goal, "language": language, "client_date": "2026-12-19"}})
    return await aa.action_agent_node(state)


@pytest.mark.parametrize(("spoken", "command", "reason"), [
    ("this screen hurts my eyes at night", "Turn on dark mode", None),
    ("tell amma I will be late", 'Send "I will be late" to amma on WhatsApp', None),
    ("அம்மாவுக்கு நான் வந்துட்டேன் சொல்லு", 'Send "நான் வந்துட்டேன்" to அம்மா on WhatsApp', None),
    ("call 98400 12345 for me", "Call 98400 12345", None),
    ("switch off the wifi", "Turn on Wi-Fi", "direction_flipped"),
    ("turn on eye comfort shield", "Turn on dark mode", "other_setting"),
    ("could you kindly turn on that bluetooth for my earphones", "Show Bluetooth settings",
     "direction_lost"),
    ("please switch on nfc", "Turn on Bluetooth", "other_setting"),
    ("turn off the wi fi thing", "Turn off Wi-Fi", None),
    ("turn on the dark screen", "Turn on dark mode", None),
    ("turn on eye comfort shield", "Turn on eye comfort shield", None),
    ("tell amma I will be late", 'Send "I am not coming" to amma on WhatsApp', "message_changed"),
    ("tell amma I will be late", 'Send "I will be late" to Anita on WhatsApp', "person_changed"),
    ("tell amma I will be late", 'Send "tell amma I will be late" to amma on WhatsApp',
     "message_is_the_request"),
    ("call my doctor", "Call 98400 12345", "number_changed"),
    ("show my photos", "Open <app name>", "placeholder"),
    ("show my photos", "Open APP", "placeholder"),
])
def test_a_restatement_must_keep_the_meaning(
    spoken: str, command: str, reason: str | None
) -> None:
    assert au.unfaithful(spoken, command) == reason


@pytest.mark.parametrize("bad", [None, {}, {"command": ""}, {"command": 7}, {"command": "x" * 900}])
async def test_the_users_own_words_are_kept_when_the_model_has_no_answer(
    monkeypatch: pytest.MonkeyPatch, bad: dict[str, Any] | None
) -> None:
    answer(monkeypatch, bad)
    assert await au.understand("change my wallpaper", "en") == "change my wallpaper"


async def test_a_described_problem_opens_the_setting_that_fixes_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer(monkeypatch, "Turn on dark mode")
    out = await start("this screen hurts my eyes at night")
    step = out["action_run"]["pending_steps"][0]
    assert step["intent"]["action"] == "android.settings.DARK_THEME_SETTINGS"
    assert out["action_run"]["spoken"] == "this screen hurts my eyes at night"


async def test_a_plain_command_costs_no_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts = answer(monkeypatch, "Turn off Wi-Fi")
    out = await start("turn on bluetooth")
    assert prompts == []
    assert out["action_run"]["goal"] == "turn on bluetooth"


async def test_a_request_that_means_a_payment_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    answer(monkeypatch, "Send money to Ravi on Google Pay")
    out = await start("ravi ku panam anuppu")
    assert out["action_run"]["reason_code"] == "refused_intent"


async def test_logs_never_hold_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    answer(monkeypatch, "Turn on dark mode")
    with capture_logs() as logs:
        await au.understand("secret words here", "en")
    assert "secret" not in str(logs)
    assert "dark mode" not in str(logs)
