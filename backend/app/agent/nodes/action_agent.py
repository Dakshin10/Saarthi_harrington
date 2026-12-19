"""Action mode agent ("Do it for me"): one decision per screen, cheapest rung first.

Ladder (docs/ACTION_MODE_PLAN.md 1.3b):
1. Intent rung: an Android intent prefills the task (calendar entry, timer). No model call.
2. Recipe rung: a known local recipe's targets are matched on the live screen. No model call.
3. Tree rung: one structured model call names element ids (never coordinates); up to 3 steps.
4. Vision rung: only when the tree is sparse and vision consent is on; the phone grounds the
   described target with /vision/ground and validates the point itself.

Loop discipline: one pending command id at a time, results for other ids are ignored, a step
budget, loop detection on screen signatures, a wall-clock cap, and an UNKNOWN outcome stops the
run. Safety is applied after this node (safety_node) and again on the phone.

Logs carry reason codes, counts and timings only: never screen text, goal text or typed text.
"""
from __future__ import annotations

import inspect
import time
import uuid
from datetime import date
from typing import Any

from app.agent.action_apps import named_app_for
from app.agent.action_intents import match_intent
from app.agent.action_messaging import (
    MessagingMove,
    messaging_next,
    open_picker_step,
    parse_message_goal,
)
from app.agent.action_schemas import (
    MAX_CHUNK_STEPS,
    ActionChunkStep,
    ActionDecision,
    ActionRun,
    WireStep,
)
from app.agent.action_wording import messaging_sentence, step_sentence
from app.agent.nodes.live_agent import _COORDINATE_FORBIDDEN_KEYS
from app.agent.nodes.respond import lint_speech_text
from app.agent.nodes.vision_fallback import is_tree_sparse
from app.agent.prompts.sanitization import (
    UNTRUSTED_DATA_RULE,
    format_compact_snapshot,
    sanitize_untrusted_text,
)
from app.agent.schemas import Element, ScreenSnapshot
from app.agent.spoken_language import language_label
from app.agent.state import SessionState
from app.core.config import get_settings
from app.core.logging import get_logger
from app.nav.fingerprint import compute_fuzzy_fingerprint
from app.safety.policy import is_refused_intent

log = get_logger(__name__)

ACTION_EVENTS = frozenset({"ACTION_START", "ACTION_RESULT", "ACTION_CONTROL"})

_SYSTEM_PREFIX = (
    "You are Saarthi's action agent. You operate an Android phone for an elderly user in India, "
    "one screen at a time, to finish the user's goal.\n"
    "Pick the next action from the current redacted screen. Use ONLY element_id values from the "
    "Elements list. NEVER output coordinates or bounds.\n"
    "Actions: tap, long_press, type_text (element_id of an edit field + text), scroll_up, "
    "scroll_down, back, home, open_app (package), wait, ask_user (question in say, up to 3 "
    "options), done (the goal is visibly complete on this screen).\n"
    "Tap only an element whose own text names the target. If the app you need is not open, use "
    "open_app; never tap a home screen widget to open an app.\n"
    "You may add up to 2 follow-on steps in `then` ONLY when the screen is predictable (for "
    "example: type into a field, then tap Next). Each is re-checked on the phone.\n"
    "Never touch payment, banking, password, PIN or OTP controls. Never press a call button: "
    "calls stop at the dialer and the user presses call. Before sending a message, deleting, "
    "installing or changing security settings, set risk to medium.\n"
    "To message someone: open the app's search, type the person's name, tap the chat whose name "
    "matches, type the message into the message field, then tap Send (risk medium). If several "
    "names match, use ask_user. The user's own chat (\"myself\") is the one marked (You): "
    "search for (You). Never send to a chat whose name you have not seen on screen.\n"
    "If the goal is unclear or a choice is the user's (which contact, which date), use "
    "ask_user. If the tree has no usable element for the target, leave element_id empty and "
    "describe the target in target_description.\n"
    "`say` is one short sentence in the user's language describing what you are doing.\n"
    f"{UNTRUSTED_DATA_RULE}"
)

