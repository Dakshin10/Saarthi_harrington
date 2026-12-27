"""Understands a naturally worded request before action mode starts working on it.

The rungs of action mode know plain commands ("Turn on dark mode"). People say "this screen hurts my
eyes at night". When no rung knows the user's own words, one model call restates them as one plain
command. The result is only a better-worded goal: it goes through the same rungs, refusals and
confirmations as a typed one.

A restatement is dropped, and the user's own words are used, when the model fails or when it:
- flips on and off;
- writes a message, or names a person, that the user did not say;
- dials a number that the user did not say;
- leaves a form unfilled, or sends the whole request as the message.
"""
from __future__ import annotations

import asyncio
import re
import unicodedata
from collections.abc import Coroutine
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.agent import decision_cache
from app.agent.action_apps import media_app_for
from app.agent.action_email import (
    invents_a_number,
    is_email_request,
    without_guessed_address,
)
from app.agent.action_lookups import match_dial
from app.agent.action_messaging import parse_message_goal
from app.agent.action_settings import match_setting
from app.agent.intent_fidelity import extract_direction
from app.agent.prompts.sanitization import UNTRUSTED_DATA_RULE, sanitize_untrusted_text
from app.agent.search_proof import loses_the_words, search_subject
from app.agent.spoken_language import language_label
from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm import cost_ledger

log = get_logger(__name__)

MAX_REQUEST = 300
MAX_COMMAND = 300
MAX_EMAIL_COMMAND = 1500  # an email with its text
_PLACEHOLDER = re.compile(r"<[^>]*>|\b(?:APP|WORDS|TITLE|NUMBER|MESSAGE|PERSON)\b")
_OPPOSITE = {"on": "off", "off": "on"}

UNDERSTAND_PREFIX = (
    "You turn what an elderly phone user in India says into one plain English command for an "
    "Android phone. The user may speak English, Tamil, Hindi, Kannada, Telugu or Malayalam, mix "
    "languages, describe a problem instead of a task, ramble, or be misheard by speech "
    "recognition. Work out what they want to happen on the phone.\n"
    "Use one of these forms when it fits (words in <> are filled from what the user said):\n"
    "- Turn on <setting> / Turn off <setting>: Wi-Fi, Bluetooth, location, do not disturb, auto "
    "rotate, dark mode, battery saver, eye comfort shield, keyboard sound or flashlight\n"
    "- Show storage / Show battery\n"
    "- Set an alarm for <time, like 6:30 am>\n"
    "- Set a timer for <length, like 10 minutes>\n"
    "- Add <title> to my calendar on <date, like 24 December> at <time, like 5 pm>\n"
    "- Make the text bigger / Make the text smaller\n"
    "- Make the screen brighter / Make the screen dimmer\n"
    "- Make the ringtone louder / Make the ringtone quieter\n"
    "- Change the ringtone / Show the Android version\n"
    "- Open <app name>, with the plain name: Photos, Contacts, Notes, Camera, Messages, Files\n"
    "- Search for <words> on YouTube / Google Maps / Play Store / Google\n"
    "- Send \"<message>\" to <person> on WhatsApp\n"
    "- Call <number>\n"
    "- Write an email to <address> with the subject \"<subject>\" saying \"<message>\"\n"
    "- Calculate <sum, like 12 * 5>\n"
    "Otherwise write one short command that says the result they want, for example "
    "\"Change the wallpaper in Settings\".\n"
    "When the user describes a problem, command the setting that fixes it: eyes hurt at night = "
    "turn on dark mode; wants silence or no calls = turn on do not disturb; screen keeps turning "
    "= turn off auto rotate; battery running out = turn on battery saver.\n"
    "Rules:\n"
    "- Keep every name, number, date, app and search word the user gave. Add none.\n"
    "- Copy the message and the person exactly as the user said them, in the user's own script. "
    "Never translate, correct or complete a message. The message is only what the other person "
    "should read: \"tell amma I will be late\" is "
    "Send \"I will be late\" to amma on WhatsApp. "
    "If the words to send are not said directly (\"ask ravi if he has eaten\"), write: "
    "Message ravi on WhatsApp and ask if he has eaten.\n"
    "- Only for an email you may word the subject and the message yourself: short and polite, in the "
    "language the user wants, using only what the user said. No other facts, no made-up name to sign "
    "with, no double quotes inside. Write the address only if the user said it (\"ravi at example "
    "dot com\" is ravi@example.com); for a name alone write the name. If they did not say what the "
    "email is about, write only: Write an email.\n"
    "- If no app is named for a message, use WhatsApp. If no app is named for a video or a song, "
    "use YouTube; for a place or a route, Google Maps; for an app to install, Play Store; "
    "for a fact, Google.\n"
    "- A question about a setting (\"is my Bluetooth on?\") stays a question: \"Show Bluetooth "
    "settings\". Never turn something on or off that the user did not ask to change.\n"
    "- If a needed detail is missing (which time, which person, what message), still write the "
    "command without it. Never make up a detail.\n"
    "- Evening and night times are pm, morning times are am: \"evening 5\" is 5 pm.\n"
    "- If you cannot tell what they want, set command to an empty string.\n"
    f"{UNTRUSTED_DATA_RULE}"
)


