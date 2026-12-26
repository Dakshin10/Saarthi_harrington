"""Idempotent recipe importer — converts recipe JSON files into Navigation KB tables."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.schemas import (
    NavAction,
    NavApp,
    NavDestination,
    NavEdge,
    NavEdgeStatus,
    NavElement,
    NavRegionHint,
    NavScreen,
    NavSource,
    SelectorFallback,
    SelectorKind,
)
from app.db.models import (
    NavAppRow,
    NavDestinationRow,
    NavEdgeRow,
    NavElementRow,
    NavScreenRow,
)
from app.integrations.embedder import get_embedder
from app.integrations.groq_client import GroqRateLimitedError, embed_text
from app.nav.fingerprint import compute_fuzzy_fingerprint
from app.nav.langs import (
    KB_LANGS,
    NATIVE_LANGS,
    make_localized_text,
    make_nav_descriptions,
    script_lang,
)
from app.nav.search import destination_embedding_text
from app.recipes.loader import load_all_recipes

# Enriched multilingual descriptions aligned with each built-in recipe
_RECIPE_META: dict[str, dict[str, Any]] = {
    "whatsapp.font_size.v2": {
        "display_name": "WhatsApp",
        "destination_id": "wa.settings.chats.font_size",
        "breadcrumb": "WhatsApp > Settings > Chats > Font size",
        "descriptions": {
            "en": [
                "WhatsApp font size",
                "increase font size in WhatsApp",
                "make WhatsApp messages text bigger",
                "change chat text size in WhatsApp",
            ],
            "ta": [
                "எழுத்து பெரிதாக்கு",
                "WhatsApp எழுத்து அளவை பெரிதாக்கு",
                "வாட்ஸ்அப் எழுத்து பெரிதாக மாற்ற",
                "அரட்டை எழுத்து அளவு",
            ],
            "hi": [
                "WhatsApp फ़ॉन्ट का आकार बढ़ाएँ",
                "WhatsApp में लिखावट बड़ी करें",
                "चैट का टेक्स्ट बड़ा करना है",
                "अक्षर बड़े करें",
                "फ़ॉन्ट साइज़ बदलें",
            ],
            "ta_roman": [
                "WhatsApp-la font size perusa maathanum",
                "ezhuthu perusa pannanum",
                "chat text size perusa vai",
            ],
            "hi_roman": [
                "WhatsApp me font bada karna hai",
                "akshar bade karo",
                "likhawat badi karni hai",
            ],
            "kn": [
                "WhatsApp ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ",
                "WhatsApp ಫಾಂಟ್ ಸೈಜ್ ಹೆಚ್ಚಿಸಿ",
                "ಚಾಟ್ ಅಕ್ಷರಗಳನ್ನು ದೊಡ್ಡದಾಗಿ ಮಾಡಿ",
                "ಅಕ್ಷರದ ಗಾತ್ರ ಬದಲಿಸಿ",
            ],
            "te": [
                "WhatsApp అక్షరాలు పెద్దవి చేయండి",
                "WhatsApp ఫాంట్ సైజ్ పెంచండి",
                "చాట్ అక్షరాలు పెద్దగా చేయాలి",
                "అక్షరాల సైజు మార్చండి",
            ],
            "ml": [
                "WhatsApp അക്ഷരം വലുതാക്കുക",
                "WhatsApp ഫോണ്ട് സൈസ് കൂട്ടുക",
                "ചാറ്റിലെ അക്ഷരങ്ങൾ വലുതാക്കണം",
                "അക്ഷരത്തിന്റെ വലിപ്പം മാറ്റുക",
            ],
            "kn_roman": [
                "WhatsApp-alli font dodda maadi",
                "akshara dodda maadbeku",
            ],
            "te_roman": [
                "WhatsApp lo font pedda cheyyandi",
                "aksharalu pedda cheyyali",
            ],
            "ml_roman": [
                "WhatsApp-il font valuthakkanam",
                "aksharam valuthakku",
            ],
        },
        "target_control_step_id": "s6",
    },
    "whatsapp.notifications.v1": {
        "display_name": "WhatsApp",
        "destination_id": "wa.settings.notifications",
        "breadcrumb": "WhatsApp > Settings > Notifications",
        "descriptions": {
            "en": [
                "turn off WhatsApp notifications",
                "stop WhatsApp message alert sounds",
                "change WhatsApp notification settings",
            ],
            "ta": [
                "WhatsApp அறிவிப்புகளை நிறுத்து",
                "WhatsApp நோட்டிபிகேஷன் சத்தம் நிறுத்து",
                "செய்தி ஒலி அமைப்பு மாற்று",
            ],
            "hi": [
                "WhatsApp नोटिफिकेशन बंद करें",
                "WhatsApp संदेश आवाज़ बंद करें",
                "अलर्ट टोन बदलें",
            ],
            "ta_roman": [
                "notification off pannanum",
                "WhatsApp alert satham niruthu",
                "message sound maaththu",
            ],
            "hi_roman": [
                "notification band karo",
                "WhatsApp message awaaz band karo",
                "alert tone badlo",
            ],
            "kn": [
                "WhatsApp ನೋಟಿಫಿಕೇಶನ್ ನಿಲ್ಲಿಸಿ",
                "WhatsApp ಮೆಸೇಜ್ ಸದ್ದು ನಿಲ್ಲಿಸಿ",
                "ಅಲರ್ಟ್ ಟೋನ್ ಬದಲಿಸಿ",
            ],
            "te": [
                "WhatsApp నోటిఫికేషన్లు ఆపండి",
                "WhatsApp మెసేజ్ శబ్దం ఆపండి",
                "అలర్ట్ టోన్ మార్చండి",
            ],
            "ml": [
                "WhatsApp നോട്ടിഫിക്കേഷൻ നിർത്തുക",
                "WhatsApp മെസേജ് ശബ്ദം നിർത്തുക",
                "അലേർട്ട് ടോൺ മാറ്റുക",
            ],
            "kn_roman": [
                "notification off maadi",
                "WhatsApp message saddu nillisi",
            ],
            "te_roman": [
                "notification aapandi",
                "WhatsApp message sound aapu",
            ],
            "ml_roman": [
                "notification off aakku",
                "WhatsApp message sound nirthu",
            ],
        },
        "target_control_step_id": "n5",
    },
    "whatsapp.wallpaper.v1": {
        "display_name": "WhatsApp",
        "destination_id": "wa.settings.chats.wallpaper",
        "breadcrumb": "WhatsApp > Settings > Chats > Wallpaper",
        "descriptions": {
            "en": [
                "change wallpaper in WhatsApp",
                "change WhatsApp chat background",
                "set new background picture in WhatsApp",
            ],
            "ta": [
                "WhatsApp வால்பேப்பர் மாற்று",
                "WhatsApp பின்னணி படம் மாற்று",
                "அரட்டை பின்னணி மாற்று",
            ],
            "hi": [
                "WhatsApp में वॉलपेपर बदलें",
                "WhatsApp चैट का बैकग्राउंड बदलें",
                "चैट स्क्रीन की तस्वीर बदलें",
            ],
            "ta_roman": [
                "wallpaper maaththanum",
                "WhatsApp background photo maaththu",
                "chat wallpaper vai",
            ],
            "hi_roman": [
                "wallpaper badalna hai",
                "WhatsApp chat background badlo",
                "naya wallpaper lagao",
            ],
            "kn": [
                "WhatsApp ವಾಲ್ ಪೇಪರ್ ಬದಲಿಸಿ",
                "WhatsApp ಚಾಟ್ ಹಿನ್ನೆಲೆ ಚಿತ್ರ ಬದಲಿಸಿ",
                "ಹೊಸ ವಾಲ್ ಪೇಪರ್ ಹಾಕಿ",
            ],
            "te": [
                "WhatsApp వాల్ పేపర్ మార్చండి",
                "చాట్ బ్యాక్ గ్రౌండ్ ఫోటో మార్చండి",
                "కొత్త వాల్ పేపర్ పెట్టండి",
            ],
            "ml": [
                "WhatsApp വാൾപേപ്പർ മാറ്റുക",
                "WhatsApp ചാറ്റ് പശ്ചാത്തലം മാറ്റുക",
                "പുതിയ വാൾപേപ്പർ ഇടുക",
            ],
            "kn_roman": [
                "wallpaper badlisbeku",
                "chat background photo badlisi",
            ],
            "te_roman": [
                "wallpaper marchali",
                "chat background photo marchu",
            ],
            "ml_roman": [
                "wallpaper maattanam",
                "chat background photo maattu",
            ],
        },
        "target_control_step_id": "w6",
    },
    "settings.display_font_size.v1": {
        "display_name": "Settings",
        "destination_id": "settings.display.font_size",
        "breadcrumb": "Settings > Display > Display size and text",
        "descriptions": {
            "en": [
                "make text bigger",
                "increase phone text size",
                "make phone display font larger",
                "change screen text and display size",
            ],
            "ta": [
                "போன் எழுத்து அளவை பெரிதாக்கு",
                "திரை எழுத்து பெரிதாக்க",
                "எழுத்து அளவு மாற்று",
            ],
            "hi": [
                "फ़ोन का टेक्स्ट बड़ा करें",
                "स्क्रीन पर अक्षर बड़े करने हैं",
                "फ़ॉन्ट का आकार बढ़ाएँ",
            ],
            "ta_roman": [
                "phone ezhuthu perusa pannanum",
                "screen text size perusa maaththu",
            ],
            "hi_roman": [
                "phone ka font bada karo",
                "screen ke akshar bade karne hain",
            ],
            "kn": [
                "ಫೋನ್ ಅಕ್ಷರ ದೊಡ್ಡದು ಮಾಡಿ",
                "ಸ್ಕ್ರೀನ್ ಮೇಲಿನ ಅಕ್ಷರ ದೊಡ್ಡದಾಗಿಸಿ",
                "ಅಕ್ಷರದ ಗಾತ್ರ ಬದಲಿಸಿ",
            ],
            "te": [
                "ఫోన్ అక్షరాలు పెద్దవి చేయండి",
                "స్క్రీన్ మీద అక్షరాలు పెద్దగా చేయండి",
                "అక్షరాల సైజు మార్చండి",
            ],
            "ml": [
                "ഫോണിലെ അക്ഷരം വലുതാക്കുക",
                "സ്ക്രീനിലെ അക്ഷരങ്ങൾ വലുതാക്കുക",
                "അക്ഷരത്തിന്റെ വലിപ്പം മാറ്റുക",
            ],
            "kn_roman": [
                "phone akshara dodda maadi",
                "screen font size jaasti maadi",
            ],
            "te_roman": [
                "phone font pedda cheyyi",
                "screen aksharalu pedda cheyyandi",
            ],
            "ml_roman": [
                "phone font valuthakku",
                "screen-ile aksharam valuthakkanam",
            ],
        },
        "target_control_step_id": None,
    },
    "settings.wifi.v1": {
        "display_name": "Settings",
        "destination_id": "settings.network.wifi",
        "breadcrumb": "Settings > Network & internet > Wi-Fi",
        "descriptions": {
            "en": ["turn on Wi-Fi", "enable Wi-Fi", "connect to Wi-Fi"],
            "ta": ["Wi-Fi ஆன் செய்", "வைஃபை இயக்கு"],
            "hi": ["Wi-Fi चालू करें", "वाई-फाई ऑन करें"],
            "ta_roman": ["wifi on pannanum", "wifi podu"],
            "hi_roman": ["wifi chalu karo", "wifi on karo"],
            "kn": ["Wi-Fi ಆನ್ ಮಾಡಿ", "ವೈಫೈ ಹಾಕಿ"],
            "te": ["Wi-Fi ఆన్ చేయండి", "వైఫై పెట్టండి"],
            "ml": ["Wi-Fi ഓൺ ചെയ്യുക", "വൈഫൈ ഇടുക"],
            "kn_roman": ["wifi on maadi", "wifi haaki"],
            "te_roman": ["wifi on cheyyi", "wifi pettu"],
            "ml_roman": ["wifi on aakku", "wifi idu"],
        },
        "target_control_step_id": "w4",
    },
}


def recipe_meta(recipe_id: str) -> dict[str, Any]:
    """Title, phrases and destination id of a built-in recipe; empty for an unknown one."""
    return _RECIPE_META.get(recipe_id, {})


@dataclass
class ImportSummary:
    apps: int = 0
    screens: int = 0
    elements: int = 0
    edges: int = 0
    destinations: int = 0


def _script_lang(label: str) -> str:
    return script_lang(label)


def _map_region_hint(region_hint: str | None, roles: list[str]) -> NavRegionHint | None:
    if not region_hint:
        return None
    if region_hint == "top_right" and "image_button" in roles:
        return NavRegionHint.overflow_menu
    if region_hint.startswith("top"):
        return NavRegionHint.top_bar
    if region_hint.startswith("bottom"):
        return NavRegionHint.bottom_bar
    return NavRegionHint.upper_half


def _step_to_element(step: dict[str, Any], *, is_terminal: bool = False) -> NavElement:
    spec = step.get("target_spec", {})
    labels: list[str] = [str(lbl) for lbl in spec.get("labels", []) if str(lbl).strip()]
    hints: list[str] = [str(h) for h in spec.get("view_id_hints", []) if str(h).strip()]
    roles: list[str] = [str(r) for r in spec.get("roles", []) if str(r).strip()]

    text_map: dict[str, str | None] = dict.fromkeys(KB_LANGS)
    for lbl in labels:
        lang = _script_lang(lbl)
        if text_map[lang] is None:
            text_map[lang] = lbl

    region_hint = _map_region_hint(spec.get("region_hint"), roles)
    primary_class = roles[0] if roles else None
    primary_res_id = hints[0] if hints else None
    content_desc = text_map["en"] if "image_button" in roles else None

    selectors: list[SelectorFallback] = []
    for h in hints:
        selectors.append(SelectorFallback(kind=SelectorKind.resource_id, value=h))
    for lbl in labels:
        lang = _script_lang(lbl)
        selectors.append(
            SelectorFallback(
                kind=SelectorKind.text,
                value=lbl,
                text=make_localized_text({lang: lbl}),
            )
        )
    if content_desc:
        selectors.append(
            SelectorFallback(kind=SelectorKind.content_desc, value=content_desc)
        )
    for role in roles:
        selectors.append(SelectorFallback(kind=SelectorKind.class_name, value=role))
    if region_hint is not None:
        selectors.append(
            SelectorFallback(kind=SelectorKind.region_hint, value=region_hint.value)
        )

    return NavElement(
        resource_id=primary_res_id,
        text=make_localized_text(text_map),
        content_desc=content_desc,
        class_name=primary_class,
        region_hint=region_hint,
        control_kind=primary_class,
        is_terminal=is_terminal,
        selectors=selectors,
    )


def selector_key(el: NavElement) -> str:
    payload = el.model_dump_json()
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    hint = el.resource_id or el.text.en or el.content_desc or el.class_name or "node"
    clean_hint = re.sub(r"[^a-zA-Z0-9_]+", "_", hint).strip("_")[:32] or "node"
    return f"{clean_hint}:{digest}"


async def upsert_nav_app(db: AsyncSession, app: NavApp) -> NavAppRow:
    res = await db.execute(
        select(NavAppRow).where(
            NavAppRow.package == app.package,
            NavAppRow.version_range == app.version_range,
            NavAppRow.oem == app.oem,
            NavAppRow.system_lang == app.system_lang,
        )
    )
    row = res.scalar_one_or_none()
    if row is None:
        row = NavAppRow(
            package=app.package,
            display_name=app.display_name,
            version_range=app.version_range,
            oem=app.oem,
            system_lang=app.system_lang,
        )
        db.add(row)
        await db.flush()
    else:
        row.display_name = app.display_name
    return row


async def upsert_nav_screen(
    db: AsyncSession, app_row: NavAppRow, screen: NavScreen
) -> NavScreenRow:
    res = await db.execute(
        select(NavScreenRow).where(
            NavScreenRow.app_id == app_row.id,
            NavScreenRow.signature == screen.signature,
        )
    )
    now = datetime.now(tz=UTC)
    fuzzy_fp = compute_fuzzy_fingerprint(screen.elements) if screen.elements else None
    row = res.scalar_one_or_none()
    if row is None:
        row = NavScreenRow(
            app_id=app_row.id,
            package=app_row.package,
            version_range=app_row.version_range,
            oem=app_row.oem,
            system_lang=app_row.system_lang,
            signature=screen.signature,
            fuzzy_fingerprint=fuzzy_fp,
            breadcrumb=screen.breadcrumb,
            window_class=screen.window_class,
            is_sensitive=screen.is_sensitive,
            source=screen.source.value,
            first_seen=now,
            last_verified=now,
        )
        db.add(row)
        await db.flush()
    else:
        if fuzzy_fp:
            row.fuzzy_fingerprint = fuzzy_fp
        if screen.breadcrumb:
            row.breadcrumb = screen.breadcrumb
        row.is_sensitive = row.is_sensitive or screen.is_sensitive
        row.last_verified = now
    return row


async def upsert_nav_element(
    db: AsyncSession, app_row: NavAppRow, screen_row: NavScreenRow, el: NavElement
) -> NavElementRow:
    key = selector_key(el)
    res = await db.execute(
        select(NavElementRow).where(
            NavElementRow.app_id == app_row.id,
            NavElementRow.signature == screen_row.signature,
            NavElementRow.selector_key == key,
        )
    )
    row = res.scalar_one_or_none()
    selectors_json = json.dumps([s.model_dump() for s in el.selectors])
    if row is None:
        row = NavElementRow(
            app_id=app_row.id,
            screen_id=screen_row.id,
            package=app_row.package,
            version_range=app_row.version_range,
            oem=app_row.oem,
            system_lang=app_row.system_lang,
            signature=screen_row.signature,
            selector_key=key,
            resource_id=el.resource_id,
            text_en=el.text.en,
            text_ta=el.text.ta,
            text_hi=el.text.hi,
            content_desc=el.content_desc,
            class_name=el.class_name,
            region_hint=el.region_hint.value if el.region_hint else None,
            index_among_siblings=el.index_among_siblings,
            selectors_json=selectors_json,
            control_kind=el.control_kind,
            is_terminal=el.is_terminal,
            structural_only=el.structural_only,
        )
        db.add(row)
        await db.flush()
    return row


async def upsert_nav_edge(
    db: AsyncSession,
    app_row: NavAppRow,
    edge: NavEdge,
    target_elem_id: int | None,
    *,
    increment_verified: bool = False,
) -> NavEdgeRow:
    key = selector_key(edge.target)
    res = await db.execute(
        select(NavEdgeRow).where(
            NavEdgeRow.app_id == app_row.id,
            NavEdgeRow.from_signature == edge.from_signature,
            NavEdgeRow.to_signature == edge.to_signature,
            NavEdgeRow.selector_key == key,
            NavEdgeRow.action == edge.action.value,
        )
    )
    now = datetime.now(tz=UTC)
    row = res.scalar_one_or_none()
    if row is None:
        row = NavEdgeRow(
            app_id=app_row.id,
            package=app_row.package,
            version_range=app_row.version_range,
            oem=app_row.oem,
            system_lang=app_row.system_lang,
            from_signature=edge.from_signature,
            to_signature=edge.to_signature,
            target_element_id=target_elem_id,
            target_json=edge.target.model_dump_json(),
            selector_key=key,
            action=edge.action.value,
            source=edge.source.value,
            verified_count=edge.verified_count,
            fail_count=edge.fail_count,
            last_verified=now,
            status=edge.status.value,
            step_caption=edge.step_caption,
            speech_text=edge.speech_text,
            locale_independent=edge.locale_independent,
        )
        db.add(row)
        await db.flush()
    else:
        if increment_verified:
            row.verified_count += max(1, edge.verified_count)
        row.target_json = edge.target.model_dump_json()
        if edge.step_caption:
            row.step_caption = edge.step_caption
        if edge.speech_text:
            row.speech_text = edge.speech_text
        if edge.locale_independent:
            row.locale_independent = True
        row.last_verified = now
    return row


async def upsert_nav_destination(
    db: AsyncSession,
    app_row: NavAppRow,
    dest: NavDestination,
    embedding: list[float] | None = None,
    *,
    embedding_model: str | None = None,
    embedding_version: str | None = None,
) -> NavDestinationRow:
    res = await db.execute(
        select(NavDestinationRow).where(
            NavDestinationRow.app_id == app_row.id,
            NavDestinationRow.id == dest.id,
        )
    )
    now = datetime.now(tz=UTC)
    row = res.scalar_one_or_none()
    ctrl_json = dest.target_control.model_dump_json() if dest.target_control else None
    desc_json = dest.descriptions.model_dump_json()
    embedder = get_embedder()
    resolved_model = embedding_model or embedder.model_name if embedding is not None else None
    resolved_version = embedding_version or embedder.version if embedding is not None else None
    if row is None:
        row = NavDestinationRow(
            id=dest.id,
            app_id=app_row.id,
            package=app_row.package,
            version_range=app_row.version_range,
            oem=app_row.oem,
            system_lang=app_row.system_lang,
            screen_signature=dest.screen_signature,
            target_control_json=ctrl_json,
            breadcrumb=dest.breadcrumb,
            descriptions_json=desc_json,
            embedding=embedding,
            embedding_model=resolved_model,
            embedding_version=resolved_version,
            sensitive=dest.sensitive,
            source=dest.source.value,
            needs_review=dest.needs_review,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        await db.flush()
    else:
        row.screen_signature = dest.screen_signature
        row.target_control_json = ctrl_json
        row.breadcrumb = dest.breadcrumb
        row.descriptions_json = desc_json
        if embedding is not None:
            row.embedding = embedding
            row.embedding_model = resolved_model
            row.embedding_version = resolved_version
        row.sensitive = dest.sensitive
        row.needs_review = dest.needs_review
        row.updated_at = now
    return row


async def import_all_recipes(
    db: AsyncSession,
    *,
    recipes_dir: Path | None = None,
    compute_embeddings: bool = False,
) -> ImportSummary:
    """
    Convert every JSON recipe into idempotent NavApp / NavScreen / NavElement /
    NavEdge / NavDestination rows with source='recipe'.
    """
    if recipes_dir is None:
        recipes = load_all_recipes()
    else:
        recipes = {}
        for f in recipes_dir.rglob("*.json"):
            data = json.loads(f.read_text(encoding="utf-8"))
            if "recipe_id" in data:
                recipes[data["recipe_id"]] = data

    summary = ImportSummary()
    for recipe_id, recipe in sorted(recipes.items()):
        meta = recipe_meta(recipe_id)
        pkg = recipe["app_package"]
        display_name = meta.get("display_name") or pkg.rsplit(".", 1)[-1].capitalize()
        app = NavApp(
            package=pkg,
            display_name=display_name,
            version_range="*",
            oem="generic",
            system_lang="en",
        )
        app_row = await upsert_nav_app(db, app)
        summary.apps += 1

        steps: list[dict[str, Any]] = recipe.get("steps", [])
        ctrl_step_id = meta.get("target_control_step_id")
        nav_steps = [s for s in steps if s.get("step_id") != ctrl_step_id]
        ctrl_step = next((s for s in steps if s.get("step_id") == ctrl_step_id), None)

        # Build sequential screen nodes + directed edges
        entry_sig = f"recipe:{pkg}:entry"
        prev_sig = entry_sig
        crumbs = [display_name]
        prev_screen_row = await upsert_nav_screen(
            db,
            app_row,
            NavScreen(
                signature=entry_sig,
                app=app,
                breadcrumb=f"{display_name} > Launch",
                is_sensitive=False,
                source=NavSource.recipe,
            ),
        )
        summary.screens += 1

        for idx, step in enumerate(nav_steps):
            step_key = step.get("instruction_key", step["step_id"])
            clean_key = re.sub(r"^(ensure_|tap_|open_)", "", step_key)
            crumbs.append(step.get("caption_text") or clean_key)
            to_sig = (
                f"recipe:{pkg}:home"
                if idx == 0 and step_key.startswith(("ensure_", "open_"))
                else f"recipe:{pkg}:{clean_key}"
            )
            screen_row = await upsert_nav_screen(
                db,
                app_row,
                NavScreen(
                    signature=to_sig,
                    app=app,
                    breadcrumb=" > ".join(crumbs),
                    is_sensitive=step.get("risk") == "high",
                    source=NavSource.recipe,
                ),
            )
            summary.screens += 1

            el = _step_to_element(step, is_terminal=False)
            el_row = await upsert_nav_element(db, app_row, prev_screen_row, el)
            summary.elements += 1

            edge = NavEdge(
                app=app,
                from_signature=prev_sig,
                to_signature=to_sig,
                target=el,
                action=NavAction.click,
                source=NavSource.recipe,
                verified_count=10,
                fail_count=0,
                status=NavEdgeStatus.active,
                step_caption=step.get("caption_text"),
                speech_text=step.get("speech_text"),
            )
            await upsert_nav_edge(db, app_row, edge, el_row.id, increment_verified=False)
            summary.edges += 1

            prev_sig = to_sig
            prev_screen_row = screen_row

        target_control: NavElement | None = None
        if ctrl_step is not None:
            target_control = _step_to_element(ctrl_step, is_terminal=True)
            await upsert_nav_element(db, app_row, prev_screen_row, target_control)
            summary.elements += 1

        desc_dict = meta.get(
            "descriptions",
            {
                "en": list(recipe.get("intent_keywords", [])),
                **{
                    lang: [
                        kw for kw in recipe.get("intent_keywords", []) if _script_lang(kw) == lang
                    ]
                    for lang in NATIVE_LANGS
                },
            },
        )
        dest = NavDestination(
            id=meta.get("destination_id") or recipe_id,
            app=app,
            screen_signature=prev_sig,
            target_control=target_control,
            breadcrumb=meta.get("breadcrumb") or " > ".join(crumbs),
            descriptions=make_nav_descriptions(desc_dict),
            sensitive=any(s.get("risk") == "high" for s in steps),
            source=NavSource.recipe,
            needs_review=False,
        )

        embedding: list[float] | None = None
        if compute_embeddings:
            try:
                embedding = await embed_text(
                    destination_embedding_text(dest), task_type="RETRIEVAL_DOCUMENT"
                )
            except GroqRateLimitedError:
                embedding = None

        await upsert_nav_destination(db, app_row, dest, embedding)
        summary.destinations += 1

    await db.commit()
    return summary
