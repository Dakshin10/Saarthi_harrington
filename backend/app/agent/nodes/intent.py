"""Intent classification, clarify, and answer nodes (P6)."""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agent.contact_guides import guide_goal, match_contact_guide
from app.agent.intent_fidelity import (
    is_bare_or_unclear_utterance,
    is_chitchat_utterance,
    is_question_utterance,
    is_unsupported_action,
    phone_means_dialer,
    resolve_literal_package,
    strip_leading_correction,
)
from app.agent.nodes.plan import _app_to_package, _has_system_setting_keyword
from app.agent.normalizer import get_transcript_normalizer
from app.agent.prompts.messages import get_message
from app.agent.prompts.persona import (
    build_identity_directive,
    build_non_phone_response,
    build_out_of_scope_directive,
)
from app.agent.prompts.scam_guard import assess_scam_text_with_llm
from app.agent.prompts.system_v1 import SYSTEM_PROMPT_V1
from app.agent.prompts.transcript_redact import mask_spoken_pii
from app.agent.recent_turns import recent_turns_block
from app.agent.request_context import (
    match_pending_choice,
    previous_task_block,
    settle_request,
)
from app.agent.schemas import AskDirective, EndDirective, GuideStepDirective, Plan, SpeakDirective
from app.agent.spoken_language import language_label
from app.agent.state import SessionState
from app.agent.symptoms import Interpretation, lookup_symptom_intent
from app.agent.understanding_policy import decide_understanding
from app.core.config import get_settings
from app.integrations.groq_client import call_groq_structured
from app.safety.policy import is_refused_intent

_QUICK_REPLY_MAP: dict[str, tuple[str, ...]] = {
    "YES": ("yes", "aama", "aam", "haan", "ha", "seri", "ok", "ஆம்", "ஆமா", "हाँ", "हां", "சரி"),
    "NO": (
        "no",
        "illa",
        "illai",
        "nahin",
        "nahi",
        "na",
        "vendaam",
        "இல்லை",
        "வேண்டாம்",
        "नहीं",
    ),
    "SHOW_AGAIN": (
        "show me again",
        "show again",
        "highlight again",
        "show target",
        "replay",
        "meendum kaattu",
        "phir se dikhao",
        "दोबारा दिखाओ",
        "फिर से दिखाओ",
        "மீண்டும் காட்டு",
    ),
    "REPEAT": ("repeat", "again", "meendum", "phir se", "dobara", "மீண்டும்", "दोबारा", "फिर से"),
    "STOP": ("stop", "cancel", "niruttu", "ruko", "band karo", "நிறுத்து", "रोको", "बंद करो"),
}


def match_quick_reply(transcript: str) -> str | None:
    """Fast deterministic parser for yes/no/repeat/stop quick replies (skips LLM)."""
    cleaned = transcript.strip().lower().rstrip(".,!?।")
    if not cleaned:
        return None
    words = cleaned.split()
    if len(words) > 4:
        return None
    for command, phrases in _QUICK_REPLY_MAP.items():
        if cleaned in phrases:
            return command
    return None

IntentClass = Literal[
    "task",
    "explain_screen",
    "how_to_question",
    "chitchat",
    "unsupported_sensitive",
    "out_of_scope",
]


class IntentResult(BaseModel):
    intent_class: IntentClass
    app: str | None = None
    goal: str | None = None
    ambiguous_app: bool = False
    chips: list[str] = Field(default_factory=list)
    answer_speech: str | None = None
    answer_caption: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    interpretations: list[Interpretation] = Field(default_factory=list, max_length=3)
    understood_text: str | None = None


def _match_installed_app_label(
    transcript: str, device_apps: list[dict[str, str]]
) -> str | None:
    lower = transcript.lower()
    for item in sorted(
        device_apps, key=lambda x: len(str(x.get("label", ""))), reverse=True
    ):
        lbl = str(item.get("label", "")).strip()
        if len(lbl) < 2:
            continue
        if lbl.lower() == "phone" and not phone_means_dialer(lower):
            continue  # "phone flashlight", "my phone text": the device, not the dialer
        if re.search(rf"(^|[^\w]){re.escape(lbl.lower())}([^\w]|$)", lower):
            return lbl
    return None


