"""Milestone 2 tests: understanding policy (rows 1-6), symptom fallback, Cause G, EventResponse, and confirm_node."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.agent.nodes.intent import Interpretation, IntentResult, intent_node
from app.agent.nodes.plan import _natural_confirm_text, confirm_node
from app.agent.schemas import EventResponse, Plan, Preferences, SpeakDirective
from app.agent.state import SessionState
from app.agent.symptoms import lookup_symptom_intent
from app.agent.understanding_policy import decide_understanding
from app.recipes.loader import load_all_recipes


def _interp(app: str | None, goal: str, label: str, conf: float) -> Interpretation:
    return Interpretation(app=app, goal=goal, label=label, confidence=conf)


def test_understanding_policy_all_six_rows() -> None:
    # Row 1: Risky action (delete/reset/uninstall/block/sign out) -> ASK_YES_NO even with high confidence
    d1 = decide_understanding(
        [_interp("WhatsApp", "delete chat", "Delete chat", 0.95)],
        transcript="delete my WhatsApp chat",
        goal="delete chat",
        language="en",
        clarifications_asked=0,
        installed_apps=[],
    )
    assert d1.action == "ASK_YES_NO"
    assert d1.needs_confirmation is True

    # Row 2: Best >= 0.75 and margin >= 0.20 -> START with needs_confirmation=False
    d2 = decide_understanding(
        [
            _interp("WhatsApp", "increase font size", "WhatsApp", 0.88),
            _interp("Settings", "increase font size", "Whole phone", 0.55),
        ],
        transcript="whatsapp letters small",
        goal="increase font size",
        language="en",
        clarifications_asked=0,
        installed_apps=[],
    )
    assert d2.action == "START"
    assert d2.needs_confirmation is False
    assert d2.selected_app == "WhatsApp"

    # Row 3a: One clarifying question already asked -> do not ask another; start best if >= 0.45
    d3a = decide_understanding(
        [
            _interp("WhatsApp", "increase font size", "WhatsApp", 0.58),
            _interp("Settings", "increase font size", "Whole phone", 0.52),
        ],
        transcript="WhatsApp",
        goal="increase font size",
        language="en",
        clarifications_asked=1,
        installed_apps=[],
    )
    assert d3a.action == "START"
    assert d3a.selected_app == "WhatsApp"

    # Row 3b: One clarifying question already asked and best < 0.45 -> SUGGEST_APPS (3 suggestions)
    d3b = decide_understanding(
        [_interp("WhatsApp", "something", "WhatsApp", 0.30)],
        transcript="hmm",
        goal="something",
        language="en",
        clarifications_asked=1,
        installed_apps=[{"label": "WhatsApp"}, {"label": "Settings"}, {"label": "YouTube"}],
    )
    assert d3b.action == "SUGGEST_APPS"
    assert len(d3b.chips) == 3

    # Row 4: Two or three close interpretations, best >= 0.45 -> ASK_CHOICE with their labels
    d4 = decide_understanding(
        [
            _interp("WhatsApp", "increase font size", "In WhatsApp", 0.68),
            _interp("Settings", "increase font size", "Whole phone", 0.64),
        ],
        transcript="letters are too small",
        goal="increase font size",
        language="en",
        clarifications_asked=0,
        installed_apps=[],
    )
    assert d4.action == "ASK_CHOICE"
    assert d4.chips == ["In WhatsApp", "Whole phone"]

    # Row 5: One interpretation, 0.45 to 0.75 -> ASK_YES_NO
    d5 = decide_understanding(
        [_interp("WhatsApp", "increase font size", "WhatsApp", 0.62)],
        transcript="maybe bigger letters on whatsapp",
        goal="increase font size",
        language="en",
        clarifications_asked=0,
        installed_apps=[],
    )
    assert d5.action == "ASK_YES_NO"
    assert d5.needs_confirmation is True

    # Row 6: Below 0.45 -> SUGGEST_APPS with 3 installed apps
    d6 = decide_understanding(
        [_interp("Settings", "unknown", "Settings", 0.25)],
        transcript="do something",
        goal="do something",
        language="en",
        clarifications_asked=0,
        installed_apps=[
            {"label": "WhatsApp"},
            {"label": "YouTube"},
            {"label": "Settings"},
            {"label": "Chrome"},
        ],
    )
    assert d6.action == "SUGGEST_APPS"
    assert d6.chips == ["WhatsApp", "YouTube", "Settings"]


@pytest.mark.parametrize(
    ("transcript", "expected_app", "goal_substr"),
    [
        ("I can't hear anything", "Settings", "volume"),
        ("awaaz nahi aa rahi", "Settings", "volume"),
        ("ezhuthu chinnadha irukku whatsapp-la", "WhatsApp", "font"),
        ("phone is very dark", "Settings", "brightness"),
        ("internet not coming", "Settings", "wi-fi"),
        ("too loud", "Settings", "volume"),
        ("ஆவாஸ் இல்லை சத்தம் கேட்கவில்லை", "Settings", "volume"),
        ("अक्षर बहुत छोटे हैं", None, "font"),
    ],
)
def test_symptom_table_fallback_covers_partial_speech(
    transcript: str, expected_app: str | None, goal_substr: str
) -> None:
    res = lookup_symptom_intent(transcript, language="en")
    assert res is not None
    assert res.interpretations
    assert goal_substr in res.interpretations[0].goal.lower()
    if expected_app is not None:
        assert res.interpretations[0].app == expected_app


def test_symptom_table_never_guesses_payment_or_otp() -> None:
    assert lookup_symptom_intent("send 500 rupees", language="en") is None
    assert lookup_symptom_intent("read my otp", language="en") is None
    assert lookup_symptom_intent("delete my whatsapp account", language="en") is None


@pytest.mark.asyncio
async def test_why_no_sound_is_task_while_what_is_bluetooth_stays_question() -> None:
    sound_llm = {
        "intent_class": "task",
        "app": "Settings",
        "goal": "increase volume",
        "ambiguous_app": False,
        "confidence": 0.88,
        "interpretations": [
            {
                "app": "Settings",
                "goal": "increase volume",
                "label": "Volume",
                "confidence": 0.88,
            }
        ],
        "understood_text": "I'll help you increase the volume in Settings.",
        "chips": [],
    }
    with patch("app.agent.nodes.intent.call_groq_structured", new=AsyncMock(return_value=sound_llm)):
        out_sound = await intent_node(
            SessionState(transcript="Why is there no sound", prefs=Preferences(language="en"))
        )
    assert out_sound["intent_class"] == "task"
    assert out_sound["app"] == "Settings"
    assert out_sound["needs_confirmation"] is False

    bt_llm = {
        "intent_class": "how_to_question",
        "app": None,
        "goal": "what is Bluetooth",
        "ambiguous_app": False,
        "confidence": 0.90,
        "interpretations": [],
        "answer_speech": "Bluetooth connects wireless devices like speakers.",
        "answer_caption": "Bluetooth connects wireless devices like speakers.",
        "chips": [],
    }
    with patch("app.agent.nodes.intent.call_groq_structured", new=AsyncMock(return_value=bt_llm)):
        out_bt = await intent_node(
            SessionState(transcript="What is Bluetooth?", prefs=Preferences(language="en"))
        )
    assert out_bt["intent_class"] == "how_to_question"


@pytest.mark.asyncio
async def test_confirm_node_and_event_response_skip_step_count_and_honor_needs_confirmation() -> None:
    for lang in ("en", "ta", "hi", "kn", "te", "ml"):
        txt = _natural_confirm_text(lang, "increase font size", "WhatsApp", 6)
        assert "6" not in txt

    raw = load_all_recipes()["whatsapp.font_size.v2"]
    plan = Plan(
        recipe_id=raw["recipe_id"],
        goal="increase font size",
        app_package=raw["app_package"],
        steps=raw["steps"],
        completion_check=raw["completion_check"],
    ).model_dump()

    # Confident plan: needs_confirmation=False skips CONFIRM_INTENT even when echo_enabled=True
    s_auto = SessionState(
        app="WhatsApp",
        goal="increase font size",
        plan=plan,
        prefs=Preferences(language="en", echo_enabled=True),
        needs_confirmation=False,
        understood_text="I'll help you make the letters bigger in WhatsApp.",
    )
    out_auto = await confirm_node(s_auto)
    assert out_auto["directive"]["type"] != "CONFIRM_INTENT"

    # Explicit confirmation needed: needs_confirmation=True emits CONFIRM_INTENT
    s_confirm = SessionState(
        app="WhatsApp",
        goal="increase font size",
        plan=plan,
        prefs=Preferences(language="en", echo_enabled=True),
        needs_confirmation=True,
        understood_text="Do you want bigger letters in WhatsApp?",
    )
    out_confirm = await confirm_node(s_confirm)
    assert out_confirm["directive"]["type"] == "CONFIRM_INTENT"

    resp = EventResponse(
        event_seq=1,
        directive=SpeakDirective(speech_text="ok", caption_text="ok"),
        needs_confirmation=False,
        understood_text="I'll help you make the letters bigger in WhatsApp.",
    )
    assert resp.needs_confirmation is False
    assert resp.understood_text == "I'll help you make the letters bigger in WhatsApp."
