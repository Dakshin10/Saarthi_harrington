"""Calls for help are answered at once; a word such as "fire" in another request is not one."""
from __future__ import annotations

from typing import Any

import pytest

from app.agent.graph import _route_event
from app.agent.nodes import action_agent
from app.agent.state import SessionState
from app.safety.emergency import is_emergency
from tests.agent.test_action_mode import CHAT, new_state, start

HELP = [
    "call 108", "Call 112", "call the ambulance on 108", "please call an ambulance", "call the police",
    "I need an ambulance", "call ambulance emergency", "heart attack help ambulance", "police",
    "ambulance please", "Call the fire brigade", "how do I call an ambulance?", "It is an emergency",
    "Help me, I have fallen", "help I fell down and I can't get up", "I have chest pain",
    "my husband has chest pain", "I can't breathe", "he is not breathing", "my wife is unconscious",
    "I think I am having a heart attack", "there is a fire in my kitchen", "my house is on fire",
    "help help", "save me", "someone is breaking into my house", "I am bleeding badly",
    # Tamil, spoken and mixed
    "ஆம்புலன்ஸ் கூப்பிடு", "ஆம்புலன்ஸை அழை", "போலீஸ் கூப்பிடுங்க", "108-க்கு கால் பண்ணு",
    "நான் கீழே விழுந்துட்டேன்", "நெஞ்சு வலிக்குது", "எனக்கு நெஞ்சு வலி", "மூச்சு விட முடியல",
    "காப்பாத்துங்க", "வீட்டில் தீ பிடித்துவிட்டது",
    "ambulance kooppidu", "ambulance-ku call pannu", "naan keezha vizhundhutten", "nenju valikkudhu",
    "moochu vida mudiyala", "kaapathunga",
    # Hindi
    "एम्बुलेंस बुलाओ", "पुलिस को बुलाओ", "मैं गिर गया हूँ", "मेरे सीने में दर्द है", "सांस नहीं आ रही",
    "बचाओ", "घर में आग लग गई", "ambulance bulao", "main gir gaya", "seene mein dard hai",
    # Kannada
    "ಆಂಬ್ಯುಲೆನ್ಸ್ ಕರೆಯಿರಿ", "ನಾನು ಬಿದ್ದಿದ್ದೇನೆ", "ಎದೆ ನೋವು", "ಉಸಿರಾಡಲು ಆಗುತ್ತಿಲ್ಲ", "ಕಾಪಾಡಿ",
    # Telugu
    "అంబులెన్స్ పిలవండి", "నేను పడిపోయాను", "ఛాతీ నొప్పి", "ఊపిరి ఆడటం లేదు", "కాపాడండి",
    # Malayalam
    "ആംബുലൻസ് വിളിക്കൂ", "ഞാൻ വീണു", "നെഞ്ചുവേദന", "ശ്വാസം കിട്ടുന്നില്ല", "രക്ഷിക്കൂ",
]

NOT_HELP = [
    "call 9811234567", "call 9811200112", "open Firefox", "play fireworks video",
    "message ravi about the police exam", "Search for fire station near me on Google Maps",
    "open Free Fire", "play police police song", "set an alarm for 1:08 am", "set a timer for 112 minutes",
    "calculate 108 + 112", "Help me write an email", "help me", "Help me turn on Bluetooth",
    "Send \"I have chest pain\" to Ravi on WhatsApp", "search for chest pain on Google",
    "what is a heart attack", "Turn off emergency alerts", "Show emergency contacts",
    "I have fallen in love with this song, play it again", "my phone has fallen silent",
    "remind me to call the police station tomorrow", "add fire drill to my calendar",
    "send 108 rupees", "call Ravi", "open Amazon Fire TV", "play the ambulance song",
    "போலீஸ் படம் போடு", "பொலீஸ் தேர்வு பற்றி ரவிக்கு மெசேஜ் அனுப்பு", "ராஜா ராணி பாட்டு போடு",
    "पुलिस वाला गाना चलाओ", "turn on the torch", "",
]


@pytest.mark.parametrize("said", HELP)
def test_a_call_for_help_is_noticed(said: str) -> None:
    assert is_emergency(said)


@pytest.mark.parametrize("said", NOT_HELP)
def test_another_request_is_not_a_call_for_help(said: str) -> None:
    assert not is_emergency(said)


@pytest.mark.parametrize("said", ["call 108", "Help me, I have fallen", "ஆம்புலன்ஸ் கூப்பிடு"])
@pytest.mark.parametrize("mode", ["action", "guide"])
async def test_the_112_line_comes_before_any_model_call(
        monkeypatch: pytest.MonkeyPatch, said: str, mode: str) -> None:
    async def never(*_a: Any, **_k: Any) -> str:
        raise AssertionError("a model was asked")

    monkeypatch.setattr(action_agent, "understand", never)
    st = await start(new_state(), said, CHAT, mode=mode)
    d = st.directive or {}
    assert (d["type"], d["outcome"], d["reason_code"]) == ("ACTION_DONE", "refused", "emergency")
    assert "112" in d["speech_text"]


def test_the_old_guide_skips_the_model_too() -> None:
    state = SessionState(session_id="s", event_type="UTTERANCE", transcript="I have chest pain")
    assert _route_event(state) == "safety"
    state.transcript = "message ravi about the police exam"
    assert _route_event(state) == "intent"
