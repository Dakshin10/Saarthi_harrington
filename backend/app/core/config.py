"""Application configuration — values come from environment / .env file only."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.voice_catalog import ISHITA, MANAN, SARVAM_TTS_MODEL

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_DIR.parent


class Settings(BaseSettings):
    # env_ignore_empty: a blank `KEY=` line in .env keeps the default instead of
    # overriding it with "" (a blank voice ID would otherwise reach the TTS APIs).
    # Check repo root .env, backend/.env, and CWD .env so keys load from any working directory.
    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT / ".env"), str(_BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
    )

    # Database
    database_url: str = Field(description="Async Postgres DSN, e.g. postgresql+asyncpg://...")
    # Secrets
    groq_api_key: str = ""
    sarvam_api_key: str = ""
    elevenlabs_api_key: str = ""
    # JWT
    jwt_secret: str = Field(description="HMAC secret for device JWTs")
    jwt_algorithm: str = "HS256"
    jwt_expire_days: int = 30
    # Voice usage caps per install per day (cached TTS clips are free)
    voice_daily_stt_seconds_cap: int = 1200  # 20 min of speech
    voice_daily_tts_chars_cap: int = 20000
    # Neural TTS (Sarvam primary, ElevenLabs fallback; defaults from docs/evals/VOICE_LAB.md)
    tts_provider_order: str = "sarvam,elevenlabs"
    tts_cdn_base_url: str = "http://localhost:8000/v1/voice/tts"
    tts_cache_dir: str = ".tts_cache"
    tts_cache_max_mb: int = 500
    tts_timeout_seconds: float = 10.0
    tts_speech_rate: float = 0.85
    sarvam_base_url: str = "https://api.sarvam.ai"
    # Sarvam Bulbul V4 voices: Ishita (daughter) and Manan (son) in every language.
    # Defaults live in app/core/voice_catalog.py (verified IDs and how they were checked).
    # A per-language model / speaker set in .env still overrides one language.
    sarvam_tts_model: str = SARVAM_TTS_MODEL
    sarvam_tts_model_en: str = ""
    sarvam_tts_model_ta: str = ""
    sarvam_tts_model_hi: str = ""
    sarvam_tts_model_kn: str = ""
    sarvam_tts_model_te: str = ""
    sarvam_tts_model_ml: str = ""
    sarvam_tts_speaker_en: str = ISHITA.speaker
    sarvam_tts_speaker_ta: str = ISHITA.speaker
    sarvam_tts_speaker_hi: str = ISHITA.speaker
    sarvam_tts_speaker_kn: str = ISHITA.speaker
    sarvam_tts_speaker_te: str = ISHITA.speaker
    sarvam_tts_speaker_ml: str = ISHITA.speaker
    # A09 son voice: Manan.
    sarvam_tts_son_model: str = SARVAM_TTS_MODEL
    sarvam_tts_speaker_en_son: str = MANAN.speaker
    sarvam_tts_speaker_ta_son: str = MANAN.speaker
    sarvam_tts_speaker_hi_son: str = MANAN.speaker
    sarvam_tts_speaker_kn_son: str = MANAN.speaker
    sarvam_tts_speaker_te_son: str = MANAN.speaker
    sarvam_tts_speaker_ml_son: str = MANAN.speaker
    elevenlabs_base_url: str = "https://api.elevenlabs.io"
    elevenlabs_tts_model: str = "eleven_multilingual_v2"
    elevenlabs_tts_fallback_model: str = "eleven_flash_v2_5"
    elevenlabs_v3_first_byte_s: float = 2.0
    elevenlabs_voice_en: str = "Xb7hH8MSUJpSbSDYk0k2"
    elevenlabs_voice_ta: str = "Xb7hH8MSUJpSbSDYk0k2"
    elevenlabs_voice_hi: str = "Xb7hH8MSUJpSbSDYk0k2"
    elevenlabs_voice_kn: str = "Xb7hH8MSUJpSbSDYk0k2"
    elevenlabs_voice_te: str = "Xb7hH8MSUJpSbSDYk0k2"
    elevenlabs_voice_ml: str = "Xb7hH8MSUJpSbSDYk0k2"
    # A09 son voice (ElevenLabs premade "George").
    elevenlabs_voice_son: str = "JBFqnCBsd6RMkjVDRZzb"
    # Speech-to-text (Sarvam primary, ElevenLabs fallback)
    stt_provider_order: str = "sarvam,elevenlabs"
    stt_timeout_seconds: float = 15.0
    sarvam_stt_model: str = "saaras:v4"
    sarvam_stt_mode: str = "codemix"
    elevenlabs_stt_model: str = "scribe_v1"
    # LLM provider & model tiers
    groq_base_url: str = "https://api.groq.com/openai/v1"
    stt_max_audio_bytes: int = 4_000_000
    llm_fast_model: str = "openai/gpt-oss-20b"
    llm_reasoning_model: str = "openai/gpt-oss-120b"
    llm_vision_model: str = "qwen/qwen3.8-27b"
    llm_fast_fallbacks: str = "openai/gpt-oss-120b,allam-2-7b"
    llm_reasoning_fallbacks: str = "openai/gpt-oss-20b"
    llm_vision_fallbacks: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    groq_vision_model: str = "qwen/qwen3.8-27b"
    groq_temperature: float = 0.1
    # Which provider answers every text reasoning call (intent, plan, resolve, live agent,
    # answers): "gemini" (default; GEMINI_MODEL, same key as grounding) or "groq". With
    # "gemini" there is no silent Groq substitution: a failed call returns no answer.
    llm_provider: str = "gemini"
    # Experiment `LLM_PROVIDER=ollama`: a small model on this computer picks one item per screen
    # (app/llm/pick_model.py). Every other model question stays unanswered, and building a cloud
    # client raises an error (app/llm/cloud_guard.py).
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3-vl:2b-instruct"
    ollama_num_ctx: int = 4096
    ollama_keep_alive: str = "60m"
    # Experiment `LLM_PROVIDER=sico`: Microsoft's Sico-GUI, run by llama-server on this computer, looks
    # at the phone's screen and says what to do next (app/llm/sico.py). The picture is taken over the
    # USB cable with adb, goes to this computer only and is never stored.
    sico_base_url: str = "http://127.0.0.1:8080"
    sico_model: str = "Sico-GUI-4B"
    sico_adb_path: str = ""  # empty = adb from PATH or from the Android SDK
    sico_image_width: int = 720  # a smaller picture is read faster
    # "gemini": a text model names the usual way through an app, and Sico follows it by sight
    # (app/agent/route_hint.py). It gets the words of the request only. "off": Sico alone.
    sico_page_help: bool = False  # optional local text suggestion, never an action
    sico_planner: Literal["off", "gemini"] = "off"
    sico_planner_model: str = "gemini-3.1-flash-lite"
    sico_routes_path: str = ""  # a file that keeps the ways between starts; empty = memory only
    # 0 = the items in screen order. Any other number mixes them, to test the effect of the order.
    pick_item_order_seed: int = 0
    # One JSON line per pick and per skipped model call. Holds screen words: local, never in git.
    local_model_log_path: str = ""
    # Gemini text calls: lower bound on the caller's timeout (Gemini latency is higher than
    # Groq's), and the thinking level for the "fast" and "reasoning" tiers.
    gemini_text_min_timeout_seconds: float = 8.0
    gemini_text_thinking_level: str = "LOW"
    # Cloud vision candidate selection through Groq (/vision/select) when Gemini grounding
    # cannot answer. false = Gemini-only: the phone is told not to fall back, and the route
    # refuses with `fallback_disabled` before any provider call.
    vision_groq_fallback_enabled: bool = False
    # Financial apps (UPI, banks, ID wallets): "app" holds every screen of a listed app (legacy
    # deny-list); "screen" classifies each screen and holds only credential, payment-authorisation,
    # unreadable or unclassified screens. Default stays "app" until the phone's shadow data and the
    # screen-level corpus prove the classifier (docs/decisions.md D17).
    safety_financial_screen_policy: str = "app"
    llm_intent_timeout_seconds: float = 4.5
    llm_resolve_timeout_seconds: float = 3.0
    llm_plan_timeout_seconds: float = 5.0
    groq_plan_timeout_seconds: float = 5.0
    groq_resolve_timeout_seconds: float = 3.0
    live_agent_kb_threshold: float = 0.40
    auto_plan_threshold: float = 0.65
    confirm_threshold: float = 0.40
    intent_auto_start_confidence: float = 0.75
    intent_auto_start_margin: float = 0.20
    intent_clarify_min_confidence: float = 0.45
    live_agent_confidence_threshold: float = 0.55
    live_agent_cache_ttl_seconds: int = 3600
    fuzzy_fingerprint_threshold: float = 0.8
    vision_min_labeled_clickables: int = 3
    embedding_model: str = "embeddinggemma-300m"
    embedding_hf_model_id: str = "google/embeddinggemma-300m"
    embedding_dim: int = 768
    embedding_version: str = "2"
    embedding_timeout_seconds: float = 5.0
    hf_token: str = ""
    # Redis & Session State
    redis_enabled: bool = False
    redis_url: str = "redis://localhost:6379/0"
    session_state_ttl_seconds: int = 3600
    # OpenTelemetry
    otel_enabled: bool = True
    otel_service_name: str = "saarthi-backend"
    otel_exporter_otlp_endpoint: str | None = None
    # Misc
    app_env: str = "development"
    # Debug only (app/core/debug_trace.py): folder for full request traces. Empty = off.
    debug_trace_dir: str = ""
    log_level: str = "INFO"
    # Keyless mock & latency instrumentation
    saarthi_mock: bool = False
    # Maga mode (Tier C of the Maga port): server-side turn memory, conversation history, Q&A
    # experts. OFF by default; set SAARTHI_MAGA_MODE=1 only for the maga demo build.
    saarthi_maga_mode: bool = False
    # Per-person memory files for the ported context engine (Tier B, memory_family_share).
    context_dir: str = "data/context"
    latency_log_path: str = Field(
        default="logs/latency.jsonl",
        validation_alias=AliasChoices("LATENCY_LOG", "LATENCY_LOG_PATH", "latency_log_path"),
    )
    slow_turn_filler_ms: int = 800
    # Cloud vision selection (visual intelligence Phase 3). Provisional limits approved 2026-12-09.
    # Master switch: OFF until real on-device OCR and redaction are independently verified.
    vision_cloud_enabled: bool = False
    vision_daily_per_install: int = 20
    vision_per_task: int = 3
    vision_daily_global: int = 2000
    # Scam Shield tier 2 (Groq fast tier) calls per install per IST day.
    scam_tier2_daily_per_install: int = 30
    vision_max_image_long_edge_px: int = 768
    vision_max_image_bytes: int = 300_000
    vision_timeout_seconds: float = 6.0
    vision_max_output_tokens: int = 300
    vision_reasoning_effort: str = "low"
    vision_max_candidates: int = 40
    vision_day_timezone: str = "Asia/Kolkata"
    # Selective Cloud Vision. Comma list of EXACT on-device redaction engine tokens that passed
    # the privacy acceptance tests: `<engine_id>@<engine_version>#<model_sha256>` (the phone logs
    # its token). Empty = none registered, so every upload is refused even if
    # vision_cloud_enabled is true. A bare engine id is not accepted.
    vision_redaction_engines_allowed: str = ""
    # Redactor implementations and phone screen-policy versions this server understands.
    vision_redactor_versions_allowed: str = "2"
    vision_screen_policy_versions_allowed: str = "2026-12-13"
    # Server re-check of declared filled regions in the decoded JPEG: share of interior pixels
    # (2 px inset for JPEG ringing) that must be at most this luminance.
    vision_redaction_dark_max: int = 40
    vision_redaction_dark_ratio: float = 0.98
    # Largest share of edge-dense crop area the phone may leave un-redacted (it reports this value).
    vision_max_uncovered_text_ratio: float = 0.0
    # Published Groq price for qwen/qwen3.8-27b (USD per 1M tokens), used only for cost estimates.
    vision_price_input_per_m_usd: float = 0.80
    vision_price_output_per_m_usd: float = 4.00
    # Visual grounding (Gemini 4 Hydrogen): the model names ONE target and proposes a normalized
    # box; the phone validates it against its own geometry before any highlight. Same master
    # switch, consent, redaction allowlist and budgets as /vision/select. Key stays server-side.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"
    # AI_ROUTING_POLICY=off keeps all Action navigation on the main model (a blank name does not:
    # blank settings keep their default).
    gemini_navigation_model: str = "gemini-3.1-flash-lite"
    # Official Hydrogen samples use the Gemini Enterprise (Vertex) surface. True = enterprise
    # client (API key or ADC, with project/location); False = Gemini Developer API with the key.
    gemini_use_enterprise: bool = False
    gemini_project: str = ""
    gemini_location: str = "global"
    # Hydrogen accepts LOW / MEDIUM / HIGH (default) / XHIGH; MINIMAL and thinking_budget are 400s.
    gemini_thinking_level: str = "LOW"
    gemini_media_resolution: str = "MEDIA_RESOLUTION_HIGH"
    gemini_timeout_seconds: float = 12.0
    gemini_max_output_tokens: int = 2048
    # Extra attempts per model for transient provider errors (5xx / network), text and vision.
    # No retries for 4xx or bad output. Waits double with jitter (app/llm/gemini_retry.py).
    gemini_transient_retries: int = 2
    gemini_retry_base_seconds: float = 0.4
    gemini_retry_max_wait_seconds: float = 2.0
    # The other Gemini model, tried when the main one keeps failing or is slow. Empty = no switch.
    gemini_fallback_model: str = ""
    # The other model starts as well when the main one is silent for this long.
    gemini_backup_after_seconds: float = 3.0
    # Never wait longer than this share of the time limit before that.
    gemini_main_model_share: float = 0.55
    # After one timeout of the main model, the other one goes first for this long.
    gemini_main_rest_seconds: float = 300.0
    # Every model call of one request together (app/llm/budget.py). The phone waits 15 s in guide
    # mode and 30 s in action mode.
    request_budget_seconds: float = 12.0
    # Google Search grounding (visual_research): text-only, opt-in, billed per query.
    gemini_search_enabled: bool = False
    # Below this model confidence a found target is reported as not found.
    vision_ground_min_confidence: float = 0.5
    # A state reading (ON/OFF, already done) counts only at or above this confidence and with at
    # least one piece of named evidence; otherwise it is UNKNOWN and nothing is marked done.
    vision_state_min_confidence: float = 0.8
    # Identical requests (same image, task and step) within this window reuse the last answer.
    vision_ground_cache_seconds: float = 20.0
    # Grounding sends the crop and task text to Google: consent must be to a disclosure naming it
    # (mobile CloudVisionDisclosure.version). Older consents still cover /vision/select only.
    vision_ground_min_disclosure_version: str = "2026-12-13"
    # USD per 1M tokens for cost estimates only; 0 = not configured (estimate reads 0).
    gemini_price_input_per_m_usd: float = 0.0
    gemini_price_output_per_m_usd: float = 0.0
    # Cost of the cloud models (app/llm/cost_ledger.py, app/llm/pricing.py). A limit of 0 is off.
    ai_cost_tracking_enabled: bool = True
    # One JSON line per provider request: ids, counts and cost, no content. Empty = log lines only,
    # and then the daily limit starts again at zero with every restart.
    ai_cost_ledger_path: str = ""
    ai_pricing_path: str = ""  # JSON file with other rates; empty = the built-in ones
    ai_cost_daily_limit_usd: float = 0.0
    ai_cost_session_limit_usd: float = 0.0
    ai_cost_task_limit_usd: float = 0.0
    ai_benchmark_limit_usd: float = 0.0
    # Retries, the other model, schema repair and a second model after bad JSON all count.
    ai_max_provider_attempts_per_decision: int = 4
    ai_max_model_decisions_per_task: int = 30
    # Ask the other model as well while the main one is silent. Faster on a bad day, but the call
    # that loses may be charged.
    ai_hedging_enabled: bool = False
    # Cheap model for restating a request; empty = GEMINI_MODEL.
    gemini_understanding_model: str = ""
    # Which first decisions the navigation model may take: "routine" (plain English navigation) or
    # "wide" (every low-risk first decision, all languages, guide mode too), or "off".
    ai_routing_policy: Literal["off", "routine", "wide"] = "off"
    # Rules by topic and no coordinates for items that are unique by name.
    ai_compact_prompt: bool = False
    # A "done" of the cheap model that the page itself does not prove is checked by the main one.
    ai_verify_cheap_done: bool = True
    # "Find kolam designs on Pinterest" is not restated by a model when the app is known.
    ai_skip_clear_requests: bool = True
    # "Open the comments", "type '...'": found on the page without a model when only one fits.
    ai_milestones_enabled: bool = False
    # Action mode ("Do it for me", action flavor only; docs/ACTION_MODE_PLAN.md 1.7). Empty model
    # names mean GEMINI_MODEL. With LLM_PROVIDER=groq the Groq tiers are used instead (no silent
    # provider switch). Tiers are picked from scripts/action_bakeoff.py, not from model names.
    action_mode_enabled: bool = True
    action_planner_model: str = ""
    action_step_model: str = ""
    action_vision_model: str = ""
    action_step_budget: int = 12
    guide_step_budget: int = 25  # guide mode on the same loop; waits are not counted
    action_loop_repeat_limit: int = 3
    action_step_timeout_seconds: float = 15.0
    # One call that restates a naturally worded request; on a timeout the user's words are used.
    action_understand_timeout_seconds: float = 6.0
    action_run_wall_clock_seconds: float = 240.0


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()  # type: ignore[call-arg]
    return _settings
