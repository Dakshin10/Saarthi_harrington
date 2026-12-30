"""Guide mode: the user opens the app, and the server is ready for what comes after it.

Also "open <title> video": both modes know it without a model call.
"""
from __future__ import annotations

import asyncio
from typing import Any

import pytest

from app.agent import guide_wording
from app.agent.action_lookups import YOUTUBE, match_search
from app.agent.guide_wording import short_title, shown_name
from app.agent.nodes import action_agent as aa
from app.agent.schemas import ElementRole, ScreenSnapshot
from tests.agent.test_action_mode import (
    LAUNCHER,
    el,
    new_state,
    no_model,
    result,
    screen,
    start,
)
from tests.agent.test_guide_loop import LANGUAGES, directive, guide

__all__ = ["no_model"]

GOAL = "Open Stranger Things video"
QUERY = "Stranger Things"


def tube(sig: str, *elements: Any, keyboard: bool = False) -> dict[str, Any]:
    return {**screen(sig, YOUTUBE, *elements), "keyboard_visible": keyboard}


TUBE_HOME = tube("yt_home", el("e0", "YouTube Premium", role=ElementRole.image, clickable=False),
                 el("e2", "Search", role=ElementRole.image), el("e3", "Home"), el("e4", "Shorts"))
TUBE_FIELD = tube("yt_field", el("e1", "Navigate up", role=ElementRole.image_button),
                  el("e2", "Search YouTube", role=ElementRole.edit_text), keyboard=True)
TUBE_TYPED = tube("yt_typed", el("e2", QUERY, role=ElementRole.edit_text),
                  el("e4", None, role=ElementRole.other),
                  el("e5", "stranger things", role=ElementRole.text, clickable=False,
                     ancestor="e4"), keyboard=True)
TUBE_RESULTS = tube("yt_results", el("e0", "stranger things", role=ElementRole.text),
                    el("e1", "Clear", role=ElementRole.image), el("e4", "Home"))
TUBE_TITLES = tube("yt_titles", el("e0", "stranger things", role=ElementRole.text),
                   el("e1", "Sponsored: Stranger Things shirts"),
                   el("e2", "Stranger Things - play video"))


@pytest.mark.parametrize(("goal", "query"), [
    (GOAL, QUERY),
    ("Play Stranger Things on YouTube", QUERY),
    ("open YouTube and play Stranger Things", QUERY),
    ("please show me the Stranger Things trailer", "Stranger Things trailer"),
    ("play old Tamil songs", "old Tamil songs"),
    ("Stranger Things வீடியோ போடு", QUERY),
    ("Stranger Things video podu", QUERY),
    ("Stranger Things का वीडियो चलाओ", QUERY),
    ("Stranger Things video chalao", QUERY),
])
def test_a_video_to_play(goal: str, query: str) -> None:
    assert match_search(goal) == {"kind": "SEARCH", "package": YOUTUBE, "query": query,
                                  "play": True}


@pytest.mark.parametrize("goal", [
    "Open the video", "open my video", "play video", "Play songs on YouTube", "start a video call",
    "Open the last WhatsApp video", "open the video from ravi in gallery", "play this song",
    "Open Stranger Things video and share it",
])
def test_other_videos_are_left_to_the_model(goal: str) -> None:
    assert match_search(goal) is None


async def test_action_plays_the_video_without_a_question(no_model: list[str]) -> None:
    state = await start(new_state(), GOAL, LAUNCHER)
    step = directive(state)["steps"][0]
    assert (step["action"], step["intent"]["play"]) == ("open_intent", True)
    # Some versions of YouTube only search when asked to play: the video is then tapped.
    state = await result(state, TUBE_TITLES)
    assert directive(state)["steps"][0]["element_id"] == "e2"
    state = await result(state, open_video(QUERY))
    assert directive(state)["outcome"] == "done"


async def test_action_leaves_the_choice_when_no_title_can_be_read(no_model: list[str]) -> None:
    state = await result(await start(new_state(), GOAL, LAUNCHER), TUBE_RESULTS)
    while directive(state)["type"] == "ACT_STEP":
        assert directive(state)["steps"][0]["action"] == "wait"
        state = await result(state, TUBE_RESULTS)
    assert directive(state)["speech_text"] == guide_wording.say("choose_video", "en")