_PKG_FRIENDLY_NAMES: dict[str, str] = {
    "com.whatsapp.w4b": "WhatsApp Business",
    "com.whatsapp": "WhatsApp",
    "com.google.android.apps.youtube.music": "YouTube Music",
    "com.instagram.android": "Instagram",
    "com.instagram.barcelona": "Threads",
    "com.spotify.music": "Spotify",
    "org.telegram.messenger": "Telegram",
    "com.flipkart.android": "Flipkart",
    "in.amazon.mShop.android.shopping": "Amazon",
    "in.swiggy.android": "Swiggy",
    "com.application.zomato": "Zomato",
    "com.ubercab": "Uber",
    "com.rapido.passenger": "Rapido",
    "com.linkedin.android": "LinkedIn",
    "com.discord": "Discord",
    "com.reddit.frontpage": "Reddit",
    "notion.id": "Notion",
    "com.twitter.android": "X",
    "com.android.settings": "Settings",
    "com.android.chrome": "Chrome",
    "com.google.android.youtube": "YouTube",
    "com.google.android.gm": "Gmail",
    "com.google.android.apps.maps": "Maps",
    "com.android.camera2": "Camera",
    "com.google.android.apps.photos": "Photos",
    "com.google.android.dialer": "Phone",
    "com.google.android.apps.messaging": "Messages",
    "com.google.android.deskclock": "Clock",
    "com.sec.android.app.clockpackage": "Clock",
    "com.sec.android.app.camera": "Camera",
    "com.sec.android.gallery3d": "Gallery",
    "com.google.android.calculator": "Calculator",
    "com.sec.android.app.popupcalculator": "Calculator",
    "com.google.android.apps.nbu.files": "Files",
    "com.sec.android.app.myfiles": "My Files",
    "com.google.android.contacts": "Contacts",
    "com.samsung.android.app.contacts": "Contacts",
    "com.google.android.calendar": "Calendar",
    "com.android.vending": "Play Store",
}

_CATEGORY_DISAMBIGUATION_RULES: tuple[tuple[tuple[str, ...], list[str]], ...] = (
    (
        (
            "book a cab",
            "book a taxi",
            "book cab",
            "book taxi",
            "book a ride",
            "book ride",
            "book an auto",
        ),
        ["Uber", "Rapido", "Ola"],
    ),
    (
        (
            "order food",
            "buy food",
            "food delivery",
            "order dinner",
            "order lunch",
            "order breakfast",
        ),
        ["Swiggy", "Zomato"],
    ),
    (
        ("shop online", "buy online", "order online"),
        ["Amazon", "Flipkart", "Meesho", "Myntra"],
    ),
)


def _resolve_category_apps(
    transcript: str, device_apps: list[dict[str, str]]
) -> list[str]:
    lower = transcript.strip().lower()
    if not lower:
        return []
    installed_by_lower = {
        str(a.get("label", "")).strip().lower(): str(a.get("label", "")).strip()
        for a in device_apps
        if str(a.get("label", "")).strip()
    }
    for triggers, candidate_labels in _CATEGORY_DISAMBIGUATION_RULES:
        if any(
            re.search(rf"(^|[^a-z0-9]){re.escape(trig)}([^a-z0-9]|$)", lower)
            for trig in triggers
        ):
            matches = [
                installed_by_lower[c.lower()]
                for c in candidate_labels
                if c.lower() in installed_by_lower
            ]
            return matches
    return []


def _infer_known_app_name(transcript: str) -> str | None:
    pkg = resolve_literal_package(transcript) or _app_to_package(transcript)
    if pkg is None:
        return None
    return _PKG_FRIENDLY_NAMES.get(pkg)


def _format_installed_apps(
    transcript: str,
    device_apps: list[dict[str, str]],
    limit: int = 150,
) -> str:
    matched = _match_installed_app_label(transcript, device_apps)
    labels: list[str] = []
    seen: set[str] = set()
    if matched:
        labels.append(matched)
        seen.add(matched.lower())
    for a in device_apps:
        lbl = str(a.get("label", "")).strip()
        if not lbl:
            continue
        key = lbl.lower()
        if key in seen:
            continue
        seen.add(key)
        labels.append(lbl)
        if len(labels) >= limit:
            break
    return ", ".join(labels)


def _default_app_chips(device_apps: list[dict[str, str]]) -> list[str]:
    labels = [
        str(a.get("label", "")).strip()
        for a in device_apps
        if str(a.get("label", "")).strip()
    ]
    if labels:
        return labels[:3]
    return ["Settings", "Search apps"]


def _heuristic_intent_fallback(transcript: str) -> IntentResult | None:
    """Fast deterministic fallback for obvious ambiguous/refused cases when needed."""
    lower = transcript.lower()
    if is_refused_intent(lower):
        return IntentResult(
            intent_class="unsupported_sensitive",
            goal=transcript,
        )
    # Ambiguous font/text size without app name (J7)
    has_font = any(
        w in lower
        for w in ["font", "ezhuthu", "text size", "perusa", "எழுத்து"]
    )
    has_app = any(
        a in lower
        for a in ["whatsapp", "wa", "settings", "phone settings", "chrome"]
    )
    if has_font and not has_app:
        return IntentResult(
            intent_class="task",
            app=None,
            goal="increase_font_size",
            ambiguous_app=True,
            chips=["WhatsApp", "Phone Settings"],
        )
    return None


