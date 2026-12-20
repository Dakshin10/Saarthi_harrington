"""Guides about one person in WhatsApp, made without a model call.

"Video call my grandson", "Send a photo to Nihil", "Block this number": the steps are always the
same, only the person changes. The name stays what the user said; the phone matches it against the
chat list on its own screen, so no contact name is ever sent here.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Literal

from app.agent.person_names import similar_spellings, spoken_name
from app.agent.schemas import (
    AssistSpec,
    NodeMatcher,
    Plan,
    Postcondition,
    PostconditionAnyOfLabels,
    PostconditionInPlace,
    PostconditionPackage,
    ScrollHint,
    StepSpec,
    TargetContext,
    TargetSpec,
)

WHATSAPP = "com.whatsapp"
Kind = Literal["video_call", "voice_call", "send_photo", "block"]

_ASK = r"^(?:please\s+|can you\s+|could you\s+|help me(?: to)?\s+|i want to\s+|how (?:do i|to)\s+)?"
_WHO = r"(?P<who>[^\W\d_][\w'.-]*(?:\s+[^\W\d_][\w'.-]*){0,3}?)"
_WA = r"(?:\s+(?:on|in|via|through|using|from)\s+(?:my\s+)?whats\s?app)"
_END = r"(?:\s+(?:now|please|maybe))*\s*[.!?]*$"
_VIDEO = r"(?:,?\s+(?:(?:on|by|with|over|through|as|make|do)\s+)?(?:a\s+)?video(?:\s+call)?)"


def _rx(body: str) -> re.Pattern[str]:
    return re.compile(_ASK + body + _END, re.IGNORECASE)


_PATTERNS: tuple[tuple[Kind, re.Pattern[str]], ...] = (
    ("video_call", _rx(rf"(?:(?:make|start|do)\s+)?(?:a\s+)?(?:whats\s?app\s+)?video\s*call"
                       rf"(?:\s+(?:to|with))?\s+{_WHO}{_WA}?")),
    ("video_call", _rx(rf"call\s+{_WHO}{_WA}?{_VIDEO}{_WA}?")),
    ("voice_call", _rx(rf"(?:(?:make|start|do)\s+)?(?:a\s+)?whats\s?app\s+(?:voice\s+)?call"
                       rf"(?:\s+(?:to|with))?\s+{_WHO}")),
    ("voice_call", _rx(rf"(?:voice\s+)?call\s+{_WHO}{_WA}")),
    ("send_photo", _rx(rf"(?:send|share)\s+(?:the|a|my|this|that)?\s*(?:last\s+|latest\s+|new\s+)?"
                       rf"(?:photo|picture|pic|image|selfie)"
                       rf"(?:\s+(?:that\s+)?i(?:\s+have|\s+had|['’]ve)?(?:\s+just)?\s+"
                       rf"(?:took|taken|clicked)(?:\s+(?:just\s+)?now)?)?"
                       rf"(?:\s+from\s+(?:my\s+)?gallery)?\s+(?:to|with)\s+{_WHO}{_WA}?")),
    ("block", _rx(r"block\s+(?:this|that|the|an?)\s+(?:(?:scam|unknown|fake|spam)\s+)?"
                  rf"(?:number|contact|person|sender|chat|scammer|one){_WA}?")),
    ("block", _rx(rf"block\s+{_WHO}{_WA}")),
)
# Words that show the sentence asks for something else.
_NOT_A_NAME = re.compile(
    r"\b(?:and|then|app|whats\s?app|settings?|history|group|telegram|zoom|meet|me|status|"
    r"everyone|notifications?|calls?)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ContactGuide:
    kind: Kind
    who: str | None  # None: the chat that is already open


def match_contact_guide(text: str) -> ContactGuide | None:
    said = " ".join(text.split())
    for kind, pattern in _PATTERNS:
        m = pattern.match(said)
        if m is None:
            continue
        who = spoken_name(m.groupdict().get("who") or "") or None
        if who is not None and _NOT_A_NAME.search(who):
            continue
        return ContactGuide(kind, who)
    return None


def guide_goal(text: str) -> str:
    """The request as Saarthi says it back: "call my grandson" -> "call your grandson"."""
    swaps = {"my": "your", "i": "you", "me": "you"}
    return re.sub(r"\b(?:my|i|me)\b", lambda m: swaps[m.group().lower()],
                  " ".join(text.split()).rstrip(".!? "), flags=re.IGNORECASE)


def _labels(*labels: str) -> PostconditionAnyOfLabels:
    return PostconditionAnyOfLabels(any_of_labels=list(labels), package=WHATSAPP)


def _step(step_id: str, text: str, after: Postcondition, *labels: str, ids: tuple[str, ...] = (),
          position: str | None = None, scroll: bool = False) -> StepSpec:
    # English here; the phone has no other wording for a name that changes with every request.
    return StepSpec(
        step_id=step_id, instruction_key=f"wa_{step_id}", speech_text=text, caption_text=text,
        instructions={"en": text}, instructions_by_lang={"en": text},
        target_spec=TargetSpec(
            labels=list(labels), text_any=list(labels), view_id_hints=list(ids), package=WHATSAPP,
            position_prior=position, scroll_hint=ScrollHint.DOWN if scroll else ScrollHint.NONE),
        expected_after=after)


def _photo_picked() -> Postcondition:
    """WhatsApp does not report a tap on a thumbnail, so its Send button is the proof."""
    return PostconditionInPlace(
        node_state=NodeMatcher(resource_id="com.whatsapp:id/send_media_btn"))


def _chat_menu() -> StepSpec:
    """The three dots of an open chat. The chat list has the same button, so a weak label plus its
    neighbour "Voice call" is used: only together do they reach the phone's threshold. "Three
    dots" and plain "top_right" are avoided, because the phone then takes any menu button."""
    step = _step("menu", "Tap the dots beside the call button, at the top.",
                 _labels("More", "View contact"), "options", position="top_right_region")
    target = step.target_spec.model_copy(
        update={"context": TargetContext(sibling_text_any=["Voice call", "Video call"])})
    return step.model_copy(update={"target_spec": target})


