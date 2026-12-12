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
    guest_tg_user_ids: str = ""
    guest_allowed_commands: str = "wake,sleep,ping"
    backend_url: str = "http://backend:20000"
    hub_secret: str = ""
    request_timeout_seconds: int = 20

    @property
    def normalized_backend_url(self) -> str:
        return self.backend_url.strip().rstrip("/")

    @property
    def guest_user_ids(self) -> frozenset[int]:
        ids: set[int] = set()
        for raw in self.guest_tg_user_ids.split(","):
            item = raw.strip()
            if not item:
                continue
            try:
                user_id = int(item)
            except ValueError:
                continue
            if user_id != 0 and user_id != self.allowed_tg_user_id:
                ids.add(user_id)
        return frozenset(ids)

    @property
    def guest_commands(self) -> frozenset[str]:
        return frozenset(
            item.strip().lower()
            for item in self.guest_allowed_commands.split(",")
            if item.strip()
        )

    def is_owner(self, user_id: int) -> bool:
        return self.allowed_tg_user_id != 0 and user_id == self.allowed_tg_user_id

    def is_guest(self, user_id: int) -> bool:
        return user_id in self.guest_user_ids

    def is_allowed(self, user_id: int) -> bool:
        return self.is_owner(user_id) or self.is_guest(user_id)

    def can_execute(self, user_id: int, command_name: str) -> bool:
        if self.is_owner(user_id):
            return True
        return self.is_guest(user_id) and command_name in self.guest_commands


@lru_cache
def get_settings() -> BotSettings:
    return BotSettings()