# Localized messages. ta_mixed is romanized Tamil.
_MSG: dict[str, dict[str, str]] = {
    "done": {
        "en": "Done. Want me to show you how I did that?",
        "ta": "முடிந்தது. நான் எப்படி செய்தேன் என்று காட்டட்டுமா?",
        "ta_mixed": "Mudinjidhu. Naan eppadi senjen-nu kaattattuma?",
        "hi": "हो गया। क्या मैं दिखाऊँ कि मैंने यह कैसे किया?",
        "kn": "ಆಯಿತು. ನಾನು ಇದನ್ನು ಹೇಗೆ ಮಾಡಿದೆ ಎಂದು ತೋರಿಸಲೇ?",
        "te": "అయిపోయింది. నేను ఇది ఎలా చేశానో చూపించనా?",
        "ml": "കഴിഞ്ഞു. ഞാൻ ഇത് എങ്ങനെ ചെയ്തു എന്ന് കാണിക്കട്ടെ?",
    },
    "stopped": {
        "en": "Stopped.",
        "ta": "நிறுத்திவிட்டேன்.",
        "ta_mixed": "Niruthitten.",
        "hi": "रोक दिया।",
        "kn": "ನಿಲ್ಲಿಸಿದೆ.",
        "te": "ఆపేశాను.",
        "ml": "നിർത്തി.",
    },
    "budget": {
        "en": "This is taking too many steps. I stopped so you can check.",
        "ta": "இதற்கு அதிக படிகள் ஆகிறது. நீங்கள் பார்க்க நிறுத்தினேன்.",
        "ta_mixed": "Romba steps aagudhu. Neenga paarkka niruthinen.",
        "hi": "इसमें बहुत कदम लग रहे हैं। आप देख सकें, इसलिए रुक गया।",
        "kn": "ಇದಕ್ಕೆ ತುಂಬಾ ಹಂತಗಳು ಆಗುತ್ತಿವೆ. ನೀವು ನೋಡಲು ನಿಲ್ಲಿಸಿದೆ.",
        "te": "దీనికి చాలా అడుగులు పడుతున్నాయి. మీరు చూడటానికి ఆపాను.",
        "ml": "ഇതിന് ഒരുപാട് ഘട്ടങ്ങൾ വേണ്ടിവരുന്നു. നിങ്ങൾ നോക്കാൻ നിർത്തി.",
    },
    "loop": {
        "en": "The screen is not changing. I stopped so you can check.",
        "ta": "திரை மாறவில்லை. நீங்கள் பார்க்க நிறுத்தினேன்.",
        "ta_mixed": "Screen maaralai. Neenga paarkka niruthinen.",
        "hi": "स्क्रीन नहीं बदल रही। आप देख सकें, इसलिए रुक गया।",
        "kn": "ಪರದೆ ಬದಲಾಗುತ್ತಿಲ್ಲ. ನೀವು ನೋಡಲು ನಿಲ್ಲಿಸಿದೆ.",
        "te": "స్క్రీన్ మారడం లేదు. మీరు చూడటానికి ఆపాను.",
        "ml": "സ്ക്രീൻ മാറുന്നില്ല. നിങ്ങൾ നോക്കാൻ നിർത്തി.",
    },
    "unknown": {
        "en": "I am not sure the last step happened. Please look at the screen.",
        "ta": "கடைசி படி நடந்ததா என்று தெரியவில்லை. திரையைப் பாருங்கள்.",
        "ta_mixed": "Kadaisi step nadandhudha-nu theriyala. Screen-a paarunga.",
        "hi": "पता नहीं आख़िरी कदम हुआ या नहीं। कृपया स्क्रीन देखें।",
        "kn": "ಕೊನೆಯ ಹಂತ ಆಯಿತೇ ಗೊತ್ತಿಲ್ಲ. ದಯವಿಟ್ಟು ಪರದೆ ನೋಡಿ.",
        "te": "చివరి అడుగు జరిగిందో లేదో తెలియదు. దయచేసి స్క్రీన్ చూడండి.",
        "ml": "അവസാന ഘട്ടം നടന്നോ എന്ന് ഉറപ്പില്ല. ദയവായി സ്ക്രീൻ നോക്കൂ.",
    },
    "refused": {
        "en": "I will not do this step. Please do it yourself if you want to.",
        "ta": "இந்த படியை நான் செய்ய மாட்டேன். வேண்டுமானால் நீங்களே செய்யுங்கள்.",
        "ta_mixed": "Indha step naan seiya maatten. Venumna neengale seiyunga.",
        "hi": "यह कदम मैं नहीं करूँगा। चाहें तो आप ख़ुद करें।",
        "kn": "ಈ ಹಂತವನ್ನು ನಾನು ಮಾಡುವುದಿಲ್ಲ. ಬೇಕಿದ್ದರೆ ನೀವೇ ಮಾಡಿ.",
        "te": "ఈ అడుగు నేను చేయను. కావాలంటే మీరే చేయండి.",
        "ml": "ഈ ഘട്ടം ഞാൻ ചെയ്യില്ല. വേണമെങ്കിൽ നിങ്ങൾ തന്നെ ചെയ്യൂ.",
    },
    "call_button": {
        "en": "The number is ready. Press the green call button yourself.",
        "ta": "எண் தயார். பச்சை அழைப்பு பொத்தானை நீங்களே அழுத்துங்கள்.",
        "ta_mixed": "Number ready. Pachai call button-a neengale amukkunga.",
        "hi": "नंबर तैयार है। हरा कॉल बटन आप ख़ुद दबाएँ।",
        "kn": "ನಂಬರ್ ಸಿದ್ಧ. ಹಸಿರು ಕರೆ ಬಟನ್ ನೀವೇ ಒತ್ತಿ.",
        "te": "నంబర్ సిద్ధంగా ఉంది. ఆకుపచ్చ కాల్ బటన్ మీరే నొక్కండి.",
        "ml": "നമ്പർ തയ്യാർ. പച്ച കോൾ ബട്ടൺ നിങ്ങൾ തന്നെ അമർത്തൂ.",
    },
    "denied": {
        "en": "Okay, I did not do it.",
        "ta": "சரி, நான் அதைச் செய்யவில்லை.",
        "ta_mixed": "Sari, naan adha seiyala.",
        "hi": "ठीक है, मैंने यह नहीं किया।",
        "kn": "ಸರಿ, ನಾನು ಅದನ್ನು ಮಾಡಲಿಲ್ಲ.",
        "te": "సరే, నేను అది చేయలేదు.",
        "ml": "ശരി, ഞാൻ അത് ചെയ്തില്ല.",
    },
    "failed": {
        "en": "I could not finish this. Shall I guide you instead?",
        "ta": "இதை என்னால் முடிக்க முடியவில்லை. உங்களுக்கு வழிகாட்டட்டுமா?",
        "ta_mixed": "Idha mudikka mudiyala. Ungalukku vazhi kaattattuma?",
        "hi": "मैं इसे पूरा नहीं कर पाया। क्या मैं आपको रास्ता दिखाऊँ?",
        "kn": "ಇದನ್ನು ಮುಗಿಸಲು ಆಗಲಿಲ್ಲ. ನಿಮಗೆ ದಾರಿ ತೋರಿಸಲೇ?",
        "te": "ఇది పూర్తి చేయలేకపోయాను. మీకు దారి చూపించనా?",
        "ml": "ഇത് പൂർത്തിയാക്കാൻ കഴിഞ്ഞില്ല. പകരം വഴി കാണിക്കട്ടെ?",
    },
    "acting": {
        "en": "Doing it now.",
        "ta": "இப்போது செய்கிறேன்.",
        "ta_mixed": "Ippo seiren.",
        "hi": "अभी करता हूँ।",
        "kn": "ಈಗ ಮಾಡುತ್ತೇನೆ.",
        "te": "ఇప్పుడే చేస్తున్నాను.",
        "ml": "ഇപ്പോൾ ചെയ്യുന്നു.",
    },
    "emergency": {
        "en": "For an emergency, please call 112 yourself now.",
        "ta": "அவசரத்திற்கு, இப்போதே நீங்களே 112-ஐ அழையுங்கள்.",
        "ta_mixed": "Avasaram-na, ippove neengale 112-ai call pannunga.",
        "hi": "आपातकाल में, अभी ख़ुद 112 पर कॉल करें।",
        "kn": "ತುರ್ತು ಸ್ಥಿತಿಯಲ್ಲಿ, ಈಗಲೇ ನೀವೇ 112 ಗೆ ಕರೆ ಮಾಡಿ.",
        "te": "అత్యవసరమైతే, ఇప్పుడే మీరే 112 కి కాల్ చేయండి.",
        "ml": "അടിയന്തരമാണെങ്കിൽ, ഇപ്പോൾ തന്നെ നിങ്ങൾ 112 വിളിക്കൂ.",
    },
    "confirm": {
        "en": "Shall I do this?",
        "ta": "இதைச் செய்யட்டுமா?",
        "ta_mixed": "Idha seiyattuma?",
        "hi": "क्या मैं यह करूँ?",
        "kn": "ಇದನ್ನು ಮಾಡಲೇ?",
        "te": "ఇది చేయనా?",
        "ml": "ഇത് ചെയ്യട്ടെ?",
    },
}

