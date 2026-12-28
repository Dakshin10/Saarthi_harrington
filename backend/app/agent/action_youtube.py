"""The way through YouTube's search, read from the screen with no model call.

Search button, the words, the suggestion with exactly these words, and for "play ..." the video.
In Action mode one intent opens the results (or the video), so only the last part is left.
YouTube does not always tell the phone what its result rows are: the user then picks one herself.
"""
from __future__ import annotations

import re
from typing import Literal, NamedTuple

from app.agent.action_lookups import YOUTUBE, match_search
from app.agent.action_schemas import ActionRun, WireStep
from app.agent.guide_wording import short_title
from app.agent.schemas import Element, ScreenSnapshot

VIDEO_RUNG = "youtube_video"
_WAITS = 2
_ALIKE = 0.6  # this part of the asked words has to be there
# The buttons of an open video (English; on a phone in another language the title is tapped).
_WATCHING = ("pause video", "play video", "like this video", "minimize", "minimise")
_PLAYER = "video player"
_TITLE_GAP = 0.1
_AD = ("sponsored", "advertisement", "ad ·", "visit site")
_NOT_A_VIDEO = ("subscribe", "go to channel", "edit suggestion")


class TubeMove(NamedTuple):
    """"video" is the step that opens the video; "choose" leaves the choice to the user."""

    kind: Literal["step", "video", "choose", "playing"]
    step: WireStep | None = None


def _plain(text: str | None) -> str:
    return " ".join((text or "").casefold().split())


def _text(el: Element) -> str:
    return _plain(el.text or el.desc)


def _tap(el: Element, snap: ScreenSnapshot) -> WireStep | None:
    """A tap on the element, or on the row around it."""
    target = el if el.clickable else next(
        (e for e in snap.elements if e.id == el.clickable_ancestor_id and e.clickable), None)
    if target is None:
        return None
    return WireStep(action="tap", element_id=target.id, label=(el.text or el.desc or "").strip())


def _is_title(text: str, words: list[str]) -> bool:
    return (len(text.split()) > len(words) and all(word in text for word in words)
            and not text.startswith(_NOT_A_VIDEO) and not any(x in text for x in _AD))


def _alike(text: str, query: str) -> bool:
    """Most of the asked words are in [text]: users search and choose in their own words."""
    asked = set(re.findall(r"\w+", query))
    return bool(asked) and len(asked & set(re.findall(r"\w+", text))) >= _ALIKE * len(asked)


def _asked_video_is_open(shown: list[Element], query: str) -> bool:
    """The page of one video (not a preview in a list), with a title like the asked one below it."""
    player = next((e for e in shown if _PLAYER in (_plain(e.text), _plain(e.desc))), None)
    if player is None:
        return False
    below = [_text(e) for e in shown if e is not player
             and 0 <= e.bounds_norm[1] - player.bounds_norm[3] <= _TITLE_GAP]
    return any(_alike(text, query) and not any(x in text for x in _AD) for text in below)


def _own_search(shown: list[Element], query: str) -> str | None:
    """The words in the search bar of a results page, when the user searched in her own words."""
    clear = next((e for e in shown if _text(e) == "clear"), None)
    if clear is None:
        return None
    middle = (clear.bounds_norm[1] + clear.bounds_norm[3]) / 2
    return next((_text(e) for e in shown if e is not clear and _alike(_text(e), query)
                 and e.bounds_norm[1] <= middle <= e.bounds_norm[3]), None)


def _wait_or(run: ActionRun, waits: int, then: TubeMove | None) -> TubeMove | None:
    waited = sum(1 for s in run.executed[-waits:] if s["action"] == "wait")
    return then if waited >= waits else TubeMove("step", WireStep(action="wait"))


def youtube_next(run: ActionRun, snap: ScreenSnapshot) -> TubeMove | None:
    """The next move of a search the goal asks for, or None when this rung cannot tell."""
    asked = match_search(run.goal)
    if asked is None or asked["package"] != YOUTUBE or snap.package != YOUTUBE:
        return None
    if any(s["rung"] == VIDEO_RUNG for s in run.executed):
        return TubeMove("playing")
    if run.mode == "action" and not (asked.get("play") and run.intent_used):
        return None
    words = str(asked["query"])
    query = _plain(words)
    shown = [e for e in snap.elements if e.visible]
    field = next((e for e in shown if e.role.value == "edit_text"), None)
    if field is not None:
        if _text(field) != query:
            return TubeMove("step", WireStep(action="type_text", element_id=field.id, text=words,
                                             label="Search"))
        taps = (_tap(e, snap) for e in shown if e is not field and _text(e) == query)
        step = next((s for s in taps if s is not None), None)
        return TubeMove("step", step) if step is not None else None
    if asked.get("play") and _asked_video_is_open(shown, query):
        return TubeMove("playing")
    own = _own_search(shown, query)
    # Searched: the words were typed, or a suggestion with these words was tapped.
    searched = run.intent_used or any(
        s["action"] == "type_text" or _plain(s.get("label")) == query for s in run.executed)
    if own is not None:
        searched, query = True, own
    if searched and any(_text(e).startswith(_WATCHING) for e in shown):
        return TubeMove("playing")
    if searched and any(_text(e) == query for e in shown):
        if not asked.get("play"):
            return None  # the shared check for a results page ends a plain search
        taps = (_tap(e, snap) for e in shown if _is_title(_text(e), query.split()))
        step = next((s for s in taps if s is not None), None)
        if step is not None:
            named = step.model_copy(update={"label": short_title(step.label or "")})
            return TubeMove("video", named)
        return _wait_or(run, 1, TubeMove("choose"))
    if searched:
        return _wait_or(run, _WAITS, TubeMove("choose") if asked.get("play") else None)
    taps = (_tap(e, snap) for e in shown if _text(e) == "search")
    step = next((s for s in taps if s is not None), None)
    return TubeMove("step", step) if step is not None else _wait_or(run, _WAITS, None)