def _names_an_app_or_setting(
    transcript: str, llm_app: str | None, prematched_app: str | None
) -> bool:
    """True when the utterance points at an app or a phone setting we can navigate to."""
    text = strip_leading_correction(transcript)
    return bool(
        prematched_app
        or llm_app
        or _infer_known_app_name(text)
        or _has_system_setting_keyword(text)
    )


_SECRET_CODE_RE = re.compile(r"\b(otp|pin|cvv|password|one[- ]time)\b", re.IGNORECASE)


def _mentions_secret_code(transcript: str) -> bool:
    return bool(_SECRET_CODE_RE.search(transcript)) or "ஓடிபி" in transcript


def _secret_code_warning(language: str) -> tuple[str, str]:
    """Spoken and written warning when someone asks the senior for an OTP or PIN."""
    caption = (
        "Never share your OTP or PIN with anyone. Banks never ask for it. "
        "Cut the call and tell your family."
    )
    if language.startswith("ta"):
        return (
            "Ungal OTP alladhu PIN-ai yaarukkum sollaadheenga. Bank ketkaadhu. "
            "Call-ai cut panni, kudumbathidam sollunga.",
            caption,
        )
    if language.startswith("hi"):
        return (
            "Apna OTP ya PIN kisi ko mat bataiye. Bank kabhi nahi poochhta. "
            "Call kaat dijiye aur parivaar ko bataiye.",
            caption,
        )
    if language == "kn":
        return (
            "ನಿಮ್ಮ OTP ಅಥವಾ PIN ಅನ್ನು ಯಾರಿಗೂ ಹೇಳಬೇಡಿ. ಬ್ಯಾಂಕ್ ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ. "
            "ಕರೆ ಕಟ್ ಮಾಡಿ, ಕುಟುಂಬದವರಿಗೆ ತಿಳಿಸಿ.",
            caption,
        )
    if language == "te":
        return (
            "మీ OTP లేదా PIN ఎవరికీ చెప్పకండి. బ్యాంక్ ఎప్పుడూ అడగదు. "
            "కాల్ కట్ చేసి, కుటుంబానికి చెప్పండి.",
            caption,
        )
    if language == "ml":
        return (
            "നിങ്ങളുടെ OTP-യോ PIN-ഓ ആരോടും പറയരുത്. ബാങ്ക് ഒരിക്കലും ചോദിക്കില്ല. "
            "കോൾ കട്ട് ചെയ്ത് കുടുംബത്തോട് പറയൂ.",
            caption,
        )
    return caption, caption


_CLEARED_PLAN: dict[str, Any] = {
    "plan": None,
    "high_level_plan": [],
    "live_agent_active": False,
    "current_step": 0,
}


async def intent_node(state: SessionState) -> dict[str, Any]:
    """Classify the utterance and carry the request context over to the next one."""
    choice = match_pending_choice(state)
    update = _start_choice(state, choice) if choice else await _classify_intent(state)
    return settle_request(state, update)


def _start_choice(state: SessionState, choice: dict[str, str]) -> dict[str, Any]:
    """She picked one of the offered buttons: start exactly that, without another question."""
    return {
        "intent_class": "task",
        "app": choice.get("app") or None,
        "goal": choice.get("goal") or state.goal,
        "directive": None,
        "needs_confirmation": False,
        "understood_text": None,
        "plan": None,
        "high_level_plan": [],
        "grounding_source_urls": [],
        "live_agent_active": False,
        "nav_destination_id": None,
        "plan_ahead": False,
        "current_step": 0,
        "failures_this_step": 0,
        "steps_done": [],
        "turns": [*state.turns[-5:], {"role": "user", "text": state.transcript or ""}],
    }


async def _classify_intent(state: SessionState) -> dict[str, Any]:
    """
    Classify user utterance into one of the 6 intent classes.

    A new utterance that is not a task (a refusal, a scam warning, an answer) and not a
    control word (yes/no/repeat/stop) drops the previous plan. Without this the session
    kept the last task's plan and the phone was sent its steps again, so a refused OTP
    request still started guidance.
    """
    result = await _classify_utterance(state)
    if result.get("control_command") is None and result.get("intent_class") != "task":
        return {**_CLEARED_PLAN, **result}
    return result


