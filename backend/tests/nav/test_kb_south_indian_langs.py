"""Kannada / Telugu / Malayalam coverage across the Navigation KB, recipes and curriculum."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.agent.schemas import NavDescriptions, NavElement
from app.nav.importer import _RECIPE_META
from app.nav.langs import (
    base_lang,
    descriptions_for_lang,
    make_nav_descriptions,
    script_lang,
)
from app.nav.planner import _best_label_for_lang, _format_step_copy, _normalize_plan_language
from app.nav.search import _tokenize, normalize_search_lang, normalize_ui_locale
from app.nav.seed_importer import _build_seed_descriptions, load_kb_seed
from app.nav.utterance_expand import BUCKETS, expand_task_utterances
from app.recipes.loader import load_all_recipes
from app.recipes.starter_curriculum import STARTER_CURRICULUM

NEW_LANGS = ("kn", "te", "ml")
NEW_ROMAN = ("kanglish", "tenglish", "manglish")
SCRIPT_SAMPLE = {"kn": "ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ", "te": "అక్షరాలు పెద్దవి", "ml": "അക്ഷരം വലുതാക്കൂ"}
_REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_script_and_locale_detection(lang: str) -> None:
    assert script_lang(SCRIPT_SAMPLE[lang]) == lang
    assert normalize_search_lang(None, SCRIPT_SAMPLE[lang]) == lang
    assert normalize_search_lang(lang) == lang
    assert normalize_ui_locale(f"{lang}-IN") == lang
    assert base_lang(f"{lang}_IN") == lang
    assert _normalize_plan_language(lang) == lang


def test_legacy_language_tags_unchanged() -> None:
    assert base_lang("ta_mixed") == "ta"
    assert base_lang("hi-IN") == "hi"
    assert base_lang("en-US") == "en"
    assert base_lang("telugu") == "te"
    assert _normalize_plan_language("ta_mixed") == "ta_mixed"


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_tokenizer_keeps_vowel_signs_inside_words(lang: str) -> None:
    tokens = _tokenize(SCRIPT_SAMPLE[lang])
    assert tokens == SCRIPT_SAMPLE[lang].split()


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_every_seed_task_has_native_and_romanized_utterances(lang: str) -> None:
    roman = NEW_ROMAN[NEW_LANGS.index(lang)]
    for task in load_kb_seed().tasks:
        native = getattr(task.utterances, lang)
        assert native, f"{task.id} missing {lang} utterances"
        assert all(script_lang(u) == lang for u in native), f"{task.id}.{lang} wrong script"
        assert getattr(task.utterances, roman), f"{task.id} missing {roman}"


def test_root_seed_copy_matches_backend_seed() -> None:
    backend = json.loads(
        (_REPO_ROOT / "backend/app/recipes/seed/saarthi_kb_seed_v1.json").read_text("utf-8")
    )
    root = json.loads((_REPO_ROOT / "saarthi_kb_seed_v1.json").read_text("utf-8"))
    assert backend == root


def test_expansion_covers_new_buckets_in_native_script() -> None:
    assert set(NEW_LANGS) | set(NEW_ROMAN) <= set(BUCKETS)
    for task in load_kb_seed().tasks:
        expanded = expand_task_utterances(task, per_bucket=10)
        for lang in NEW_LANGS:
            assert all(script_lang(u) == lang for u in expanded[lang]), (task.id, lang)
        for roman in NEW_ROMAN:
            assert all(script_lang(u) == "en" for u in expanded[roman]), (task.id, roman)


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_seed_descriptions_reach_search_for_new_language(lang: str) -> None:
    task = next(t for t in load_kb_seed().tasks if t.id == "wa.font_size")
    descs = _build_seed_descriptions(task)
    lang_descs = descriptions_for_lang(descs, lang)
    assert any(script_lang(d) == lang for d in lang_descs)


def test_descriptions_fall_back_to_english_when_language_empty() -> None:
    descs = make_nav_descriptions({"en": ["make text bigger"], "ta": ["எழுத்து"]})
    assert descriptions_for_lang(descs, "kn") == ["make text bigger"]


def test_romanized_phrases_fold_into_native_when_model_lacks_roman_key() -> None:
    descs = make_nav_descriptions({"kn": ["ಅಕ್ಷರ"], "kn_roman": ["akshara dodda"]})
    if "kn_roman" in NavDescriptions.model_fields:
        assert descs.kn_roman == ["akshara dodda"]  # type: ignore[attr-defined]
    else:
        assert "akshara dodda" in descriptions_for_lang(descs, "kn")


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_recipe_meta_descriptions_have_new_language(lang: str) -> None:
    for recipe_id, meta in _RECIPE_META.items():
        phrases = meta["descriptions"].get(lang, [])
        assert phrases, f"{recipe_id} missing {lang} descriptions"
        assert all(script_lang(p) == lang for p in phrases)


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_recipe_instructions_are_native_not_english_fallback(lang: str) -> None:
    for recipe_id, recipe in load_all_recipes().items():
        for step in recipe["steps"]:
            text = step["instructions"].get(lang, "")
            assert script_lang(text) == lang, f"{recipe_id}:{step['step_id']} {lang}={text!r}"


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_curriculum_titles_in_native_script(lang: str) -> None:
    for item in STARTER_CURRICULUM:
        assert script_lang(item["title"][lang]) == lang, item["id"]
        assert script_lang(item["prompt"][lang]) == lang, item["id"]


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_planner_step_copy_in_native_script(lang: str) -> None:
    for kwargs in (
        {"is_open_app": True},
        {"is_terminal": True, "control_kind": "radio"},
        {"is_terminal": True, "control_kind": "switch"},
        {},
    ):
        speech, caption = _format_step_copy("Display", lang, **kwargs)
        assert script_lang(speech) == lang
        assert "Display" in speech and "Display" in caption


@pytest.mark.parametrize("lang", NEW_LANGS)
def test_best_label_prefers_native_ui_text(lang: str) -> None:
    el = NavElement.model_validate({"text": {"en": "Display", lang: SCRIPT_SAMPLE[lang]}})
    assert _best_label_for_lang(el, lang, "fallback") == SCRIPT_SAMPLE[lang]
    assert _best_label_for_lang(el, "en", "fallback") == "Display"
