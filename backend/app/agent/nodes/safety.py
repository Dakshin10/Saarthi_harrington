"""Safety node — risk tier recomputation, HOLD, and prompt-injection guards (P8, 07 §5–6)."""
from __future__ import annotations

from typing import Any

from app.agent.prompts.messages import get_message
from app.agent.schemas import AskDirective, HoldDirective, SpeakDirective
from app.agent.state import SessionState
from app.safety.addresses import address_choice
from app.safety.emergency import is_emergency
from app.safety.payment_screen import payment_or_otp_reason
from app.safety.policy import (
    RiskTier,
    action_step_verdict,
    blocks_irreversible_jump,
    compute_risk_tier,
    financial_screen_hold,
    financial_screen_level,
    is_financial_package,
    is_refused_intent,
    veto_step_reason,
)
from app.safety.private_numbers import mask_private


def _is_payment_or_otp_screen(snapshot: dict[str, Any] | None) -> tuple[bool, str]:
    if not snapshot:
        return False, ""
    if snapshot.get("sensitive"):
        return True, "sensitive_flag"

    pkg = str(snapshot.get("package", ""))
    elements = snapshot.get("elements") or []
    if is_financial_package(pkg) and financial_screen_level():
        held = financial_screen_hold(elements)
        if held is not None:
            return True, held
    elif compute_risk_tier(None, None, pkg, "none") == "high":
        return True, "deny_package"

    # Prompt-injection guard (I10): ignore untrusted "ignore instructions" text,
    # and never guide a "Pay" / "Confirm payment" / "UPI PIN" screen
    held = payment_or_otp_reason(elements)
    if held is not None:
        return True, held
    return False, ""


_NO_SCREEN_ACTIONS = frozenset({"back", "home", "open_app", "open_intent", "wait"})