_CHIPS: dict[str, dict[str, list[str]]] = {
    "done": {
        "en": ["Show me how", "No thanks"],
        "ta": ["எப்படி என்று காட்டு", "வேண்டாம்"],
        "ta_mixed": ["Eppadi-nu kaattu", "Vendaam"],
        "hi": ["दिखाओ कैसे", "नहीं, धन्यवाद"],
        "kn": ["ಹೇಗೆ ಎಂದು ತೋರಿಸು", "ಬೇಡ"],
        "te": ["ఎలాగో చూపించు", "వద్దు"],
        "ml": ["എങ്ങനെ എന്ന് കാണിക്കൂ", "വേണ്ട"],
    },
}

_SAVE_LABELS = ("save", "done", "சேமி", "சேமிக்கவும்", "सहेजें", "सेव करें", "ಉಳಿಸಿ", "సేవ్", "സേവ്")


def msg(code: str, language: str) -> str:
    table = _MSG.get(code, _MSG["failed"])
    return table.get(language) or table["en"]


def chips(code: str, language: str) -> list[str]:
    table = _CHIPS.get(code, {})
    return table.get(language) or table.get("en", [])


def _label(el: Element | None) -> str:
    if el is None:
        return ""
    return (el.text or el.desc or "").strip()


def _signature(snap: ScreenSnapshot) -> str:
    return snap.screen_signature or compute_fuzzy_fingerprint(snap.elements)


