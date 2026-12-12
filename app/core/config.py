from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    hub_secret: str = ""
    command_timeout_seconds: float = 15.0
    show_docs: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