def _open_whatsapp() -> StepSpec:
    step = _step("open", "Open WhatsApp.", PostconditionPackage(package=WHATSAPP), "WhatsApp")
    return step.model_copy(update={
        "target_spec": TargetSpec(labels=["WhatsApp"], package="com.android.launcher"),
        "assist": AssistSpec(type="OPEN_APP", package=WHATSAPP)})


_IN_CALL = ("End call", "Leave call", "Ringing", "Calling", "Turn camera off", "Mute")


def contact_guide_plan(guide: ContactGuide, goal: str) -> Plan:
    steps = [_open_whatsapp()]
    if guide.who is not None:
        # Blocking keeps to the name as it was heard: a similar one could be somebody else.
        others = [] if guide.kind == "block" else similar_spellings(guide.who)
        steps.append(_step(
            "chat", f"Tap {guide.who}.", _labels("Attach", "Voice call", "Video call"), guide.who,
            *others,
            ids=("conversations_row_contact_name",), scroll=True))
    else:  # skipped when that chat is already open
        steps.append(_step(
            "chat", "Open the chat to block.", _labels("Attach", "Voice call"),
            "Unknown number", ids=("conversations_row_contact_name",)))
    if guide.kind in ("video_call", "voice_call"):
        button = "Video call" if guide.kind == "video_call" else "Voice call"
        steps.append(_step("call", f"Tap the {button.lower()} button at the top.",
                           _labels(*_IN_CALL), button, position="top_right"))
    elif guide.kind == "send_photo":
        steps += [
            _step("attach", "Tap the paper clip button.", _labels("Gallery"), "Attach",
                  ids=("input_attach_button",)),
            _step("photo", "Tap the photo you want to send.", _photo_picked(), "Photo",
                  ids=("media_item_view",)),
            _step("send", "Tap the green Send button.", _labels("Attach"), "Send",
                  ids=("send",)),
        ]
    else:
        steps += [
            _chat_menu(),
            _step("more", "Tap More.", _labels("Block"), "More"),
            _step("block", "Tap Block.", _labels("Cancel"), "Block",
                  ids=("menuitem_block_contact",)),
            _step("confirm", "Tap Block once more. This person cannot message you again.",
                  _labels("Unblock", "You blocked this contact"), "Block"),
        ]
    # After a photo is sent the chat looks as it did before, so no screen proves it: this label is
    # never shown, and the phone ends the guide when Send was tapped and the preview closed.
    done = _labels("Photo sent") if guide.kind == "send_photo" else steps[-1].expected_after
    return Plan(
        plan_id=f"plan_{uuid.uuid4().hex[:12]}", recipe_id=f"whatsapp.{guide.kind}.contact",
        plan_version=1, goal=goal, app_package=WHATSAPP, steps=steps,
        completion_check=done, goal_post=done,
        nav_graph_ref=WHATSAPP)