def _done(run: ActionRun, outcome: str, reason: str, language: str, *,
          speech: str | None = None, chip_list: list[str] | None = None) -> dict[str, Any]:
    run.status = "done" if outcome in ("done", "ask_user") else (
        "stopped" if outcome == "stopped" else "failed"
    )
    run.outcome = outcome
    run.reason_code = reason
    run.pending_command_id = None
    run.pending_steps = []
    text = speech or msg({"done": "done", "stopped": "stopped", "refused": "refused"}.get(
        outcome, "failed"), language)
    teach = outcome == "done" and bool(run.executed)
    log.info(
        "action_run_end",
        outcome=outcome,
        reason=reason,
        steps=run.step_count,
        llm_calls=run.llm_calls,
        rungs=dict(run.rungs),
        ms=round((time.time() - run.started_at) * 1000.0, 1) if run.started_at else None,
    )
    return {
        "action_run": run.model_dump(),
        "phase": "done",
        "directive": {
            "type": "ACTION_DONE",
            "run_id": run.run_id,
            "outcome": outcome,
            "reason_code": reason,
            "speech_text": text,
            "caption_text": text,
            "teach_back_available": teach,
            "chips": chip_list if chip_list is not None else (
                chips("done", language) if teach else []
            ),
        },
    }


def _command(run: ActionRun, snap: ScreenSnapshot, rung: str, steps: list[WireStep],
             speech: str | None = None) -> dict[str, Any]:
    """[speech] is the model's own sentence; other rungs get a sentence made for the step."""
    if speech is None:
        speech = step_sentence(steps[0].model_dump(), run.language) or msg("acting", run.language)
    run.command_seq += 1
    run.pending_command_id = f"{run.run_id}.c{run.command_seq}"
    run.pending_snapshot_id = snap.snapshot_id
    run.pending_steps = [s.model_dump() for s in steps]
    run.pending_rung = rung
    run.pending_requires_confirm = False
    run.status = "awaiting_result"
    run.rungs[rung] = run.rungs.get(rung, 0) + 1
    text = lint_speech_text(speech) if speech else ""
    return {
        "action_run": run.model_dump(),
        "phase": "guiding",
        "directive": {
            "type": "ACT_STEP",
            "run_id": run.run_id,
            "command_id": run.pending_command_id,
            "snapshot_id": snap.snapshot_id,
            "rung": rung,
            "steps": [s.model_dump() for s in steps],
            "requires_confirm": False,
            "reason": None,
            "speech_text": text,
            "caption_text": text,
        },
    }


# --- Rung 1: intent ---------------------------------------------------------------------------


def _today(event: dict[str, Any]) -> date:
    raw = event.get("local_date")
    if isinstance(raw, str):
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            pass
    return date.today()


_EDITOR_WAITS = 2


def _find_save_button(snap: ScreenSnapshot) -> Element | None:
    """The element that says "Save". Samsung's Calendar puts that label inside an unlabelled button:
    the phone presses the button around it, and can still check the label on the live screen."""
    return next((e for e in snap.elements if e.visible and _label(e).lower() in _SAVE_LABELS
                 and (e.clickable or e.clickable_ancestor_id)), None)


# --- Rung 2: recipe ---------------------------------------------------------------------------


def recipe_plan_for(goal: str) -> dict[str, Any] | None:
    """A local recipe plan for a known on/off Settings task, or None. Zero model calls."""
    from app.agent.intent_fidelity import extract_direction
    from app.agent.nodes.plan import _plan_from_recipe
    from app.recipes.loader import find_recipe

    try:
        direction = extract_direction(goal)
    except Exception:
        direction = None
    if direction not in ("on", "off"):
        return None
    recipe = find_recipe([goal], app_package="com.android.settings")
    if recipe is None:
        return None
    plan = _plan_from_recipe(recipe, goal)
    if plan is None:
        return None
    data = plan.model_dump()
    data["_direction"] = direction
    return data


def _matches(el: Element, labels: list[str]) -> bool:
    # Recipe roles are hints written for one OEM; labels decide (exact, case-insensitive).
    lbl = _label(el).lower()
    if not lbl:
        return False
    return any(lbl == str(x).strip().lower() for x in labels if x)


def _switch_in_row(label_el: Element, switches: list[Element]) -> Element | None:
    """The switch on the same row as a label (vertical centre inside the label's row)."""
    top, bottom = label_el.bounds_norm[1], label_el.bounds_norm[3]
    slack = max(0.01, (bottom - top) * 0.5)
    best: tuple[float, Element] | None = None
    label_mid = (top + bottom) / 2
    for sw in switches:
        mid = (sw.bounds_norm[1] + sw.bounds_norm[3]) / 2
        if top - slack <= mid <= bottom + slack:
            dist = abs(mid - label_mid)
            if best is None or dist < best[0]:
                best = (dist, sw)
    return best[1] if best else None


