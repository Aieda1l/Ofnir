"""Application configuration loaded from environment and local .env files."""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for Ofnir backend."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ofnir_db_path: Path = Path("data/ofnir.db")
    ofnir_offline_fixture_mode: bool = False
    ofnir_sec_user_agent: str = ""
    fred_api_key: str = ""
    tiingo_api_key: str = ""
    finnhub_api_key: str = ""
    twelvedata_api_key: str = ""
    massive_api_key: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""


def get_settings() -> Settings:
    """Return a fresh Settings instance resolved from current environment."""
    return Settings()
