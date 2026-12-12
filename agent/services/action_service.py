from __future__ import annotations

import asyncio

from agent.clients.ssh_client import SshClient
from agent.clients.wol import send_wol
from agent.core.config import AgentSettings
from agent.services.telemetry_service import TelemetryService

_SSH_COMMANDS: dict[str, tuple[str, str, str, str]] = {
    "sleep": (
        "schtasks /run /tn SleepPC",
        "ПК отправлен в спящий режим",
        "Ошибка",
        "сон",
    ),
    "shutdown": (
        "shutdown /s /t 1",
        "Windows выключается",
        "Ошибка выключения",
        "выкл",
    ),
    "movie": (
        "schtasks /run /tn MovieModeToggle",
        "Режим кино переключен!",
        "Ошибка",
        "кино",
    ),
    "restart3": (
        "schtasks /run /tn RestartDisplay3",
        "Экран 3 перезагружен!",
        "Ошибка",
        "рестарт 3",
    ),
    "deskrift": (
        "schtasks /run /tn RunDeskrift",
        "Deskrift запущен!",
        "Ошибка запуска",
        "дескрифт",
    ),
}

_ACTION_ALIASES: dict[str, str] = {
    "wake": "wake",
    "вкл": "wake",
    "sleep": "sleep",
    "сон": "sleep",
    "shutdown": "shutdown",
    "выкл": "shutdown",
    "movie": "movie",
    "кино": "movie",
    "restart3": "restart3",
    "рестарт 3": "restart3",
    "deskrift": "deskrift",
    "дескрифт": "deskrift",
    "server": "server",
    "сервер": "server",
    "ping": "ping",
    "пинг": "ping",
}


class ActionService:
    def __init__(
        self,
        settings: AgentSettings,
        ssh_client: SshClient,
        telemetry_service: TelemetryService,
    ) -> None:
        self._settings = settings
        self._ssh_client = ssh_client
        self._telemetry_service = telemetry_service

    async def execute(self, raw_action: str) -> str:
        normalized = raw_action.lower().strip()
        canonical = _ACTION_ALIASES.get(normalized)

        if canonical == "wake":
            await asyncio.to_thread(
                send_wol,
                self._settings.win_mac,
                self._settings.wol_broadcast_ip,
                self._settings.wol_port,
            )
            return "Магический пакет отправлен!"

        if canonical in _SSH_COMMANDS:
            cmd, ok_msg, err_prefix, _ = _SSH_COMMANDS[canonical]
            res = await self._ssh_client.run(cmd)
            return ok_msg if res.ok else f"{err_prefix}: {res.output}"

        if canonical == "server":
            return self._telemetry_service.format_status()

        if canonical == "ping":
            online = await self._ssh_client.ping()
            host = self._settings.win_host
            if online is True:
                return f"Статус ПК ({host}): 🟢 Онлайн"
            if online is False:
                return f"Статус ПК ({host}): 🔴 Офлайн"
            return f"Статус ПК ({host}): 🔴 Офлайн (таймаут)"

        return f"Неизвестная команда: {normalized}"
