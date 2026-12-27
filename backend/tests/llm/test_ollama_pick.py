"""`LLM_PROVIDER=ollama`: only the pick code asks the local model, and no cloud client can exist."""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.agent.action_schemas import ActionRun
from app.agent.nodes import action_agent as aa
from app.agent.schemas import Element, ElementRole, ScreenRegion, ScreenSnapshot
from app.core.config import get_settings
from app.integrations.groq_client import call_groq_structured, call_groq_text
from app.llm import factory, pick_model
from app.llm.cloud_guard import CloudModelForbiddenError
from app.llm.gemini import GeminiLLMClient
from app.llm.groq import GroqLLMClient
from app.llm.ollama import OllamaLLMClient

pytestmark = pytest.mark.usefixtures("local")


@pytest.fixture
def local(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    s = get_settings()
    monkeypatch.setattr(s, "llm_provider", "ollama")
    monkeypatch.setattr(s, "local_model_log_path", str(tmp_path / "picks.jsonl"))
    factory.set_llm_client(None)
    yield
    factory.set_llm_client(None)


def rows() -> list[dict[str, Any]]:
    path = Path(get_settings().local_model_log_path)
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def el(i: int, text: str | None, role: ElementRole = ElementRole.button, **kw: Any) -> Element:
    top = round(0.01 + (i % 60) * 0.015, 3)
    return Element(id=f"e{i}", role=role, text=text, clickable=kw.pop("clickable", True),
                   visible=True, region=ScreenRegion.middle_center,
                   bounds_norm=[0.05, top, 0.95, top + 0.012], **kw)


def page(*elements: Element, **kw: Any) -> ScreenSnapshot:
    return ScreenSnapshot(snapshot_id="s1", package="org.example.food", elements=list(elements),
                          screen_signature="page", **kw)


def run_for(goal: str, **kw: Any) -> ActionRun:
    return ActionRun(run_id="r1", goal=goal, **kw)


class Fake:
    """Ollama over a fake connection: replies in turn, and keeps what it was sent."""

    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.sent: list[dict[str, Any]] = []
        factory.set_llm_client(OllamaLLMClient(httpx.MockTransport(self._answer)))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(json.loads(request.content))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        content = json.dumps(reply)
        first = reply
        return httpx.Response(200, json={
            "message": {"content": content}, "prompt_eval_count": 90, "eval_count": 5,
            "total_duration": 5_000_000,
            "logprobs": [{"token": first, "logprob": -0.1, "top_logprobs": [
                {"token": first, "logprob": -0.105}, {"token": "N", "logprob": -2.303},
                {"token": "The", "logprob": -3.0}]}]})


async def decide(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any]:
    out = await aa._tree_rung(run, snap)
    return dict(out["directive"])


# --- No cloud ------------------------------------------------------------------------------------


def test_the_provider_is_real_and_unknown_names_still_mean_groq(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert factory.llm_provider() == "ollama"
    assert factory.llm_configured()
    assert isinstance(factory.get_llm_client(), OllamaLLMClient)
    monkeypatch.setattr(get_settings(), "llm_provider", "olama")
    assert factory.llm_provider() == "groq"


def test_no_cloud_client_can_be_built() -> None:
    from app.vision.gemini.client import GeminiHydrogenProvider

    for build in (GeminiLLMClient, GroqLLMClient, GeminiHydrogenProvider,
                  lambda: aa._gemini_client_for("gemini-4-hydrogen")):
        with pytest.raises(CloudModelForbiddenError):
            build()


def test_a_kept_gemini_client_is_not_handed_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(aa._CLIENTS, "gemini-4-hydrogen", object())
    with pytest.raises(CloudModelForbiddenError):
        aa._gemini_client_for("gemini-4-hydrogen")


def test_groq_vision_is_refused_even_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.vision.provider import get_vision_provider

    monkeypatch.setattr(get_settings(), "groq_api_key", "gsk_test_placeholder_value_1234567890")
    with pytest.raises(CloudModelForbiddenError):
        get_vision_provider()


def test_ollama_must_be_on_this_computer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ollama_base_url", "https://ollama.example.com")
    with pytest.raises(ValueError, match="this computer"):
        OllamaLLMClient()


async def test_the_general_methods_send_nothing_and_name_the_caller() -> None:
    fake = Fake()
    client = factory.get_llm_client()
    assert await call_groq_structured("long prompt", {}, schema_name="intent") is None
    assert await call_groq_text("long prompt") == ""
    assert await client.vision("p", b"x", {}) is None
    assert fake.sent == []
    places = [r["place"] for r in rows()]
    assert len(places) == 3 and all("test_the_general_methods" in p for p in places)


async def test_health_wants_exactly_the_configured_model() -> None:
    def answer(names: list[str]) -> httpx.MockTransport:
        body = {"models": [{"name": n} for n in names]}
        return httpx.MockTransport(lambda _r: httpx.Response(200, json=body))

    good = await OllamaLLMClient(answer(["qwen3-vl:2b-instruct"])).validate_models()
    other = await OllamaLLMClient(answer(["qwen3-vl:2b"])).validate_models()
    assert (good.status, other.status) == ("ok", "model_unavailable")


# --- The question --------------------------------------------------------------------------------


async def test_a_letter_becomes_a_tap_and_the_request_has_the_agreed_form() -> None:
    fake = Fake("B")
    directive = await decide(run_for("Open the offers"), page(el(0, "Menu"), el(1, "Offers")))
    assert directive["steps"][0]["element_id"] == "e1"
    sent = fake.sent[0]
    assert sent["model"] == "qwen3-vl:2b-instruct" and sent["stream"] is False
    assert sent["options"] == {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 16,
                               "repeat_penalty": 1.0, "presence_penalty": 0.0,
                               "frequency_penalty": 0.0}
    assert sent["format"]["enum"] == ["A", "B", "R", "Z", "N"]
    text = sent["messages"][1]["content"]
    assert "A. Menu (button)\nB. Offers (button)" in text and "e1" not in text
    assert rows()[0]["sure"] == pytest.approx(0.9, abs=0.01)


def test_at_most_twelve_named_items_also_on_a_small_screen() -> None:
    items = [el(i, f"Row {i}") for i in range(18)] + [el(18, None), el(19, "Yoga classes")]
    listed = pick_model.list_items(run_for("Open yoga classes"), page(*items), set())
    assert len(listed) == 12
    assert "Yoga classes" in [i.name for i in listed]
    assert all(i.name for i in listed)


def test_geminis_shortlist_is_unchanged() -> None:
    from app.agent.prompts.sanitization import shortlist_elements

    few = [el(i, None) for i in range(25)]
    assert shortlist_elements(few, goal="x", max_items=12) == few


def test_a_switch_shows_its_state_and_a_twin_is_listed_once() -> None:
    row = el(0, "Wi-Fi")
    inside = el(1, "Wi-Fi", ElementRole.text, clickable=False, clickable_ancestor_id="e0")
    switch = el(2, "Bluetooth", ElementRole.switch, checked=True)
    lines = [i.line() for i in pick_model.list_items(run_for("x"), page(row, inside, switch),
                                                     set())]
    assert lines == ["A. Wi-Fi (button)", "B. Bluetooth (switch, on)"]


def test_another_order_has_the_same_items(monkeypatch: pytest.MonkeyPatch) -> None:
    snap = page(*[el(i, f"Row {i}") for i in range(10)])
    plain = [i.name for i in pick_model.list_items(run_for("x"), snap, set())]
    monkeypatch.setattr(get_settings(), "pick_item_order_seed", 1)
    mixed = [i.name for i in pick_model.list_items(run_for("x"), snap, set())]
    assert mixed != plain and sorted(mixed) == sorted(plain)


# --- What the answers do -------------------------------------------------------------------------


async def test_a_text_field_is_typed_into_with_the_users_words() -> None:
    fake = Fake("A", "lemon rice")
    directive = await decide(run_for("Search for lemon rice"),
                             page(el(0, "Search", ElementRole.edit_text)))
    step = directive["steps"][0]
    assert (step["action"], step["text"]) == ("type_text", "lemon rice")
    assert "What should be typed?" in fake.sent[1]["messages"][1]["content"]


async def test_words_the_user_never_said_are_not_typed() -> None:
    Fake("A", "lemon rice with extra ghee")
    directive = await decide(run_for("Search for lemon rice"),
                             page(el(0, "Search", ElementRole.edit_text)))
    assert (directive["type"], directive["reason_code"]) == ("ACTION_DONE", "target_not_found")
    assert rows()[0]["note"] == "typed_words_not_from_request"


async def test_n_scrolls_when_the_page_goes_on_and_else_says_not_found() -> None:
    Fake("N")
    more = await decide(run_for("Open yoga"), page(el(0, "Rice"), can_scroll_down=True))
    assert more["steps"][0]["action"] == "scroll_down"
    fake = Fake("N")
    end = await decide(run_for("Open yoga"), page(el(0, "Rice")))
    assert end["reason_code"] == "target_not_found" and end["outcome"] != "done"
    assert len(fake.sent) == 1, "the same question is not asked twice"


async def test_done_needs_a_proof_that_the_rules_accept() -> None:
    Fake("Z", "A")
    snap = page(el(0, "Reading list", ElementRole.text, clickable=False), el(1, "Save"))
    assert (await decide(run_for("Open the reading list"), snap))["reason_code"] == "model_done"
    fake = Fake("Z", "N", "B")
    refused = await decide(run_for("Open the reading list"), snap)
    assert refused["steps"][0]["element_id"] == "e1"
    assert "Z" not in fake.sent[2]["format"]["enum"]


async def test_dead_ends_are_not_offered_again() -> None:
    fake = Fake("A")
    await decide(run_for("Open yoga", no_effect=["page|tap|Yoga"] * 2),
                 page(el(0, "Yoga"), el(1, "Yoga classes")))
    assert "A. Yoga classes (button)" in fake.sent[0]["messages"][1]["content"]


async def test_no_answer_ends_the_run_without_another_model() -> None:
    for broken in (httpx.ConnectError("x"), httpx.ReadTimeout("x"), "Q"):
        Fake(broken)
        directive = await decide(run_for("Open yoga"), page(el(0, "Yoga")))
        assert (directive["outcome"], directive["reason_code"]) == ("failed", "model_unavailable")


async def test_the_guide_gets_the_same_pick() -> None:
    Fake("A")
    directive = await decide(run_for("Show me yoga", mode="guide"), page(el(0, "Yoga")))
    assert directive["speech_text"] == "Tap Yoga."


async def test_on_and_off_are_said_only_of_things_that_have_them() -> None:
    fake = Fake("A")
    await decide(run_for("Open yoga"), page(
        el(0, "Yoga", checked=False), el(1, "Sound", ElementRole.switch, checked=False),
        el(2, "Lessons", checked=True)))
    text = fake.sent[0]["messages"][1]["content"]
    assert "A. Yoga (button)" in text and "B. Sound (switch, off)" in text
    assert "C. Lessons (button, on)" in text


async def test_a_field_whose_name_is_a_text_inside_it_is_typed_into() -> None:
    fake = Fake("A", "lemon rice")
    directive = await decide(run_for("Search for lemon rice"), page(
        el(0, None, ElementRole.edit_text),
        el(1, "Search dishes", ElementRole.text, clickable=False, clickable_ancestor_id="e0")))
    assert "A. Search dishes (text field)" in fake.sent[0]["messages"][1]["content"]
    step = directive["steps"][0]
    assert (step["action"], step["element_id"], step["text"]) == ("type_text", "e0", "lemon rice")