def recipe_next(run: ActionRun, snap: ScreenSnapshot) -> tuple[str, Any] | None:
    """Next recipe step on this screen: ("done", None), ("step", WireStep) or None (miss)."""
    plan = run.recipe_plan or {}
    steps: list[dict[str, Any]] = list(plan.get("steps") or [])
    direction = plan.get("_direction")
    if not steps:
        return None
    # Furthest-forward step whose target is on screen (the screen may skip ahead).
    for idx in range(len(steps) - 1, run.recipe_step - 1, -1):
        spec = steps[idx].get("target_spec") or {}
        labels = [str(x) for x in (spec.get("labels") or [])]
        is_toggle = str(steps[idx].get("action", "")).upper() == "TOGGLE"
        candidates = [el for el in snap.elements if el.visible and _matches(el, labels)]
        candidates.sort(key=lambda e: not e.clickable)
        if is_toggle:
            switches = [el for el in snap.elements if el.visible and el.role.value == "switch"]
            labelled = [el for el in candidates if el.role.value == "switch"]
            if not labelled and candidates:
                paired = _switch_in_row(candidates[0], switches)
                labelled = [paired] if paired is not None else (
                    switches if len(switches) == 1 else []
                )
            if not labelled:
                continue
            sw = labelled[0]
            want = direction == "on"
            if sw.checked is not None and sw.checked == want:
                return ("done", None)
            target = sw if sw.clickable else next(
                (e for e in snap.elements if e.id == sw.clickable_ancestor_id and e.clickable), sw
            )
            run.recipe_step = idx
            return ("step", WireStep(action="tap", element_id=target.id, label=_label(sw)))
        if not candidates:
            continue
        el = candidates[0]
        if not el.clickable:
            anc = next((e for e in snap.elements if e.id == el.clickable_ancestor_id), None)
            if anc is None or not anc.clickable:
                continue
            el_id = anc.id
        else:
            el_id = el.id
        run.recipe_step = idx + 1
        return ("step", WireStep(action="tap", element_id=el_id, label=_label(el)))
    return None


def _in_recipe_app(run: ActionRun, snap: ScreenSnapshot) -> bool:
    return snap.package == (run.recipe_plan or {}).get("app_package")


def recipe_open_step(run: ActionRun) -> WireStep | None:
    plan = run.recipe_plan or {}
    steps = plan.get("steps") or []
    if not steps:
        return None
    assist = steps[0].get("assist") or {}
    if assist.get("type") == "OPEN_SETTINGS" and assist.get("action"):
        return WireStep(action="open_intent", intent={"kind": "OPEN_SETTINGS",
                                                      "action": assist["action"]})
    pkg = assist.get("package") or plan.get("app_package")
    if pkg:
        return WireStep(action="open_app", package=str(pkg))
    return None


# --- Rung 3/4: tree and vision ----------------------------------------------------------------


def _build_prompt(run: ActionRun, snap: ScreenSnapshot, retry_error: str | None) -> str:
    done_lines = [f"{s.get('action')}:{s.get('label', '')[:40]}" for s in run.executed[-5:]]
    steer = [sanitize_untrusted_text(s, max_len=120) for s in run.steering[-3:]]
    sparse = is_tree_sparse(snap)
    err = f"\nPREVIOUS ATTEMPT ERROR: {retry_error}. Fix it." if retry_error else ""
    return (
        f"Goal: {sanitize_untrusted_text(run.goal, max_len=300)}\n"
        f"Language: {language_label(run.language)}\n"
        f"App package: {snap.package}\n"
        f"IME visible: {snap.keyboard_visible} | Can scroll down: {snap.can_scroll_down}\n"
        f"Steps done so far (last 5): {done_lines}\n"
        f"User corrections (latest last): {steer}\n"
        f"Vision available: {sparse and run.vision_consent}\n"
        f"Elements (id|role|text|flags|[l,t,r,b]):\n"
        f"{format_compact_snapshot(snap, goal=run.goal, max_items=40)}"
        f"{err}"
    )


def _gemini_client_for(model: str) -> Any:
    from app.llm.gemini import GeminiLLMClient

    settings = get_settings()
    cached = _CLIENTS.get(model)
    if cached is None:
        cached = GeminiLLMClient(settings=settings.model_copy(update={"gemini_model": model}))
        _CLIENTS[model] = cached
    return cached


_CLIENTS: dict[str, Any] = {}


async def call_action_model(prompt: str, *, timeout_seconds: float | None = None
                            ) -> dict[str, Any] | None:
    """One structured action decision from the configured provider (no provider substitution)."""
    from app.llm.factory import get_llm_client, llm_provider

    settings = get_settings()
    timeout = timeout_seconds or settings.action_step_timeout_seconds
    client: Any
    if llm_provider(settings) == "gemini":
        client = _gemini_client_for(settings.action_step_model or settings.gemini_model)
    else:
        client = get_llm_client()
    try:
        result = await client.structured(
            prompt,
            ActionDecision.model_json_schema(),
            tier="fast",
            timeout_seconds=timeout,
            reasoning_effort="low",
            system_prefix=_SYSTEM_PREFIX,
            schema_name="action_decision",
        )
    except Exception as exc:  # reason code only
        log.info("action_model_error", error_type=type(exc).__name__)
        return None
    return result if isinstance(result, dict) else None


async def _invoke_model(prompt: str) -> dict[str, Any] | None:
    # Looked up at call time so tests can swap in a stub (sync or async).
    result: Any = call_action_model(prompt)
    if inspect.isawaitable(result):
        result = await result
    return result if isinstance(result, dict) else None


# A target with no text cannot be checked by the label rules, and the model may have guessed it.
# A switch and a text field are known by their role.
_UNLABELLED_OK = frozenset({"switch", "checkbox", "radio", "edit_text"})
_NO_LABEL = ("element_id '{}' has no label. Use an element whose text names the target, or "
             "open_app to open an app")


