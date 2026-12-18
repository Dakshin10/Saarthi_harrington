"""Pure understanding decision policy (Section 3.2).

Decides whether to start a guide immediately, ask a yes/no confirmation, ask the user
to pick between 2-3 close interpretations, or offer 3 installed-app suggestions.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from app.agent.prompts.messages import get_message
from app.agent.symptoms import Interpretation

PolicyAction = Literal["START", "ASK_YES_NO", "ASK_CHOICE", "SUGGEST_APPS"]

_RISKY_ACTION_RE = re.compile(
    r"\b(?:delete|remove\s+account|erase|reset|uninstall|block|sign\s+out|log\s+out|format)\b"
    r"|डिलीट|मिटा|रीसेट|अनइंस्टॉल|ब्लॉक|साइन\s+आउट"
    r"|நீக்கு|அழி|ரீசெட்|பிளாக்"
    r"|ಅಳಿಸ|ಡಿಲೀಟ್|ರೀಸೆಟ್|ಅನ್‌ಇನ್‌ಸ್ಟಾಲ್|ಬ್ಲಾಕ್"
    r"|తొలగించ|డిలీట్|రీసెట్|అన్‌ఇన్‌స్టాల్|బ్లాక్"
    r"|ഡിലീറ്റ്|മായ്ക്ക|റീസെറ്റ്|അൺഇൻസ്റ്റാൾ|ബ്ലോക്ക്",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class UnderstandingDecision:
    action: PolicyAction
    needs_confirmation: bool
    selected_app: str | None
    selected_goal: str
    chips: list[str]
    prompt_speech: str | None = None
    prompt_caption: str | None = None
    # What each button stands for, so a tap in any language maps back to an app and goal.
    choices: list[dict[str, str]] = field(default_factory=list)


def is_risky_action_text(text: str | None) -> bool:
    return bool(text and _RISKY_ACTION_RE.search(text))


def _default_suggestions(installed_apps: list[dict[str, str]]) -> list[str]:
    labels: list[str] = []
    for item in installed_apps:
        lbl = str(item.get("label") or "").strip()
        if lbl and lbl not in labels:
            labels.append(lbl)
        if len(labels) == 3:
            break
    for fallback in ("WhatsApp", "Settings", "YouTube"):
        if len(labels) >= 3:
            break
        if fallback not in labels:
            labels.append(fallback)
    return labels[:3]


def _neutral_question(language: str, app: str) -> str:
    """"Shall I help you do this [in WhatsApp]?" in the user's own script."""
    with_app = {
        "ta": "{app}-ல் இதைச் செய்ய உதவட்டுமா?",
        "hi": "क्या {app} में यह करने में मदद करूँ?",
        "kn": "{app} ನಲ್ಲಿ ಇದನ್ನು ಮಾಡಲು ಸಹಾಯ ಮಾಡಲೇ?",  # NEEDS NATIVE REVIEW
        "te": "{app} లో ఇది చేయడానికి సహాయం చేయనా?",  # NEEDS NATIVE REVIEW
        "ml": "{app}-ൽ ഇത് ചെയ്യാൻ സഹായിക്കട്ടെ?",  # NEEDS NATIVE REVIEW
    }
    without_app = {
        "ta": "இதைச் செய்ய உதவட்டுமா?",
        "hi": "क्या यह करने में मदद करूँ?",
        "kn": "ಇದನ್ನು ಮಾಡಲು ಸಹಾಯ ಮಾಡಲೇ?",  # NEEDS NATIVE REVIEW
        "te": "ఇది చేయడానికి సహాయం చేయనా?",  # NEEDS NATIVE REVIEW
        "ml": "ഇത് ചെയ്യാൻ സഹായിക്കട്ടെ?",  # NEEDS NATIVE REVIEW
    }
    table = with_app if app else without_app
    return table.get(language, "Shall I help you with this?").format(app=app)


def _yes_no_question(language: str, goal: str, app: str | None) -> str:
    target = app or ""
    if language not in ("en", "ta_mixed") and goal.isascii():
        # The goal is kept in English; inside an Indian-language sentence it is unreadable.
        return _neutral_question(language, target)
    if language == "ta":
        return f"{target}-ல் {goal} செய்யவா?" if target else f"{goal} செய்யவா?"
    if language == "hi":
        return f"क्या आप {target} में {goal} करना चाहते हैं?" if target else f"क्या आप {goal} करना चाहते हैं?"
    if language == "kn":  # NEEDS NATIVE REVIEW
        return f"{target} ನಲ್ಲಿ {goal} ಮಾಡಬೇಕೆ?" if target else f"{goal} ಮಾಡಬೇಕೆ?"
    if language == "te":  # NEEDS NATIVE REVIEW
        return f"{target} లో {goal} చేయాలా?" if target else f"{goal} చేయాలా?"
    if language == "ml":  # NEEDS NATIVE REVIEW
        return f"{target}-ൽ {goal} ചെയ്യണോ?" if target else f"{goal} ചെയ്യണോ?"
    if language == "ta_mixed":
        return f"{target}-la {goal} pannanuma?" if target else f"{goal} pannanuma?"
    if target and target.lower() not in goal.lower():
        return f"Do you want to {goal} in {target}?"
    return f"Do you want to {goal}?"