class Understanding(BaseModel):
    """The model's answer."""

    model_config = ConfigDict(extra="ignore")

    command: str = Field(default="", max_length=MAX_EMAIL_COMMAND)

    @model_validator(mode="after")
    def _only_an_email_is_long(self) -> Understanding:
        if len(self.command) > MAX_COMMAND and not is_email_request(self.command):
            raise ValueError("command too long")
        return self


async def call_understanding(prompt: str) -> dict[str, Any] | None:
    """One small structured call to the configured provider. None on any failure."""
    from app.llm.factory import get_llm_client

    try:
        result = await get_llm_client().structured(
            prompt,
            Understanding.model_json_schema(),
            tier="fast",
            timeout_seconds=get_settings().action_understand_timeout_seconds,
            reasoning_effort="low",
            system_prefix=UNDERSTAND_PREFIX,
            schema_name="action_understanding",
        )
    except Exception as exc:  # reason code only: the request text is private
        log.info("action_understand_error", error_type=type(exc).__name__)
        return None
    return result if isinstance(result, dict) else None


def plain_words(text: str) -> str:
    """Lower case letters and digits only, so quotes and punctuation do not matter."""
    folded = unicodedata.normalize("NFC", text).casefold()
    kept = "".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " "
                   for c in folded)
    return " ".join(kept.split())


_plain = plain_words


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


_NAMES_A_BUTTON = re.compile(r"\b(?:tap|press|click|touch)\b", re.IGNORECASE)
_PLAIN_SWITCH = re.compile(r"(?:please )?(?:turn|switch) (?:on|off) (?P<name>.+)")
_MIN_WORD = 3


def _names_another_setting(spoken: str, command: str) -> bool:
    """"Turn on eye comfort shield" already names its setting: it is not a wish for dark mode."""
    plain = _PLAIN_SWITCH.fullmatch(_plain(spoken))
    goal = match_setting(command)
    if plain is None or goal is None:
        return False
    said = plain.group("name")
    joined = said.replace(" ", "")
    words = {w for phrase in goal.topic.phrases for w in _plain(phrase).split()
             if len(w) >= _MIN_WORD and w not in ("mode", "not")}
    return not any(word in said.split() or word in joined for word in words)


def unfaithful(spoken: str, command: str) -> str | None:
    """Why [command] may not stand in for what the user said, or None when it may."""
    if _PLACEHOLDER.search(command):
        return "placeholder"
    asked, got = extract_direction(spoken), extract_direction(command)
    if asked in _OPPOSITE and got == _OPPOSITE[asked]:
        return "direction_flipped"
    if asked in _OPPOSITE and got not in _OPPOSITE and match_setting(command) is not None:
        return "direction_lost"  # opening the page would be called done
    if invents_a_number(spoken, command):
        return "number_changed"
    if is_email_request(command) and _NAMES_A_BUTTON.search(spoken):
        return "other_request"  # "Open Gmail and tap Compose" says what to do
    if is_email_request(command):
        return None  # nothing below is about an email's own words
    if media_app_for(spoken) is not None and media_app_for(command) != media_app_for(spoken):
        return "other_app"
    if _names_another_setting(spoken, command):
        return "other_setting"
    message = parse_message_goal(command)
    if message is not None:
        said = _plain(spoken)
        if _plain(message.message) not in said:
            return "message_changed"
        if _plain(message.who) in _plain(message.message) and _plain(message.message) in (
                said, said.removesuffix(" on whatsapp")):
            return "message_is_the_request"  # "tell amma ..." itself would be sent to amma
        # A name in another script ("அம்மாவுக்கு") cannot be compared; the Send question shows it.
        if spoken.isascii() and not message.to_self and _plain(message.who) not in said:
            return "person_changed"
    asked_for, kept = search_subject(spoken), search_subject(command)
    if asked_for and kept and loses_the_words(spoken, kept):
        return "search_words_lost"
    dial = match_dial(command)
    if dial is not None and _digits(str(dial["number"])) not in _digits(spoken):
        return "number_changed"
    return None


