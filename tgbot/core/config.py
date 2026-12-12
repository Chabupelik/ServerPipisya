from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class BotSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "tgbot/.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    tg_bot_token: str = ""
    allowed_tg_user_id: int = 0
    backend_url: str = "http://backend:20000"
    hub_secret: str = ""
    request_timeout_seconds: int = 20

    @property
    def normalized_backend_url(self) -> str:
        return self.backend_url.strip().rstrip("/")


@lru_cache
def get_settings() -> BotSettings:
    return BotSettings()