def _resolve_target(
    el_id: str | None, by_id: dict[str, Element]
) -> tuple[Element | None, str | None]:
    if not el_id or el_id not in by_id:
        return None, f"element_id '{el_id}' does not exist on this screen"
    el = by_id[el_id]
    return el, None


def validate_action_decision(
    raw: dict[str, Any] | None, snap: ScreenSnapshot, *, vision_ok: bool
) -> tuple[ActionDecision | None, list[WireStep], str | None]:
    """Strict validation. Returns (decision, wire steps, error). Never trusts coordinates."""
    if raw is None:
        return None, [], "empty or invalid JSON response"
    keys = {k.lower() for k in raw}
    bad = _COORDINATE_FORBIDDEN_KEYS.intersection(keys)
    if bad:
        return None, [], f"coordinates are forbidden: {sorted(bad)}"
    for item in raw.get("then") or []:
        if isinstance(item, dict) and _COORDINATE_FORBIDDEN_KEYS.intersection(
            {k.lower() for k in item}
        ):
            return None, [], "coordinates are forbidden in then"
    try:
        decision = ActionDecision.model_validate(raw)
    except Exception as exc:
        return None, [], f"schema validation error: {type(exc).__name__}"

    by_id = {el.id: el for el in snap.elements}
    if decision.action in ("ask_user", "done"):
        return decision, [], None

    def to_wire(action: str, el_id: str | None, text: str | None, risk: str,
                package: str | None = None) -> tuple[WireStep | None, str | None]:
        if action in ("tap", "long_press"):
            el, err = _resolve_target(el_id, by_id)
            if el is None:
                return None, err
            if not el.clickable:
                anc = by_id.get(el.clickable_ancestor_id or "")
                if anc is None or not anc.clickable:
                    return None, f"element_id '{el_id}' is not clickable"
                if not (_label(el) or _label(anc)):
                    return None, _NO_LABEL.format(el_id)
                return WireStep(action=action, element_id=anc.id, risk=risk,  # type: ignore[arg-type]
                                label=_label(el) or _label(anc)), None
            if not _label(el) and el.role.value not in _UNLABELLED_OK:
                return None, _NO_LABEL.format(el_id)
            return WireStep(action=action, element_id=el.id, risk=risk,  # type: ignore[arg-type]
                            label=_label(el)), None
        if action == "type_text":
            el, err = _resolve_target(el_id, by_id)
            if el is None:
                return None, err
            if el.role.value != "edit_text":
                return None, f"element_id '{el_id}' is not a text field"
            if not text:
                return None, "type_text needs text"
            return WireStep(action="type_text", element_id=el.id, text=text, risk=risk,  # type: ignore[arg-type]
                            label=_label(el)), None
        if action in ("scroll_up", "scroll_down", "back", "home", "wait"):
            return WireStep(action=action, risk=risk), None  # type: ignore[arg-type]
        if action == "open_app":
            if not package:
                return None, "open_app needs package"
            return WireStep(action="open_app", package=package, risk=risk), None  # type: ignore[arg-type]
        return None, f"unsupported action {action}"

    steps: list[WireStep] = []
    if decision.action in ("tap", "long_press") and not decision.element_id:
        if decision.target_description and vision_ok:
            steps.append(WireStep(action="vision_tap", risk=decision.risk,
                                  target_description=decision.target_description,
                                  label=decision.target_description))
            return decision, steps, None
        return None, [], "tap needs an element_id from the Elements list"
    first, err = to_wire(decision.action, decision.element_id, decision.text, decision.risk,
                         decision.package)
    if first is None:
        return None, [], err
    steps.append(first)
    for extra in decision.then[: MAX_CHUNK_STEPS - 1]:
        chunk = ActionChunkStep.model_validate(extra)
        wire, err = to_wire(chunk.action, chunk.element_id, chunk.text, chunk.risk)
        if wire is None:
            break  # keep the valid prefix; the rest is re-planned on the next screen
        steps.append(wire)
    return decision, steps, None


async def _tree_rung(run: ActionRun, snap: ScreenSnapshot) -> dict[str, Any]:
    settings = get_settings()
    vision_ok = is_tree_sparse(snap) and run.vision_consent
    err: str | None = None
    for _attempt in range(2):
        prompt = _build_prompt(run, snap, err)
        started = time.perf_counter()
        raw = await _invoke_model(prompt)
        run.llm_calls += 1
        log.info("action_model_call", ok=raw is not None,
                 ms=round((time.perf_counter() - started) * 1000.0, 1),
                 model=settings.action_step_model or "default")
        decision, steps, err = validate_action_decision(raw, snap, vision_ok=vision_ok)
        if decision is None:
            continue
        if decision.action == "done":
            return _done(run, "done", "model_done", run.language)
        if decision.action == "ask_user":
            q = lint_speech_text(decision.say or msg("failed", run.language))
            return _done(run, "ask_user", "model_ask_user", run.language, speech=q,
                         chip_list=[o for o in decision.options if o.strip()][:3])
        rung = "vision" if steps and steps[0].action == "vision_tap" else "tree"
        return _command(run, snap, rung, steps, decision.say or msg("acting", run.language))
    return _done(run, "failed", "model_invalid", run.language)


# --- The node ---------------------------------------------------------------------------------


