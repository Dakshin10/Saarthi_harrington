"""Kannada, Telugu and Malayalam for the family side: ask answers, scam check, expert cards."""

from __future__ import annotations

import pytest

from app.companion.experts.catalog import load_cards
from app.companion.family.ask import _ANSWER, _template
from app.companion.scam.router import ScamCheckRequest, _build_prompt

NEW = ("kn", "te", "ml")


@pytest.mark.parametrize("lang", NEW)
def test_ask_answers_exist_in_new_languages(lang: str) -> None:
    for verdict in _ANSWER:
        assert _template(verdict, lang) == _ANSWER[verdict][lang]  # type: ignore[arg-type]
        assert _template(verdict, lang) != _ANSWER[verdict]["en"]  # type: ignore[arg-type]


@pytest.mark.parametrize("lang", NEW)
def test_scam_check_accepts_new_language_and_names_it(lang: str) -> None:
    req = ScamCheckRequest(redacted_text="win a prize", source="sms", tier1_score=0.4, lang=lang)
    assert f"Language: {lang} (" in _build_prompt(req)


def test_expert_cards_carry_every_language() -> None:
    for card in load_cards().values():
        for lang in NEW:
            assert getattr(card.title, lang)
            assert getattr(card.refuse, lang)
            for skill in card.skills:
                assert getattr(skill.title, lang)
                if skill.tips is not None:
                    assert getattr(skill.tips, lang)