def decide_understanding(
    interpretations: list[Interpretation],
    *,
    transcript: str,
    goal: str,
    language: str,
    clarifications_asked: int,
    installed_apps: list[dict[str, str]],
    auto_start_confidence: float = 0.75,
    auto_start_margin: float = 0.20,
    clarify_min_confidence: float = 0.45,
) -> UnderstandingDecision:
    ranked = sorted(interpretations, key=lambda item: item.confidence, reverse=True)
    top = ranked[0] if ranked else None
    second = ranked[1] if len(ranked) > 1 else None
    top_conf = top.confidence if top is not None else 0.0
    selected_app = top.app if top is not None else None
    selected_goal = (top.goal if top is not None else goal).strip() or transcript.strip()

    # 1. Risky action (delete, reset, uninstall, block, sign out) -> always ask yes or no.
    if is_risky_action_text(transcript) or is_risky_action_text(selected_goal):
        q = _yes_no_question(language, selected_goal, selected_app)
        return UnderstandingDecision(
            action="ASK_YES_NO",
            needs_confirmation=True,
            selected_app=selected_app,
            selected_goal=selected_goal,
            chips=[],
            prompt_speech=q,
            prompt_caption=q,
        )

    # 2. Best >= auto_start_confidence and clearly ahead of second -> start immediately.
    margin_ok = second is None or (top_conf - second.confidence) >= auto_start_margin
    if top is not None and top_conf >= auto_start_confidence and margin_ok and selected_app:
        return UnderstandingDecision(
            action="START",
            needs_confirmation=False,
            selected_app=selected_app,
            selected_goal=selected_goal,
            chips=[],
        )

    # 3. One clarifying question already asked for this request -> never ask another.
    if clarifications_asked >= 1:
        if top is not None and top_conf >= clarify_min_confidence and selected_app:
            return UnderstandingDecision(
                action="START",
                needs_confirmation=False,
                selected_app=selected_app,
                selected_goal=selected_goal,
                chips=[],
            )
        msg = get_message("ask_what_to_do", language)
        return UnderstandingDecision(
            action="SUGGEST_APPS",
            needs_confirmation=False,
            selected_app=None,
            selected_goal=selected_goal,
            chips=_default_suggestions(installed_apps),
            prompt_speech=msg["speech"],
            prompt_caption=msg["caption"],
        )

    # 4. Two or three close interpretations, best >= clarify_min_confidence -> buttons.
    if len(ranked) >= 2 and top_conf >= clarify_min_confidence:
        close = [
            item for item in ranked[:3]
            if item.confidence >= clarify_min_confidence or (top_conf - item.confidence) < auto_start_margin
        ]
        if len(close) >= 2:
            chips = [item.label.strip() or (item.app or "Option") for item in close[:3]]
            choices = [
                {"label": chip, "app": item.app or "", "goal": item.goal}
                for chip, item in zip(chips, close[:3], strict=True)
            ]
            msg = get_message("ask_which_app", language)
            return UnderstandingDecision(
                action="ASK_CHOICE",
                needs_confirmation=True,
                selected_app=None,
                selected_goal=selected_goal,
                chips=chips,
                choices=choices,
                prompt_speech=msg["speech"],
                prompt_caption=msg["caption"],
            )

    # 5. One interpretation between clarify_min_confidence and auto_start_confidence -> yes/no.
    if top is not None and top_conf >= clarify_min_confidence:
        q = _yes_no_question(language, selected_goal, selected_app)
        return UnderstandingDecision(
            action="ASK_YES_NO",
            needs_confirmation=True,
            selected_app=selected_app,
            selected_goal=selected_goal,
            chips=[],
            prompt_speech=q,
            prompt_caption=q,
        )

    # 6. Below clarify_min_confidence -> "What would you like to do?" with 3 suggestions.
    msg = get_message("ask_what_to_do", language)
    return UnderstandingDecision(
        action="SUGGEST_APPS",
        needs_confirmation=False,
        selected_app=None,
        selected_goal=selected_goal,
        chips=_default_suggestions(installed_apps),
        prompt_speech=msg["speech"],
        prompt_caption=msg["caption"],
    )