def _start_run(state: SessionState, event: dict[str, Any]) -> ActionRun:
    goal = str(event.get("goal") or state.transcript or "").strip()
    language = str(event.get("language") or state.prefs.language or "en")
    return ActionRun(
        run_id=f"run_{uuid.uuid4().hex[:10]}",
        goal=goal,
        language=language,
        vision_consent=bool(event.get("vision_consent")) and bool(state.prefs.visual_fallback),
        started_at=time.time(),
    )


def _messaging_rung(run: ActionRun, snap: ScreenSnapshot, *, first: bool) -> dict[str, Any] | None:
    """Rungs 1 and 2 for "send <message> to <person> on WhatsApp"; None hands over to the model."""
    goal = None if run.messaging_off else parse_message_goal(run.goal)
    if goal is None:
        return None
    if first:
        return _command(run, snap, "intent", [open_picker_step(goal)])
    if run.executed and run.executed[-1].get("label") == "Send":
        again = messaging_next(goal, snap)
        if again is not None and again.step is not None and again.step.label == "Send":
            return _done(run, "failed", "send_not_confirmed", run.language,
                         speech=msg("unknown", run.language))
        return _done(run, "done", "message_sent", run.language,
                     speech=messaging_sentence("sent", run.language, goal.who, to_self=False))
    waits = sum(1 for s in run.executed if s["action"] == "wait")
    move = messaging_next(goal, snap, waits=waits)
    if move is None and snap.package != goal.package and waits < _EDITOR_WAITS:
        move = MessagingMove(WireStep(action="wait"), say="finding")  # WhatsApp is still opening
    if move is None:
        run.messaging_off = True
        log.info("action_messaging_miss", step=run.step_count)
        return None

    def say(code: str) -> str:
        return messaging_sentence(code, run.language, goal.who, to_self=goal.to_self)

    if move.ask is not None:
        return _done(run, "ask_user", move.ask, run.language, speech=say(move.ask), chip_list=[])
    assert move.step is not None
    return _command(run, snap, "recipe", [move.step], say(move.say) if move.say else None)


async def _next_decision(run: ActionRun, snap: ScreenSnapshot, event: dict[str, Any],
                         first: bool) -> dict[str, Any]:
    settings = get_settings()
    # Rung 1: intent (only as the first move of a run).
    if first:
        match = match_intent(run.goal, _today(event), run.language)
        if match is not None:
            if match.question:
                return _done(run, "ask_user", "intent_needs_detail", run.language,
                             speech=match.question, chip_list=match.options)
            run.intent_used = True
            run.intent_kind = match.kind
            run.intent_spec = match.spec
            return _command(run, snap, "intent",
                            [WireStep(action="open_intent", intent=match.spec,
                                      label=str(match.spec.get("title") or match.kind))])
        plan = recipe_plan_for(run.goal)
        if plan is None and (sending := _messaging_rung(run, snap, first=True)) is not None:
            return sending
        app = named_app_for(run.goal) if plan is None else None
        if app is not None and app != snap.package:
            return _command(run, snap, "intent", [WireStep(action="open_app", package=app)])
        if plan is not None:
            run.recipe_plan = plan
            open_step = recipe_open_step(run)
            # Outside the recipe's own app, its labels may match something unrelated (a launcher
            # lists every icon, hidden pages included), so the app is opened first.
            if open_step is not None and not _in_recipe_app(run, snap):
                return _command(run, snap, "recipe", [open_step])
            nxt = recipe_next(run, snap)
            if nxt is not None and nxt[0] == "done":
                return _done(run, "done", "already_satisfied", run.language)
            if nxt is not None and isinstance(nxt[1], WireStep):
                return _command(run, snap, "recipe", [nxt[1]])
            if open_step is not None:
                return _command(run, snap, "recipe", [open_step])
    if not first and (move := _messaging_rung(run, snap, first=False)) is not None:
        return move
    # After an intent opened a prefilled editor: the only step left is Save (confirmed).
    if run.intent_used and not first:
        if run.intent_kind == "SET_TIMER" and run.executed:
            return _done(run, "done", "intent_done", run.language)  # the timer starts itself
        last = run.executed[-1]["action"] if run.executed else ""
        if last == "tap" and run.executed[-1].get("rung") == "intent_save":
            # "Save" is still there: the editor, or its "save or discard?" question, did not close.
            if _find_save_button(snap) is not None:
                return _done(run, "failed", "save_not_confirmed", run.language,
                             speech=msg("unknown", run.language))
            return _done(run, "done", "intent_saved", run.language)
        save = _find_save_button(snap)
        if save is not None:
            cmd = _command(run, snap, "intent",
                           [WireStep(action="tap", element_id=save.id, label=_label(save),
                                     risk="medium")],
                           msg("confirm", run.language))
            run.pending_rung = "intent_save"
            cmd["action_run"] = run.model_dump()
            return cmd
        # The editor opens with an animation: look again before paying for a model call.
        waits = sum(1 for s in run.executed if s["action"] == "wait")
        if waits < _EDITOR_WAITS and len(run.executed) == waits + 1:
            return _command(run, snap, "intent", [WireStep(action="wait")],
                            step_sentence({"action": "open_intent", "intent": run.intent_spec},
                                          run.language))
    # Rung 2: recipe, while it keeps matching the live screen.
    if run.recipe_plan is not None and not first:
        open_step = recipe_open_step(run)
        if open_step is not None and not run.executed and not _in_recipe_app(run, snap):
            return _command(run, snap, "recipe", [open_step])
        nxt = recipe_next(run, snap)
        if nxt is not None and nxt[0] == "done":
            return _done(run, "done", "recipe_complete", run.language)
        if nxt is not None and isinstance(nxt[1], WireStep):
            return _command(run, snap, "recipe", [nxt[1]])
        log.info("action_recipe_miss", step=run.recipe_step)
        run.recipe_plan = None  # fall through to the tree rung for the rest
    if not settings.action_mode_enabled:
        return _done(run, "failed", "action_mode_disabled", run.language)
    return await _tree_rung(run, snap)


