"""Tests for spoken PII masking before LLM calls (Step 0.2)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from app.agent.nodes.intent import intent_node
from app.agent.prompts.transcript_redact import mask_spoken_pii
from app.agent.state import SessionState


def test_mask_spoken_pii_masks_otp_and_identifiers() -> None:
    assert mask_spoken_pii("my OTP is 123456") == "my OTP is [number]"
    assert mask_spoken_pii("pin is 4321") == "pin is [number]"
    assert mask_spoken_pii("call me on +91 98765 43210") == "call me on [phone]"
    assert mask_spoken_pii("pay raju@okaxis now") == "pay [upi] now"
    assert mask_spoken_pii("card 1234-5678-9012-3456") == "card [card]"


def test_mask_spoken_pii_preserves_public_helplines() -> None:
    assert mask_spoken_pii("call cyber helpline 1930") == "call cyber helpline 1930"
    assert mask_spoken_pii("call ambulance 108 or 112") == "call ambulance 108 or 112"


async def test_intent_masks_spoken_otp_before_llm_and_still_triggers_warning() -> None:
    mock_llm = AsyncMock(
        return_value={
            "intent_class": "chitchat",
            "app": None,
            "goal": None,
            "ambiguous_app": False,
            "chips": [],
            "answer_speech": "Okay",
            "answer_caption": "Okay",
        }
    )
    # 1) "my OTP is 123456" triggers the deterministic scam/OTP warning.
    otp_state = SessionState(session_id="s1", transcript="my OTP is 123456")
    res_otp = await intent_node(otp_state)
    assert res_otp["intent_class"] in ("scam_warning", "unsupported_sensitive")

    # 2) Utterance with 6-digit code that reaches the LLM is masked in the prompt.
    num_state = SessionState(session_id="s2", transcript="check ticket number 123456 on chrome")
    with patch("app.agent.nodes.intent.call_groq_structured", mock_llm):
        await intent_node(num_state)
    assert mock_llm.called
    sent_prompt = mock_llm.call_args.args[0]
    assert "123456" not in sent_prompt
    assert "[number]" in sent_prompt