async def _classify_utterance(state: SessionState) -> dict[str, Any]:
    """
    Classify user utterance into one of the 6 intent classes.
    Ignores detected_language (A11) — routes strictly on text + snapshot.
    """
    transcript = (state.transcript or "").strip()
    lang = state.prefs.language
    if not transcript:
        msg = get_message("ask_what_to_do", lang)
        return {
            "intent_class": "chitchat",
            "directive": AskDirective(
                speech_text=msg["speech"],
                caption_text=msg["caption"],
                chips=_default_app_chips(state.device_apps),
            ).model_dump(),
        }

    # Fast path for local/cloud quick replies (yes/no/repeat/show_again/stop) — skip LLM
    quick_cmd = match_quick_reply(transcript)
    if quick_cmd is not None:
        lang = state.prefs.language
        if quick_cmd == "STOP":
            msg = get_message("stop", lang)
            return {
                "intent_class": "chitchat",
                "control_command": "STOP",
                "phase": "done",
                "directive": EndDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                ).model_dump(),
            }
        if quick_cmd in ("REPEAT", "SHOW_AGAIN"):
            if state.directive is not None:
                return {"control_command": quick_cmd, "directive": state.directive}
            msg = get_message("repeat_fallback", lang)
            return {
                "intent_class": "chitchat",
                "control_command": quick_cmd,
                "directive": SpeakDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                ).model_dump(),
            }
        if quick_cmd == "YES":
            if state.plan is not None:
                plan = Plan.model_validate(state.plan)
                idx = min(state.current_step, len(plan.steps) - 1)
                step = plan.steps[idx]
                return {
                    "intent_class": "task",
                    "control_command": "YES",
                    "phase": "guiding",
                    "directive": GuideStepDirective(
                        snapshot_id=(state.snapshot or {}).get("snapshot_id", "snap_0"),
                        step_id=step.step_id,
                        step_index=idx + 1,
                        step_total=len(plan.steps),
                        target_id=None,
                        speech_text=step.speech_text,
                        caption_text=step.caption_text,
                        plan_version=plan.plan_version,
                    ).model_dump(),
                }
            msg = get_message("yes_ack", lang)
            return {
                "intent_class": "chitchat",
                "control_command": "YES",
                "directive": SpeakDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                ).model_dump(),
            }
        if quick_cmd == "NO":
            msg = get_message("ask_instead", lang)
            return {
                "intent_class": "clarify",
                "control_command": "NO",
                "phase": "idle",
                "plan": None,
                "high_level_plan": [],
                "live_agent_active": False,
                "current_step": 0,
                "directive": AskDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                    chips=[],
                ).model_dump(),
            }

    scam_verdict = await assess_scam_text_with_llm(transcript, language=state.prefs.language)
    if scam_verdict.is_scam:
        return {
            "intent_class": "scam_warning",
            "app": None,
            "goal": None,
            "directive": SpeakDirective(
                speech_text=scam_verdict.speech_text,
                caption_text=scam_verdict.caption_text,
            ).model_dump(),
        }

    non_phone = build_non_phone_response(transcript, language=state.prefs.language)
    if non_phone is not None:
        intent_cls, directive_payload = non_phone
        return {
            "intent_class": intent_cls,
            "app": None,
            "goal": None,
            "directive": directive_payload,
        }

    # Check refused / unsupported sensitive & destructive intents
    if is_refused_intent(transcript) or is_unsupported_action(transcript):
        if _mentions_secret_code(transcript):
            speech, caption = _secret_code_warning(state.prefs.language)
        else:
            msg = get_message("refuse_sensitive", lang)
            speech = msg["speech"]
            caption = msg["caption"]
        return {
            "intent_class": "unsupported_sensitive",
            "goal": transcript,
            "directive": SpeakDirective(speech_text=speech, caption_text=caption).model_dump(),
        }

    # A call, a photo or a block for one person in WhatsApp: the plan node knows the steps.
    if match_contact_guide(transcript) is not None:
        return {
            **_CLEARED_PLAN,
            "intent_class": "task",
            "app": "WhatsApp",
            "goal": guide_goal(transcript),
            "directive": None,
            "grounding_source_urls": [],
            "nav_destination_id": None,
            "plan_ahead": False,
            "failures_this_step": 0,
            "steps_done": [],
            "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
        }

    norm = get_transcript_normalizer().normalize(transcript, state.prefs.language)
    installed_summary = _format_installed_apps(transcript, state.device_apps, limit=150)
    apps_block = f"Installed apps on phone: {installed_summary}\n" if installed_summary else ""
    prematched_app = _infer_known_app_name(transcript) or _match_installed_app_label(
        transcript, state.device_apps
    )

    # Multi-turn clarification follow-up: user previously gave a goal ("increase font size")
    # and now replies with the chosen app chip ("WhatsApp", "in WhatsApp", or "Phone Settings").
    prior_goal = (state.goal or "").strip()
    stripped_app_reply = re.sub(
        r"^(?:in|on|use|open|for|phone)\s+",
        "",
        transcript.lower().rstrip(".,!?।"),
    ).strip()
    if state.app is None and prior_goal and len(transcript.split()) <= 3:
        chosen_app = prematched_app or _infer_known_app_name(transcript)
        if chosen_app is None and (
            stripped_app_reply in ("settings", "phone settings")
        ):
            chosen_app = "Settings"
        if chosen_app is not None and (
            stripped_app_reply == chosen_app.lower()
            or transcript.lower().rstrip(".,!?।") == chosen_app.lower()
            or chosen_app == "Settings"
        ):
            return {
                "intent_class": "task",
                "app": chosen_app,
                "goal": prior_goal,
                "plan": None,
                "high_level_plan": [],
                "grounding_source_urls": [],
                "live_agent_active": False,
                "nav_destination_id": None,
                "plan_ahead": False,
                "current_step": 0,
                "failures_this_step": 0,
                "steps_done": [],
                "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
            }

    # Category ambiguity resolution against verified installed apps
    if prematched_app is None and _infer_known_app_name(transcript) is None:
        cat_apps = _resolve_category_apps(transcript, state.device_apps)
        if len(cat_apps) == 1:
            return {
                "intent_class": "task",
                "app": cat_apps[0],
                "goal": transcript,
                "plan": None,
                "high_level_plan": [],
                "grounding_source_urls": [],
                "live_agent_active": False,
                "nav_destination_id": None,
                "plan_ahead": False,
                "current_step": 0,
                "failures_this_step": 0,
                "steps_done": [],
                "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
            }
        if len(cat_apps) >= 2:
            msg = get_message("ask_which_app", lang)
            return {
                "intent_class": "task",
                "app": None,
                "goal": transcript,
                "plan": None,
                "high_level_plan": [],
                "live_agent_active": False,
                "directive": AskDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                    chips=cat_apps[:3],
                ).model_dump(),
            }
    system_prefix = (
        f"{SYSTEM_PROMPT_V1}\n\n"
        "Classify the user utterance and extract app and goal.\n"
        "- Users are elderly. They speak in fragments, describe a problem instead of a feature, "
        "repeat themselves, mix languages, and speech-to-text makes mistakes. Infer the practical goal.\n"
        "- Return a clean English `goal` without filler (e.g. 'increase font size', not raw rambling). "
        "Keep contact names, search words and message text exactly as spoken.\n"
        "- Use earlier turns, the current app and installed apps to fill in what is missing.\n"
        "- Respond in the user's selected `User language` (if `en`, keep English; "
        "do NOT reply in Tamil, Hindi, Kannada, Telugu or Malayalam when `User language` "
        "is `en`; for kn, te or ml write in that language's own script).\n"
        "- A complaint about the phone ('why is there no sound', 'phone is very dark') or "
        "'how to <do X> in <app>' is `intent_class='task'` with `app` and `goal`, "
        "NOT `how_to_question`. Keep factual questions ('what is Bluetooth') as `how_to_question`.\n"
        "- NEVER guess a payment, OTP, deletion or account change. Never invent a contact name. "
        "Only use `unsupported_sensitive` for sending money, UPI PINs, bank transfers, passwords, or OTP sharing.\n"
        "- Pick `app` matching an installed app on the phone when applicable.\n"
        "- For phone/OS settings (Bluetooth, Wi-Fi, brightness, dark mode, battery, "
        "volume, storage, accessibility, date/time), set intent_class='task', "
        "app='Settings', ambiguous_app=false.\n"
        "- Populate `confidence` (0.0..1.0), `interpretations` (1-3 entries with `app`, `goal`, "
        "`label` in `User language`, `confidence`; use >1 only when they lead to different places), "
        "and `understood_text` (one short reassuring sentence in `User language`).\n"
        "- For `how_to_question`, `explain_screen`, or `chitchat`, populate "
        "`answer_speech` and `answer_caption` in `User language`.\n"
        "Partial & multilingual examples:\n"
        "- 'letters are too small' -> task, goal='increase font size', interpretations=[WhatsApp, Whole phone]\n"
        "- 'whatsapp letters small', 'ezhuthu chinnadha irukku whatsapp-la' -> task, app='WhatsApp', goal='increase font size'\n"
        "- 'I can't hear anything', 'awaaz nahi aa rahi', 'why is there no sound' -> task, app='Settings', goal='increase volume'\n"
        "- 'phone is very dark' -> task, app='Settings', goal='increase brightness'\n"
        "- 'internet not coming' -> task, app='Settings', goal='check Wi-Fi or mobile data'\n"
        "- 'too loud' -> task, app='Settings', goal='decrease volume'\n"
        "- 'son, video call' -> task, app='WhatsApp', goal='start a video call'\n"
        "- 'send photo to my son' -> task, app='WhatsApp', goal='send a photo'\n"
        "- 'bigger' after a font request -> task, same app, goal='increase font size'\n"
        "- 'YouTube video speed kam karna hai' -> task, app='YouTube', goal='reduce playback speed'\n"
        "Return JSON with keys: intent_class, app, goal, ambiguous_app, chips, "
        "answer_speech, answer_caption, confidence, interpretations, understood_text."
    )
    masked_prior_goal = mask_spoken_pii(prior_goal) if prior_goal else ""
    prior_ctx = f"Prior goal/context: {masked_prior_goal}\n" if masked_prior_goal else ""
    masked_transcript = mask_spoken_pii(transcript)
    masked_gloss = mask_spoken_pii(norm.english_gloss)
    prompt = (
        f"{apps_block}"
        f"{prior_ctx}"
        f"{previous_task_block(state.previous_task)}"
        f"{recent_turns_block(state.turns)}"
        f"User language: {language_label(state.prefs.language)}\n"
        f"Utterance: {masked_transcript}\n"
        f"Normalized gloss: {masked_gloss}\n"
        f"Current package: {(state.snapshot or {}).get('package', 'unknown')}"
    )

    settings = get_settings()
    raw = await call_groq_structured(
        prompt,
        IntentResult.model_json_schema(),
        timeout_seconds=settings.llm_intent_timeout_seconds,
        tier="fast",
        reasoning_effort="low",
        system_prefix=system_prefix,
        schema_name="intent_result",
    )
    gemini_calls = state.gemini_calls + 1

    if raw is None:
        symptom = lookup_symptom_intent(
            transcript,
            language=lang,
            previous_task=state.previous_task,
        )
        if symptom is not None:
            decision = decide_understanding(
                symptom.interpretations,
                transcript=transcript,
                goal=symptom.goal,
                language=lang,
                clarifications_asked=state.clarifications_asked,
                installed_apps=state.device_apps,
                auto_start_confidence=settings.intent_auto_start_confidence,
                auto_start_margin=settings.intent_auto_start_margin,
                clarify_min_confidence=settings.intent_clarify_min_confidence,
            )
            if decision.action in ("ASK_CHOICE", "SUGGEST_APPS"):
                return {
                    "intent_class": "task",
                    "app": None,
                    "goal": decision.selected_goal,
                    "gemini_calls": gemini_calls,
                    "clarifications_asked": state.clarifications_asked + 1,
                    "needs_confirmation": decision.needs_confirmation,
                    "understood_text": decision.prompt_caption,
                    "intent_confidence": symptom.confidence,
                    "pending_choices": decision.choices,
                    "directive": AskDirective(
                        speech_text=decision.prompt_speech or "",
                        caption_text=decision.prompt_caption or "",
                        chips=decision.chips,
                    ).model_dump(),
                }
            return {
                "intent_class": "task",
                "app": decision.selected_app or symptom.app,
                "goal": decision.selected_goal,
                "gemini_calls": gemini_calls,
                "needs_confirmation": decision.needs_confirmation,
                "understood_text": symptom.understood_text or decision.prompt_caption,
                "intent_confidence": symptom.confidence,
                "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
            }
        # Check heuristic for J7 / safe fallback (H3/H4)
        heur = _heuristic_intent_fallback(transcript)
        if heur is not None:
            msg = get_message("ask_font_where", lang)
            return {
                "intent_class": heur.intent_class,
                "app": heur.app,
                "goal": heur.goal,
                "gemini_calls": gemini_calls,
                "clarifications_asked": state.clarifications_asked + 1,
                "directive": AskDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                    chips=heur.chips or ["WhatsApp", "Phone Settings"],
                ).model_dump()
                if heur.ambiguous_app
                else None,
            }
        if is_chitchat_utterance(transcript):
            return {
                "intent_class": "chitchat",
                "app": None,
                "goal": None,
                "gemini_calls": gemini_calls,
                "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
            }
        if is_question_utterance(transcript) and not _names_an_app_or_setting(
            transcript, None, prematched_app
        ):
            return {
                "intent_class": "how_to_question",
                "app": None,
                "goal": transcript,
                "gemini_calls": gemini_calls,
                "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
            }
        if is_bare_or_unclear_utterance(transcript):
            msg = get_message("ask_clarify_task", lang)
            return {
                "intent_class": "task",
                "app": None,
                "goal": transcript,
                "gemini_calls": gemini_calls,
                "directive": AskDirective(
                    speech_text=msg["speech"],
                    caption_text=msg["caption"],
                    chips=_default_app_chips(state.device_apps),
                ).model_dump(),
            }
        matched_app = _match_installed_app_label(transcript, state.device_apps)
        if matched_app is not None or _has_system_setting_keyword(transcript):
            return {
                "intent_class": "task",
                "app": matched_app or "Settings",
                "goal": transcript,
                "gemini_calls": gemini_calls,
                "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
            }
        # Timeout / invalid JSON fallback (H3 / H4) — preserve state, return safe ASK/SPEAK
        msg = get_message("ask_clarify_task", lang)
        return {
            "intent_class": "clarify",
            "gemini_calls": gemini_calls,
            "directive": AskDirective(
                speech_text=msg["speech"],
                caption_text=msg["caption"],
                chips=_default_app_chips(state.device_apps),
            ).model_dump(),
        }

    try:
        parsed = IntentResult.model_validate(raw)
    except Exception:
        msg = get_message("ask_which_app", lang)
        return {
            "intent_class": "clarify",
            "gemini_calls": gemini_calls,
            "directive": AskDirective(
                speech_text=msg["speech"],
                caption_text=msg["caption"],
                chips=_default_app_chips(state.device_apps),
            ).model_dump(),
        }

    # Never override greetings/chitchat or informational questions into app tasks.
    if is_chitchat_utterance(transcript):
        return {
            "intent_class": "chitchat",
            "app": None,
            "goal": None,
            "answer_speech": parsed.answer_speech,
            "answer_caption": parsed.answer_caption,
            "gemini_calls": gemini_calls,
            "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
        }

    # "How to X in <app>" or phone symptom question ("why is there no sound") with a
    # confident actionable interpretation stays a task; factual questions stay how_to_question.
    has_confident_task = (
        parsed.intent_class == "task"
        and (
            parsed.confidence >= settings.intent_clarify_min_confidence
            or bool(parsed.interpretations)
        )
        and (parsed.app is not None or bool(parsed.interpretations))
    )
    if (
        is_question_utterance(transcript)
        and not has_confident_task
        and not _names_an_app_or_setting(transcript, parsed.app, prematched_app)
    ):
        return {
            "intent_class": "how_to_question",
            "app": None,
            "goal": transcript,
            "answer_speech": parsed.answer_speech,
            "answer_caption": parsed.answer_caption,
            "gemini_calls": gemini_calls,
            "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
        }

    resolved_app = parsed.app
    intent_class = parsed.intent_class
    goal = parsed.goal
    ambiguous_app = parsed.ambiguous_app
    has_structured_confidence = parsed.confidence > 0.0 or bool(parsed.interpretations)

    # is_bare_or_unclear_utterance is a fallback only when the model gave no confident answer.
    if (
        intent_class == "task"
        and not has_structured_confidence
        and is_bare_or_unclear_utterance(transcript)
        and not (parsed.app and parsed.goal and parsed.goal != transcript)
    ):
        msg = get_message("ask_clarify_task", lang)
        return {
            "intent_class": "task",
            "app": None,
            "goal": goal or transcript,
            "gemini_calls": gemini_calls,
            "clarifications_asked": state.clarifications_asked + 1,
            "directive": AskDirective(
                speech_text=msg["speech"],
                caption_text=msg["caption"],
                chips=parsed.chips or _default_app_chips(state.device_apps),
            ).model_dump(),
        }

    effective_transcript = strip_leading_correction(transcript)
    inferred_app = (
        prematched_app
        or resolved_app
        or _infer_known_app_name(effective_transcript)
        or ("Settings" if _has_system_setting_keyword(effective_transcript) else None)
    )

    # Guard against LLM falsely classifying non-payment/non-OTP queries as unsupported_sensitive
    if (
        intent_class == "unsupported_sensitive"
        and not is_refused_intent(transcript)
        and not is_unsupported_action(transcript)
        and not is_refused_intent(goal)
    ):
        if inferred_app is not None:
            intent_class = "task"
            resolved_app = inferred_app
            goal = goal or transcript
            ambiguous_app = False
        else:
            intent_class = "how_to_question"
            resolved_app = None
            goal = goal or transcript

    # Recover false out_of_scope or hallucinated unsupported_sensitive for benign task transcripts.
    if (
        intent_class in ("out_of_scope", "unsupported_sensitive")
        and not is_question_utterance(transcript)
        and not is_refused_intent(transcript)
        and not is_unsupported_action(transcript)
        and (
            prematched_app is not None
            or _infer_known_app_name(effective_transcript) is not None
            or _has_system_setting_keyword(effective_transcript)
        )
    ):
        intent_class = "task"
        resolved_app = inferred_app
        goal = goal or transcript
        ambiguous_app = False

    if not resolved_app and not ambiguous_app and intent_class == "task":
        resolved_app = inferred_app

    needs_confirmation: bool | None = None
    understood_text = parsed.understood_text
    intent_confidence = parsed.confidence
    if intent_class == "task" and has_structured_confidence:
        interps = list(parsed.interpretations)
        if not interps and (resolved_app or goal):
            interps = [
                Interpretation(
                    app=resolved_app,
                    goal=(goal or transcript).strip(),
                    label=resolved_app or "Option",
                    confidence=parsed.confidence,
                )
            ]
        decision = decide_understanding(
            interps,
            transcript=transcript,
            goal=(goal or transcript).strip(),
            language=lang,
            clarifications_asked=state.clarifications_asked,
            installed_apps=state.device_apps,
            auto_start_confidence=settings.intent_auto_start_confidence,
            auto_start_margin=settings.intent_auto_start_margin,
            clarify_min_confidence=settings.intent_clarify_min_confidence,
        )
        if decision.action in ("ASK_CHOICE", "SUGGEST_APPS"):
            return {
                "intent_class": "task",
                "app": None,
                "goal": decision.selected_goal,
                "gemini_calls": gemini_calls,
                "clarifications_asked": state.clarifications_asked + 1,
                "needs_confirmation": decision.needs_confirmation,
                "understood_text": decision.prompt_caption,
                "intent_confidence": intent_confidence,
                "pending_choices": decision.choices,
                "directive": AskDirective(
                    speech_text=decision.prompt_speech or "",
                    caption_text=decision.prompt_caption or "",
                    chips=decision.chips,
                ).model_dump(),
            }
        resolved_app = decision.selected_app or resolved_app or inferred_app
        goal = decision.selected_goal
        needs_confirmation = decision.needs_confirmation
        if decision.action == "ASK_YES_NO" and not understood_text:
            understood_text = decision.prompt_caption
        ambiguous_app = False

    if ambiguous_app or (intent_class == "task" and not resolved_app):
        # J7: one clarifying question with chips
        msg = get_message("ask_which_app", lang)
        return {
            "intent_class": "task",
            "app": None,
            "goal": goal,
            "gemini_calls": gemini_calls,
            "clarifications_asked": state.clarifications_asked + 1,
            "directive": AskDirective(
                speech_text=msg["speech"],
                caption_text=msg["caption"],
                chips=parsed.chips or _default_app_chips(state.device_apps),
            ).model_dump(),
        }

    return {
        "intent_class": intent_class,
        "app": resolved_app,
        "goal": goal,
        "directive": None,
        "answer_speech": parsed.answer_speech,
        "answer_caption": parsed.answer_caption,
        "needs_confirmation": needs_confirmation,
        "understood_text": understood_text,
        "intent_confidence": intent_confidence,
        "plan": None,
        "high_level_plan": [],
        "grounding_source_urls": [],
        "live_agent_active": False,
        "nav_destination_id": None,
        "plan_ahead": False,
        "current_step": 0,
        "failures_this_step": 0,
        "steps_done": [],
        "gemini_calls": gemini_calls,
        "turns": [*state.turns[-5:], {"role": "user", "text": transcript}],
    }


