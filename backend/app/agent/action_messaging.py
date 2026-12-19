"""WhatsApp messages without a model call: "Send <message> to <person> on WhatsApp".

The message is handed to WhatsApp's own "Send to..." list (an Android share), which shows no chat
previews. Then a small recipe: search, pick the person, and Send after the confirm card. It is
strict about the recipient, because a message to the wrong person cannot be taken back:
- only an exact name is picked; no match or two people with the same name ends in a question;
- Send is offered only while WhatsApp's own recipient line shows that person and nobody else.

The phone masks every name on this list except the one the user said, so other contacts never
reach the server. Returns None when the screen is not one it knows, and the model takes over.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from app.agent.action_schemas import WireStep
from app.agent.schemas import Element, ScreenSnapshot

_GOAL = re.compile(
    r"^(?:please\s+)?send\s+(?:a\s+message\s+)?(?:saying\s+)?"
    # A message in quotes may itself contain " to ".
    r"(?:[“\"](?P<quoted>[^“”\"]+)[”\"]|(?P<message>.+?))\s+to\s+(?P<who>.+?)"
    r"\s+(?:on|in|via|through)\s+whats\s?app(?P<business>\s+business)?\s*[.!]?\s*$",
    re.IGNORECASE,
)
_SELF = frozenset({"myself", "me", "my own chat", "you", "(you)", "my chat", "my number"})
SELF_LABEL = "(You)"  # how the phone labels the user's own chat
_HEADER_BOTTOM = 0.14
MASKED = "[chat_row]"  # how the phone sends any message text, the box on this list included


@dataclass(frozen=True)
class MessageGoal:
    who: str
    message: str
    package: str = "com.whatsapp"

    @property
    def to_self(self) -> bool:
        return self.who.lower() in _SELF

    @property
    def query(self) -> str:
        """What to type in the search box."""
        return "You" if self.to_self else self.who

    @property
    def label(self) -> str:
        """The person as the phone labels them."""
        return SELF_LABEL if self.to_self else self.who

    def is_person(self, label: str) -> bool:
        return label.lower() == self.label.lower()


@dataclass(frozen=True)
class MessagingMove:
    """One step to run, or the reason the user has to choose."""

    step: WireStep | None = None
    say: str | None = None
    ask: Literal["which_person", "no_person", "wrong_person"] | None = None


def parse_message_goal(goal: str) -> MessageGoal | None:
    m = _GOAL.match(" ".join(goal.split()))
    if m is None:
        return None
    message = (m.group("quoted") or m.group("message")).strip(" \"'“”")
    who = m.group("who").strip(" \"'“”")
    if not message or not who or message.lower() in ("a message", "message", "a photo", "photo"):
        return None
    package = "com.whatsapp.w4b" if m.group("business") else "com.whatsapp"
    return MessageGoal(who=who[:60], message=message[:300], package=package)


def open_picker_step(goal: MessageGoal) -> WireStep:
    return WireStep(action="open_intent", intent={
        "kind": "SEND_TEXT", "package": goal.package, "text": goal.message})


def _clean(text: str | None) -> str:
    """Label without invisible marks (WhatsApp adds direction marks around names)."""
    raw = "".join(c for c in text or "" if unicodedata.category(c) != "Cf")
    return " ".join(raw.split())


def _label(el: Element) -> str:
    return _clean(el.text) or _clean(el.desc)


def _in_header(el: Element) -> bool:
    return el.bounds_norm[3] <= _HEADER_BOTTOM


def _row_of(el: Element, snap: ScreenSnapshot) -> str:
    """Which row a name is in, to tell one person listed twice from two people."""
    anc = next((e for e in snap.elements if e.id == el.clickable_ancestor_id and e.clickable), None)
    return anc.id if anc and not el.clickable else el.id


def messaging_next(
    goal: MessageGoal, snap: ScreenSnapshot, *, waits: int = 0
) -> MessagingMove | None:
    if snap.package != goal.package:
        return None
    fields = [e for e in snap.elements if e.visible and e.role.value == "edit_text"]
    names = [e for e in snap.elements if e.visible and e.role.value != "edit_text"
             and goal.is_person(_clean(e.text))]

    # Somebody is selected: WhatsApp shows the message, the recipient line and Send together.
    # The phone masks the message box. This list was opened with our own text in it, so a masked box
    # is that text; a box that shows anything else is not.
    draft = next((e for e in fields if not _in_header(e)
                  and _clean(e.text).lower() in (goal.message.lower(), MASKED)), None)
    send = next((e for e in snap.elements if e.clickable and _label(e).lower() == "send"), None)
    if draft is not None and send is not None:
        # A label inside a tappable area carries that area's bounds, so compare bottom edges.
        recipient = [e for e in names if e.bounds_norm[3] >= draft.bounds_norm[3]]
        if not recipient:
            return MessagingMove(ask="wrong_person")  # somebody else, or more than one person
        return MessagingMove(WireStep(action="tap", element_id=send.id, label="Send",
                                      risk="medium"))

    search = next((e for e in fields if _in_header(e)), None)
    if search is not None:
        if _clean(search.text).lower() != goal.query.lower():
            return MessagingMove(WireStep(action="type_text", element_id=search.id,
                                          text=goal.query), say="finding")
        rows = [(e, _row_of(e, snap)) for e in names if not _in_header(e)]
        if not rows:
            if waits < 1:
                return MessagingMove(WireStep(action="wait"), say="finding")  # still loading
            return MessagingMove(ask="no_person")
        if len({target for _, target in rows}) > 1:
            return MessagingMove(ask="which_person")
        # The name itself is pressed, so the phone can check it again on the live screen.
        el = rows[0][0]
        return MessagingMove(WireStep(action="tap", element_id=el.id, label=_clean(el.text)),
                             say="choosing")

    button = next((e for e in snap.elements
                   if e.clickable and _in_header(e) and _label(e).lower() == "search"), None)
    if button is not None:
        return MessagingMove(WireStep(action="tap", element_id=button.id, label="Search"),
                             say="finding")
    return None
