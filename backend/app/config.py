"""
config.py  –  Centralized settings using pydantic-settings.

All values are loaded from the .env file in the project root (~/reels/.env).
Add new keys here — never hard-code secrets in source files.
"""

import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./reels.db"
    RETENTION_DAYS: int = 30

    # ── Telegram ingestion (Telethon) ─────────────────────────────────────────
    TELEGRAM_API_ID: str = ""
    TELEGRAM_API_HASH: str = ""
    TELEGRAM_CHANNELS: str = ""          # comma-separated channel usernames

    # ── Telegram bot (publishing) ─────────────────────────────────────────────
    TELEGRAM_TOKEN: str = ""             # bot token from @BotFather
    TELEGRAM_CHAT_ID: str = ""           # target channel/chat id

    # ── Other social platforms ────────────────────────────────────────────────
    TIKTOK_TOKEN: str = ""
    INSTAGRAM_TOKEN: str = ""
    FACEBOOK_TOKEN: str = ""
    TWITTER_X_TOKEN: str = ""
    ONLYFANS_TOKEN: str = ""

    # ── News / research ───────────────────────────────────────────────────────
    NEWSAPI_KEY: str = ""

    # ── Whisper transcription ─────────────────────────────────────────────────
    WHISPER_MODEL: str = "base"          # tiny | base | small | medium | large

    # ── NLI model (Stage 2 contradiction detection) ───────────────────────────
    LLM_MODEL_PATH: str = "roberta-large-mnli"   # kept for backward compat
    NLI_MODEL: str = "cross-encoder/nli-deberta-v3-small"
    NLI_THRESHOLD: float = 0.75          # 0–1; raise to reduce false positives
    SKIP_NLI: bool = False               # set true to skip NLI stage entirely

    # ── Ollama LLM (Stage 3 contradiction detection) ──────────────────────────
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"         # must match a model in `ollama list`
    LLM_CONFIDENCE_MIN: float = 0.55    # LLM confidence gate (0–1)
    SKIP_LLM: bool = False               # set true to skip LLM stage entirely

    # ── Contradiction thresholds ──────────────────────────────────────────────
    MIN_SAVE_CONFIDENCE: int = 65        # minimum % confidence to save to DB
    MIN_STATEMENT_WORDS: int = 8         # minimum words per statement
    MIN_DATE_GAP_DAYS: int = 0           # minimum days between statements
    REQUIRE_SAME_TOPIC: bool = True      # only compare same-topic statements

    # ── Reel generation ───────────────────────────────────────────────────────
    MEDIA_DIR: str = "./backend/media/reels"
    REEL_RESOLUTION: str = "1080x1920"
    REEL_FPS: int = 30
    REEL_CLIP_DURATION: int = 6
    TITLE_CARD_DURATION: int = 3
    QUESTION_CARD_DURATION: int = 4

    # ── Admin API ─────────────────────────────────────────────────────────────
    ADMIN_SECRET_KEY: str = "change-me-in-production"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000


settings = Settings()