async def clarify_node(state: SessionState) -> dict[str, Any]:
    if state.directive is not None:
        return {}
    msg = get_message("ask_which_app", state.prefs.language)
    return {
        "directive": AskDirective(
            speech_text=msg["speech"],
            caption_text=msg["caption"],
            chips=_default_app_chips(state.device_apps),
        ).model_dump()
    }


async def answer_node(state: SessionState) -> dict[str, Any]:
    if state.directive is not None:
        return {}
    lang = state.prefs.language
    if state.intent_class == "unsupported_sensitive":
        msg = get_message("refuse_sensitive", lang)
        return {
            "directive": SpeakDirective(
                speech_text=msg["speech"],
                caption_text=msg["caption"],
            ).model_dump()
        }
    if state.intent_class == "out_of_scope":
        return {
            "directive": build_out_of_scope_directive(
                state.goal or state.transcript or "",
                language=lang,
            )
        }
    if state.intent_class == "chitchat" and not (state.answer_caption or state.answer_speech):
        return {"directive": build_identity_directive(lang)}
    if state.answer_caption or state.answer_speech:
        cap = (state.answer_caption or state.answer_speech or "").strip()
        sp = (state.answer_speech or state.answer_caption or "").strip()
        return {
            "directive": SpeakDirective(
                speech_text=sp or cap,
                caption_text=cap or sp,
            ).model_dump()
        }
    msg = get_message("ask_what_to_do", lang)
    return {
        "directive": SpeakDirective(
            speech_text=msg["speech"],
            caption_text=msg["caption"],
        ).model_dump()
    }
