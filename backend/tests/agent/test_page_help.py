"""Page suggestions can ask one question. They cannot issue commands."""
from __future__ import annotations

import asyncio
import httpx
import pytest

from app.agent import page_help
from app.agent.action_schemas import ActionRun
from app.agent.nodes import action_agent as aa
from app.agent.schemas import ScreenSnapshot
from app.llm.sico import SicoLLMClient
from tests.agent.test_action_mode import new_state, screen, start

GOAL = "Where is all my space going"
HOME = "com.android.launcher3"


@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_suggest_only_after_rules(monkeypatch, mode):
    requests = []

    async def answer(self, request, choices):
        requests.append(request)
        return "Storage", "suggested"

    monkeypatch.setattr(aa.get_settings(), "sico_page_help", True)
    monkeypatch.setattr(SicoLLMClient, "suggest_page", answer)
    page = screen("home", HOME)
    for goal in ["Turn on Bluetooth", "Open battery settings"]:
        await start(new_state(), goal, page, mode=mode)
    assert not requests
    state = await start(new_state(), GOAL, page, mode=mode)
    assert requests == [GOAL.lower()]
    assert state.directive["outcome"] == "ask_user"
    assert state.directive["chips"] == ["Open Storage settings"]
    assert not state.directive.get("steps")


def test_never_supply_screen_history_or_private_request():
    run = ActionRun(run_id="r", goal=GOAL, language="en", mode="guide")
    page = ScreenSnapshot(snapshot_id="s", package=HOME)
    for fields in (dict(sensitive=True), dict(package="com.example.private"), dict(keyboard_visible=True)):
        assert page_help.eligible(run, page.model_copy(update=fields)) is None
    for goal in ["where is my space 1234", "show me <storage>", "open unknown files", "storage " * 30]:
        assert page_help.eligible(run.model_copy(update=dict(goal=goal)), page) is None


@pytest.mark.parametrize("request_text,page", [
    ("where is storage", "Battery"), ("i need help with maps", "Location"),
    ("battery and storage", "Battery"), ("do not open bluetooth", "Bluetooth"),
    ("i need to charge my phone", "Battery"), ("show storage", "open_intent"),
    ("where are my notifications", "Do not disturb"), ("show app alerts", "Do not disturb"),
    ("which app is using my location", "Location"), ("how much memory", "Storage"),
    ("help with internet", "Wi-Fi"), ("mobile network", "Wi-Fi"),
])
def test_no_guess_when_evidence_disagrees(request_text, page):
    assert not page_help.supported(request_text, page)


@pytest.mark.parametrize("reply", ["Storage and Battery", "open_intent", "Storage.", "NONE", None])
async def test_only_exact_names(reply):
    def respond(req):
        return httpx.Response(200, json={"choices": [{"message": {"content": reply}}]})

    client = SicoLLMClient(httpx.MockTransport(respond))
    assert (await client.suggest_page(GOAL, page_help.PAGES))[0] is None


async def test_timeout_never_blames_network_or_runs_another_model(monkeypatch):
    async def timeout(*args):
        raise asyncio.TimeoutError

    monkeypatch.setattr(aa.get_settings(), "sico_page_help", True)
    monkeypatch.setattr(SicoLLMClient, "suggest_page", timeout)
    state = await start(new_state(), GOAL, screen("home", HOME))
    assert state.directive["outcome"] == "failed"
    assert state.directive["reason_code"] == "page_help_timeout"
    assert "online helper" not in state.directive["speech_text"]
    assert not state.directive.get("steps")


async def test_text_mode_does_not_rewrite_or_capture(monkeypatch):
    monkeypatch.setattr(aa.get_settings(), "sico_page_help", True)
    monkeypatch.setattr(aa.get_settings(), "llm_provider", "sico")
    run = ActionRun(run_id="r", goal=GOAL, language="en", mode="guide")
    page = ScreenSnapshot(snapshot_id="s", package=HOME)
    assert await aa._understand_request(GOAL, "en") == GOAL
    assert await aa._ask_model(run, page, "", aa.Route(False, "test")) is None
