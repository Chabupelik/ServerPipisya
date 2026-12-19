from __future__ import annotations

from functools import lru_cache
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "agent/.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    vps_ws_url: str = ""
    hub_secret: str = ""
    win_user: str = "Admin"
    win_host: str = ""
    win_mac: str = ""
    ssh_key_path: str = ""
    win_scripts_dir: str = r"C:\pipisyaserver"
    monitors_task_name: str = "SetMonitors"
    wol_broadcast_ip: str = "255.255.255.255"
    wol_port: int = 9
    ssh_timeout_seconds: int = 8
    ping_timeout_seconds: int = 5
    ws_send_timeout_seconds: float = 10.0
    reconnect_delay_seconds: float = 5.0

    @property
    def monitors_state_path(self) -> str:
        base = self.win_scripts_dir.rstrip("\\")
        return f"{base}\\monitors_state.txt"

    @property
    def monitors_queue_path(self) -> str:
        base = self.win_scripts_dir.rstrip("\\")
        return f"{base}\\monitors_queue.txt"

    @property
    def resolved_ws_url(self) -> str:
        url = self.vps_ws_url.strip()
        if not url:
            return ""
        if self.hub_secret and "token=" not in url:
            separator = "&" if "?" in url else "?"
            return f"{url}{separator}token={self.hub_secret}"
        return url

    @property
    def masked_ws_url(self) -> str:
        url = self.resolved_ws_url
        if not url:
            return ""
        parts = urlsplit(url)
        query_items = [
            (key, "***" if key == "token" else value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
        ]
        return urlunsplit(
            (
                parts.scheme,
                parts.netloc,
                parts.path,
                urlencode(query_items),
                parts.fragment,
            )
        )


@lru_cache
def get_settings() -> AgentSettings:
    return AgentSettings()