async def understand(spoken: str, language: str) -> str:
    """One plain command for [spoken], or [spoken] itself when there is no safe restatement."""
    prompt = (f"Language: {language_label(language)}\n"
              f"The user said: {sanitize_untrusted_text(spoken, max_len=MAX_REQUEST)}")
    session = cost_ledger.scope().get("session_ref")
    with cost_ledger.decision("understanding"):
        raw, _ = await decision_cache.ask_once(
            decision_cache.key(f"understand:{session}", prompt),
            lambda: call_understanding(prompt),
            seconds=_REMEMBERED_SECONDS if session else 0.0,
            keep=lambda answer: bool(str(answer.get("command") or "").strip()))
    try:
        command = " ".join(Understanding.model_validate(raw or {}).command.split())
    except ValidationError:
        command = ""
    command = without_guessed_address(spoken, command)
    reason = "no_answer" if not command else unfaithful(spoken, command)
    log.info("action_understood", used=reason is None, reason=reason or "ok")
    return spoken if reason is not None else command


_PLAIN_VERB = re.compile(r"(?:please )?(?:search|find|look for|show me|show|open)\b", re.IGNORECASE)
_FIRST_PERSON = re.compile(r"\b(?:my|me|mine|i|we|our|it|this|that|these|those|he|she|they|him|her|"
                           r"them|someone|something|one)\b", re.IGNORECASE)
# These have fixed ways that need the request in one fixed form, or details that may be missing.
_OWN_FORM = re.compile(
    r"\b(?:messages?|e-?mails?|mail|gmail|call|dial|alarm|timer|reminder|calendar|event|note|settings?|"
    r"turn|switch|ringtone|wallpaper|weather|route|book|ride|cab|uber|rapido|volume|brightness)\b",
    re.IGNORECASE)
_SHOW_ME = re.compile(r"\b(?:show|find) me\b|\bopen (?:the )?(?:first|second|third|last) one\b",
                      re.IGNORECASE)


def says_it_plainly(spoken: str, app: str | None) -> bool:
    """"Find kolam designs on Pinterest": an app, a verb and a thing. Restating it changes nothing.

    Only for English with a known [app]. Anything that points at something unsaid ("it", "my"), and
    everything with its own fixed way, still goes to [understand].
    """
    if app is None or not spoken.isascii() or len(spoken) > MAX_REQUEST or "?" in spoken:
        return False
    if _PLAIN_VERB.match(spoken.strip()) is None or _OWN_FORM.search(spoken):
        return False
    return _FIRST_PERSON.search(_SHOW_ME.sub(" ", spoken)) is None


# The same request said again soon is not worked out twice (per session).
_REMEMBERED_SECONDS = 600.0


# Requests that are worked out while the user opens the app, by run id. Lost with a restart: the
# request is then understood when the app is open.
_MAX_WAITING = 64
_waiting: dict[str, asyncio.Task[str]] = {}


def understand_meanwhile(run_id: str, work: Coroutine[Any, Any, str]) -> None:
    while len(_waiting) >= _MAX_WAITING:
        forget(next(iter(_waiting)))
    _waiting[run_id] = asyncio.create_task(work)


async def understood(run_id: str) -> str | None:
    """The restated request of [run_id], or None when nothing was being worked out."""
    task = _waiting.pop(run_id, None)
    return await task if task is not None else None


def forget(run_id: str) -> None:
    task = _waiting.pop(run_id, None)
    if task is not None:
        task.cancel()