async def test_action_is_done_when_the_video_plays_at_once(no_model: list[str]) -> None:
    state = await result(await start(new_state(), GOAL, LAUNCHER),
                         open_video(QUERY))
    assert directive(state)["outcome"] == "done"


async def test_guide_names_the_app_for_the_phone(no_model: list[str]) -> None:
    step = directive(await guide(GOAL))["steps"][0]
    assert (step["action"], step["package"], step["label"]) == ("open_app", YOUTUBE, "YouTube")
    step = directive(await guide("Set an alarm for 6 am"))["steps"][0]
    assert (step["action"], step["label"]) == ("open_app", "Clock")


async def test_guide_leads_through_youtube_without_a_model(no_model: list[str]) -> None:
    state = await result(await guide(GOAL), TUBE_HOME)
    assert directive(state)["steps"][0]["element_id"] == "e2"
    state = await result(state, TUBE_FIELD)
    step = directive(state)["steps"][0]
    assert (step["action"], step["text"]) == ("type_text", QUERY)
    state = await result(state, TUBE_TYPED)
    step = directive(state)["steps"][0]
    assert (step["action"], step["element_id"]) == ("tap", "e4")
    state = await result(state, TUBE_RESULTS)  # YouTube does not always tell what its rows are
    assert directive(state)["steps"][0]["action"] == "wait"
    state = await result(state, TUBE_RESULTS)
    done, words = directive(state), guide_wording.say("choose_video", "en")
    assert (done["outcome"], done["speech_text"]) == ("ask_user", words)


async def test_guide_rings_the_video_when_its_title_can_be_read(no_model: list[str]) -> None:
    state = await result(await guide(GOAL), TUBE_HOME)
    for snap in (TUBE_FIELD, TUBE_TYPED, TUBE_TITLES):
        state = await result(state, snap)
    assert directive(state)["steps"][0]["element_id"] == "e2"
    state = await result(state, open_video(QUERY))
    assert directive(state)["outcome"] == "done"


@pytest.mark.parametrize("goal", [
    "open prime video", "play Amazon Prime video", "open youtube video", "open mx player video",
    "show me how to make a video", "யூடியூப் வீடியோ போடு", "यूट्यूब वीडियो चलाओ",
])
def test_an_app_name_or_half_a_sentence_is_not_a_video_title(goal: str) -> None:
    assert match_search(goal) is None


def test_a_long_title_is_cut_between_words() -> None:
    assert short_title("Stranger Things 5 | Official Trailer - play video") == "Stranger Things 5"
    long = "Other Worlds: A Stranger Things Adventure is coming soon"
    assert short_title(long) == "Other Worlds: A Stranger Things"


def test_a_shown_title_is_also_cut_between_words() -> None:
    title = "Other Worlds: A Stranger Things Adventure | Official Announcement | Netflix"
    snap = ScreenSnapshot.model_validate(tube("yt", el("e2", title)))
    assert shown_name({"element_id": "e2", "label": "x"}, snap) == "Other Worlds: A Stranger Things"


async def test_the_request_is_worked_out_while_the_user_opens_the_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = asyncio.Event()
    asked: list[str] = []

    async def slow(spoken: str, language: str) -> str:
        asked.append(spoken)
        await release.wait()
        return "Search for bhajans on YouTube"

    monkeypatch.setattr(aa, "understand", slow)
    state = await guide("I feel like hearing some bhajans in youtube today")
    assert directive(state)["steps"][0]["package"] == YOUTUBE  # at once, while the model thinks
    await asyncio.sleep(0)
    assert asked
    release.set()
    state = await result(state, TUBE_HOME)
    assert directive(state)["steps"][0]["element_id"] == "e2"
    assert (state.action_run or {})["goal"] == "Search for bhajans on YouTube"
    assert len(asked) == 1


