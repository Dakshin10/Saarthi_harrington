"""Localized KB retrieval evaluation on held-out seed utterances, one bucket per group.

Indexes ONLY goal_en + synthetic utterances (`expand_task_utterances`) and tests
retrieval accuracy on held-out original seed utterances in every bucket of
`utterance_expand.BUCKETS`: en, the native-script lists (ta, hi, kn, te, ml) and their
romanized lists (tanglish, hinglish, kanglish, tenglish, manglish).
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import app.db.database as db_mod  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.database import init_db  # noqa: E402
from app.db.models import NavAppRow, NavDestinationRow  # noqa: E402
from app.nav.langs import NATIVE_LANGS, SEED_ROMAN_BUCKETS, make_nav_descriptions  # noqa: E402
from app.nav.search import search_destinations  # noqa: E402
from app.nav.seed_importer import (  # noqa: E402
    DEFAULT_SEED_PATH,
    _resolve_task_package,
    load_kb_seed,
)
from app.nav.utterance_expand import BUCKETS, expand_task_utterances  # noqa: E402

DEFAULT_REPORT_PATH = _REPO_ROOT / "eval" / "kb_retrieval_report.json"


async def run_kb_retrieval_eval(
    *,
    seed_path: Path = DEFAULT_SEED_PATH,
    per_bucket: int = 10,
) -> dict[str, Any]:
    seed = load_kb_seed(seed_path)
    old_url = get_settings().database_url
    with tempfile.TemporaryDirectory() as tmp:
        get_settings().database_url = f"sqlite+aiosqlite:///{Path(tmp) / 'kb_eval.db'}"
        db_mod._engine = None
        db_mod._session_factory = None
        try:
            await init_db(drop_first=True)
            factory = db_mod.get_session_factory()
            async with factory() as db:
                for task in seed.tasks:
                    pkg, display_name = _resolve_task_package(task)
                    app_row = (
                        await db.execute(
                            NavAppRow.__table__.select().where(
                                NavAppRow.package == pkg,
                                NavAppRow.oem == "generic",
                                NavAppRow.system_lang == "en",
                            )
                        )
                    ).first()
                    if app_row is None:
                        app_obj = NavAppRow(
                            package=pkg,
                            display_name=display_name,
                            version_range="*",
                            oem="generic",
                            system_lang="en",
                        )
                        db.add(app_obj)
                        await db.flush()
                        app_id = app_obj.id
                    else:
                        app_id = app_row.id

                    syn = expand_task_utterances(task, per_bucket=per_bucket)
                    # Note: zero held-out seed utterances indexed here!
                    desc_data: dict[str, list[str]] = {"en": [task.goal_en, *syn["en"]]}
                    for lang in NATIVE_LANGS:
                        desc_data[lang] = syn.get(lang, [])
                        desc_data[f"{lang}_roman"] = syn.get(SEED_ROMAN_BUCKETS[lang], [])
                    descs = make_nav_descriptions(desc_data)
                    db.add(
                        NavDestinationRow(
                            id=f"eval.{task.id}",
                            app_id=app_id,
                            package=pkg,
                            version_range="*",
                            oem="generic",
                            system_lang="en",
                            screen_signature=f"eval:{task.id}",
                            breadcrumb=f"{display_name} > {task.goal_en}",
                            descriptions_json=descs.model_dump_json(),
                            source="web_seed",
                            needs_review=True,
                            status="seed",
                            evidence="model_prior",
                            seed_task_id=task.id,
                            synthetic_utterances_json=json.dumps(syn, ensure_ascii=False),
                        )
                    )
                await db.commit()

                bucket_stats: dict[str, dict[str, Any]] = {}
                total_queries = 0
                total_top1 = 0
                total_top3 = 0

                for bucket in BUCKETS:
                    q_count = 0
                    t1 = 0
                    t3 = 0
                    # Native-script buckets search in their own language; romanized ones in English.
                    search_lang = bucket if bucket in NATIVE_LANGS else "en"
                    for task in seed.tasks:
                        held_out = getattr(task.utterances, bucket)
                        for q in held_out:
                            hits = await search_destinations(
                                db,
                                q,
                                language=search_lang,
                                top_k=3,
                                include_seed=True,
                                fallback_on_rate_limit=True,
                            )
                            hit_ids = [h.destination.id for h in hits]
                            expected_id = f"eval.{task.id}"
                            q_count += 1
                            if hit_ids and hit_ids[0] == expected_id:
                                t1 += 1
                            if expected_id in hit_ids:
                                t3 += 1
                    total_queries += q_count
                    total_top1 += t1
                    total_top3 += t3
                    bucket_stats[bucket] = {
                        "queries": q_count,
                        "top1_hits": t1,
                        "top3_hits": t3,
                        "top1_accuracy": round(t1 / max(q_count, 1), 4),
                        "top3_accuracy": round(t3 / max(q_count, 1), 4),
                    }

                return {
                    "schema": "saarthi.kb_retrieval_eval",
                    "tasks_evaluated": len(seed.tasks),
                    "synthetic_per_bucket": per_bucket,
                    "zero_leakage_held_out": True,
                    "buckets": bucket_stats,
                    "overall": {
                        "queries": total_queries,
                        "top1_accuracy": round(total_top1 / max(total_queries, 1), 4),
                        "top3_accuracy": round(total_top3 / max(total_queries, 1), 4),
                    },
                }
        finally:
            if db_mod._engine is not None:
                await db_mod._engine.dispose()
            db_mod._engine = None
            db_mod._session_factory = None
            get_settings().database_url = old_url


def main() -> int:
    report = asyncio.run(run_kb_retrieval_eval())
    DEFAULT_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_REPORT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