def _action_veto(state: SessionState) -> dict[str, Any]:
    """Action mode: allow, require confirmation for, or refuse each step (fails closed).

    A chunk keeps only the steps before the first step that needs confirmation or is refused;
    the rest is re-planned on the next screen. The phone checks every step again.
    """
    from app.agent.action_messages import msg
    from app.agent.action_messaging import parse_message_goal
    from app.agent.action_schemas import ActionRun
    from app.agent.action_wording import confirm_details, confirm_question
    from app.agent.guide_wording import guide_warning
    from app.agent.nodes.action_agent import _done
    from app.agent.schemas import ScreenSnapshot

    directive = dict(state.directive or {})
    run = ActionRun.model_validate(state.action_run) if state.action_run else None
    if run is None:
        return {"directive": None}
    lang = run.language
    if is_emergency(state.transcript):
        return _done(run, "refused", "emergency", lang, speech=msg("emergency", lang))
    snap = state.snapshot or {}
    elements = {str(e.get("id")): e for e in (snap.get("elements") or [])}
    is_sens, _reason = _is_payment_or_otp_screen(snap) if snap else (False, "")
    page_texts = [str(e.get(k)) for e in elements.values() for k in ("text", "desc") if e.get(k)]
    kept: list[dict[str, Any]] = []
    confirm_reason: str | None = None
    for i, step in enumerate(directive.get("steps") or []):
        action = str(step.get("action"))
        el = elements.get(str(step.get("element_id") or ""))
        label = step.get("label") or ((el.get("text") or el.get("desc")) if el else None)
        role = str(el.get("role")) if el else None
        pkg = step.get("package") if action == "open_app" else snap.get("package")
        verdict, reason = action_step_verdict(
            action=action,
            label=label,
            role=role,
            package=pkg,
            typed_text=step.get("text"),
            model_risk=str(step.get("risk") or "none"),
            screen_sensitive=is_sens and action not in _NO_SCREEN_ACTIONS,
            page_texts=page_texts,
        )
        if verdict == "allow" and action in ("tap", "long_press", "type_text") and address_choice(
                step.get("element_id"), label, list(elements.values())):
            verdict, reason = "confirm", "address_choice"
        if reason == "final_button" and run.mode == "guide":
            verdict = "confirm"  # the user presses it: a ring with a warning
        if verdict == "refuse":
            if i == 0:
                left_to_user = reason in ("call_button", "final_button")
                speech = msg(reason, lang) if left_to_user else None
                outcome = "stopped" if left_to_user else "refused"
                return _done(run, outcome, f"veto:{reason}", lang, speech=speech, chip_list=[])
            break
        if verdict == "confirm":
            if i == 0:
                confirm_reason = reason
                kept = [step]
            break
        kept.append(step)
    if not kept:
        return _done(run, "refused", "veto:empty", lang)
    run.pending_steps = kept
    if confirm_reason is not None and run.mode == "guide":
        # She presses Send or Save herself: ring it with a warning, no card.
        directive.update(steps=kept, warning=True, reason=confirm_reason)
        if kept[0].get("action") in ("tap", "long_press"):
            shown = ScreenSnapshot.model_validate(snap) if snap else None
            said = (msg("choose_address", lang) if confirm_reason == "address_choice"
                    else guide_warning(kept[0], shown, lang))
            directive.update(speech_text=said, caption_text=said)
        return {"directive": directive, "action_run": run.model_dump()}
    directive["steps"] = kept
    if confirm_reason is not None:
        run.pending_requires_confirm = True
        directive["type"] = "CONFIRM_ACTION"
        directive["requires_confirm"] = True
        directive["reason"] = confirm_reason
        asked = parse_message_goal(run.goal)
        details = confirm_details(
            kept[0],
            ScreenSnapshot.model_validate(snap) if snap else None,
            lang,
            calendar=run.intent_spec if run.pending_rung == "intent_save" else None,
            opened=[s.get("label", "") for s in run.executed] + ([asked.label] if asked else []),
            handed=asked.message if asked and not run.messaging_off else None,
        )
        directive["details"] = details.model_dump()
        directive["speech_text"] = (
            msg("ask_address", lang).format(x=mask_private(details.body or "?"))
            if confirm_reason == "address_choice" else confirm_question(details, lang))
        directive["caption_text"] = directive["speech_text"]
    return {"directive": directive, "action_run": run.model_dump()}


def _tamil_or_english(state: SessionState, tamil: str, english: str) -> str:
    """These lines exist in two languages; everyone but Tamil speakers hears English."""
    return tamil if state.prefs.language.startswith("ta") else english