async def test_a_request_that_turns_out_to_be_refused_ends_after_the_app_opened(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def pays(spoken: str, language: str) -> str:
        return "Send money to Ravi with UPI"

    monkeypatch.setattr(aa, "understand", pays)
    state = await result(await guide("in whatsapp give ravi what I owe"), TUBE_HOME)
    assert directive(state)["outcome"] == "refused"


@pytest.mark.parametrize("language", LANGUAGES)
async def test_a_missing_app_ends_quietly(language: str, no_model: list[str]) -> None:
    lines = set()
    for reason in ("app_not_installed", "app_store_page"):
        state = await result(await guide(GOAL, language=language), LAUNCHER, outcome="REFUSED",
                             executed=0, reason_code=reason)
        assert directive(state)["outcome"] == "stopped"
        assert "YouTube" in directive(state)["speech_text"]
        lines.add(directive(state)["speech_text"])
    assert len(lines) == 2


def placed(item: Any, top: float, bottom: float) -> Any:
    return item.model_copy(update={"bounds_norm": [0.0, top, 1.0, bottom]})


def open_video(title: str, player: str = "Video player") -> dict[str, Any]:
    return tube(f"yt_{title}_{player}", placed(el("e0", player), 0.04, 0.29),
                placed(el("e1", title), 0.3, 0.33), placed(el("e2", "Pause video"), 0.10, 0.16))


SEASON = "Open YouTube and watch Stranger Things season 5 trailer"


async def test_guide_goes_on_from_a_search_in_the_users_own_words(no_model: list[str]) -> None:
    state = await result(await guide(SEASON), TUBE_HOME)
    state = await result(state, TUBE_FIELD)
    own = tube("yt_own", placed(el("e0", "stranger things 5 trailer"), 0.05, 0.09),
               placed(el("e1", "Clear"), 0.04, 0.1),
               placed(el("e2", "Stranger Things 5 | Official Trailer"), 0.4, 0.5))
    state = await result(state, own, outcome="INVALID", executed=0,
                         reason_code="user_tapped_other")
    assert directive(state)["steps"][0]["element_id"] == "e2"
    state = await result(state, open_video("Stranger Things 5 | Official Trailer"))
    assert (directive(state)["outcome"], directive(state)["reason_code"]) == (
        "done", "video_opened")
    assert directive(state)["speech_text"] == "Your video is open."


@pytest.mark.parametrize(("page", "ends"), [
    (open_video("Stranger Things 5 | Volume 2 Trailer"), False),  # extra volume is ambiguous
    (open_video("Stranger Things 5 | Official Trailer"), True),
    (open_video("Learn finance in 10 minutes"), False),
    (open_video("Sponsored: Stranger Things season 5 trailer shirts"), False),
    (open_video("Stranger Things 5 | Official Trailer", player="0:02 of 2:54"), False),
])
async def test_only_the_open_page_of_the_asked_video_ends_the_task(
    no_model: list[str], page: dict[str, Any], ends: bool
) -> None:
    state = await result(await guide(SEASON), page)
    assert (directive(state).get("reason_code") == "video_opened") is ends
@pytest.mark.parametrize("page", [
    TUBE_RESULTS, TUBE_TITLES, tube("preview", el("e0", "Pause video")),
    open_video("Stranger Things 6 | Official Trailer"),
    open_video("Stranger Things 5 | Trailer reaction"),
    tube("paused", placed(el("e0", "Video player"), 0.04, 0.29),
         placed(el("e1", "Stranger Things 5 Trailer"), 0.30, 0.35),
         placed(el("e2", "Play video"), 0.10, 0.16)),
    tube("ad", placed(el("e0", "Video player"), 0.04, 0.29),
         placed(el("e1", "Stranger Things 5 Trailer"), 0.30, 0.35),
         placed(el("e2", "Pause video"), 0.10, 0.16), el("e3", "Skip ad")),
])
def test_visible_playback_must_belong_to_requested_title(page: dict[str, Any]) -> None:
    from app.agent.action_youtube import video_playing

    assert not video_playing(ScreenSnapshot.model_validate(page), "Stranger Things season 5 trailer")


async def test_click_receipt_is_not_playback(no_model: list[str]) -> None:
    state = await result(await start(new_state(), GOAL, LAUNCHER), TUBE_TITLES)
    for _ in range(3):
        state = await result(state, TUBE_TITLES)
        assert directive(state).get("outcome") != "done"
    assert directive(state)["outcome"] == "ask_user"


async def test_two_titles_require_choice(no_model: list[str]) -> None:
    page = tube("ambiguous", el("e0", QUERY), el("e1", QUERY + " trailer"), el("e2", QUERY + " clips"))
    state = await result(await start(new_state(), GOAL, LAUNCHER), page)
    assert directive(state)["steps"][0]["action"] == "wait"
    assert directive(await result(state, page))["outcome"] == "ask_user"