async def action_agent_node(state: SessionState) -> dict[str, Any]:
    """Entry for ACTION_START / ACTION_RESULT / ACTION_CONTROL events in action mode."""
    settings = get_settings()
    event = dict(state.action_event or {})
    run = ActionRun.model_validate(state.action_run) if state.action_run else None
    snap = ScreenSnapshot.model_validate(state.snapshot) if state.snapshot else None

    if state.event_type == "ACTION_START":
        run = _start_run(state, event)
        log.info("action_run_start", run_id=run.run_id, has_screen=snap is not None)
        if not run.goal:
            return _done(run, "ask_user", "empty_goal", run.language,
                         speech=msg("failed", run.language))
        if is_refused_intent(run.goal):
            return _done(run, "refused", "refused_intent", run.language)
        if snap is None:
            return _done(run, "failed", "no_screen", run.language)
        run.signatures.append(_signature(snap))
        return await _next_decision(run, snap, event, first=True)

    if run is None:
        return {}
    lang = run.language

    if state.event_type == "ACTION_CONTROL":
        if event.get("run_id") != run.run_id:
            return {}
        command = event.get("command")
        if command == "STOP":
            return _done(run, "stopped", "user_stop", lang)
        if command == "STEER":
            text = str(event.get("text") or "").strip()
            if text:
                run.steering = [*run.steering, text][-3:]
            return {"action_run": run.model_dump()}
        if command == "TEACH_BACK":
            steps = [
                {
                    "label": s.get("label") or s.get("action", ""),
                    "action": s.get("action", "tap"),
                    "speech_text": lint_speech_text(f"Tap {s.get('label')}")
                    if s.get("label") else "",
                    "caption_text": f"Tap {s.get('label')}" if s.get("label") else "",
                }
                for s in run.executed
                if s.get("action") in ("tap", "long_press", "type_text") and s.get("label")
            ]
            return {"directive": {"type": "TEACH_BACK", "run_id": run.run_id, "steps": steps}}
        return {}

    # ACTION_RESULT
    if run.status not in ("awaiting_result", "running"):
        return {}
    if event.get("run_id") != run.run_id or event.get("command_id") != run.pending_command_id:
        log.info("action_result_ignored", reason="stale_command_id")
        return {}
    outcome = event.get("outcome")
    executed = int(event.get("executed") or 0)
    if outcome == "UNKNOWN":
        return _done(run, "failed", "unknown_outcome", lang, speech=msg("unknown", lang))
    if outcome == "REFUSED":
        confirm = event.get("confirm")
        if confirm in ("denied", "timeout"):
            return _done(run, "stopped", f"user_{confirm}", lang, speech=msg("denied", lang))
        why = str(event.get("reason_code") or "unknown")
        # Only the phone's own safety check is a refusal; an app that will not open is a failure.
        ended = "refused" if why.startswith("local_veto") else "failed"
        return _done(run, ended, f"phone_veto:{why}", lang)
    # DONE (possibly a partial chunk) or INVALID (stale / unknown target): record what ran.
    for step in run.pending_steps[:executed]:
        run.executed.append({
            "action": str(step.get("action")),
            "label": str(step.get("label") or "")[:60],
            "rung": str(run.pending_rung or ""),
        })
    run.step_count += executed
    run.pending_command_id = None
    run.status = "running"
    if outcome == "INVALID":
        run.invalid_streak += 1
        if run.invalid_streak >= 3:
            return _done(run, "failed", "invalid_repeated", lang)
    else:
        run.invalid_streak = 0
    if snap is None:
        return _done(run, "failed", "no_screen", lang)
    if run.step_count >= settings.action_step_budget:
        return _done(run, "failed", "step_budget", lang, speech=msg("budget", lang))
    if run.started_at and time.time() - run.started_at > settings.action_run_wall_clock_seconds:
        return _done(run, "failed", "wall_clock", lang, speech=msg("budget", lang))
    sig = _signature(snap)
    run.signatures = [*run.signatures, sig][-10:]
    limit = settings.action_loop_repeat_limit
    if len(run.signatures) >= limit and len(set(run.signatures[-limit:])) == 1:
        return _done(run, "failed", "loop_detected", lang, speech=msg("loop", lang))
    return await _next_decision(run, snap, event, first=False)