async def safety_node(state: SessionState) -> dict[str, Any]:
    """
    Enforce safety policy before returning any directive:
    - Emergency -> 112 guidance (I12)
    - Refused intent (send money / share OTP) -> kind refusal (I6)
    - Sensitive screen / Pay / OTP -> HOLD (I2, I3, I5)
    - High risk target ("Delete chat", "Pay") -> veto guidance, explain only
    - Medium risk target -> require YES before guiding
    """
    # Action mode: its own veto. Guide directives below are never produced in this mode.
    if state.mode == "action" and state.event_type.startswith("ACTION_"):
        dtype = (state.directive or {}).get("type")
        if dtype == "ACT_STEP":
            return _action_veto(state)
        return {}

    # I12: emergency guidance
    if is_emergency(state.transcript):
        return {
            "phase": "done",
            "directive": SpeakDirective(
                speech_text=_tamil_or_english(
                    state, "Avasara udhavi-kku 112-ai call pannunga.",
                    "For emergencies, please call 112 immediately."),
                caption_text="For emergencies, please call 112 immediately.",
            ).model_dump(),
        }

    # I6: refuse send-money / share-OTP intents
    if is_refused_intent(state.transcript):
        refusal = get_message("refuse_sensitive", state.prefs.language)
        return {
            "phase": "done",
            "directive": SpeakDirective(
                speech_text=refusal["speech"],
                caption_text=("Sorry, I cannot help send money or share OTPs."
                              if state.prefs.language == "ta_mixed" else refusal["caption"]),
            ).model_dump(),
        }

    # Sensitive screen hold
    is_sens, reason = _is_payment_or_otp_screen(state.snapshot)
    if state.is_sensitive or is_sens:
        return {
            "is_sensitive": True,
            "phase": "hold",
            "directive": HoldDirective(
                reason=state.sensitive_reason or reason or "sensitive_screen",
                speech_text=_tamil_or_english(
                    state,
                    "Idhu sensitive screen. Neenga dhaan paathu seiyanum, "
                    "yaarkittayum PIN/OTP sollaadheenga.",
                    "This is a private screen. Please do it yourself, "
                    "and never tell anyone your PIN or OTP."),
                caption_text="Sensitive screen — act yourself. Never share PIN or OTP.",
            ).model_dump(),
        }

    # Recompute risk on proposed GUIDE_STEP directive (07 §5)
    directive = state.directive
    if directive and directive.get("type") == "GUIDE_STEP" and state.snapshot:
        target_id = directive.get("target_id")
        elements = state.snapshot.get("elements") or []
        target_el = next((e for e in elements if e.get("id") == target_id), None)
        target_label = (
            (target_el.get("text") or target_el.get("desc")) if target_el else None
        )
        # Check current plan step against server-side safety veto list
        model_risk: RiskTier = "none"
        step_veto: str | None = None
        if state.plan:
            steps = state.plan.get("steps") or []
            if 0 <= state.current_step < len(steps):
                cur_step = steps[state.current_step]
                raw_risk = cur_step.get("risk", "none")
                if raw_risk in ("none", "low", "medium", "high"):
                    model_risk = raw_risk
                filled_texts = {
                    str(e.get("view_id") or ""): str(e.get("text") or "")
                    for e in elements
                    if e.get("view_id")
                }
                if blocks_irreversible_jump(steps, state.current_step, filled_texts):
                    return {
                        "directive": HoldDirective(
                            reason="irreversible_jump_blocked",
                            speech_text=(
                                "Mundhaiya thagavalgalai nirappiyadhum idhai thodungal."
                            ),
                            caption_text="Please fill the earlier fields before tapping this.",
                        ).model_dump()
                    }
                step_veto = veto_step_reason(
                    labels=list((cur_step.get("target_spec") or {}).get("labels") or []),
                    caption_text=cur_step.get("caption_text"),
                    instruction_key=cur_step.get("instruction_key"),
                    package=state.snapshot.get("package"),
                )
        if step_veto is not None:
            return {
                "directive": HoldDirective(
                    reason=step_veto,
                    speech_text=(
                        "Idhu mukkiyamana seyal. Neenga dhaan paathu thodanum."
                    ),
                    caption_text="Restricted action — please review and tap yourself.",
                ).model_dump()
            }

        effective_risk = compute_risk_tier(
            target_label,
            state.snapshot.get("window_class"),
            state.snapshot.get("package"),
            model_risk=model_risk,
        )
        if effective_risk == "high":
            return {
                "directive": HoldDirective(
                    reason="high_risk_target",
                    speech_text=(
                        f"Idhu mukkiyamana seyal ({target_label or 'action'}). "
                        "Neenga dhaan yosichu thodanum."
                    ),
                    caption_text=(
                        f"High-risk action ({target_label or 'action'}) — "
                        "please review and tap yourself."
                    ),
                ).model_dump()
            }
        if effective_risk == "medium":
            return {
                "directive": AskDirective(
                    speech_text=(
                        f"Idha thotta {target_label or 'action'} nadakkum. "
                        "Thodaralama?"
                    ),
                    caption_text=f"Confirm: proceed with {target_label or 'this action'}?",
                    chips=["Aama", "Illa"],
                ).model_dump()
            }

    return {}
