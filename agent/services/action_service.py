from __future__ import annotations

import asyncio
import re

from agent.clients.ssh_client import SshClient
from agent.clients.wol import send_wol
from agent.core.config import AgentSettings
from agent.services.telemetry_service import TelemetryService

_MONITOR_CMD_RE = re.compile(r"^monitors:(?P<target>[1-3]|all):(?P<state>[01])$")
_MONITOR_MASK_RE = re.compile(r"^[01]{3}$")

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

    async def _handle_monitors_status(self) -> str:
        cmd = (
            r'cmd /c "if exist C:\pipisyaserver\monitors_state.txt '
            r"(type C:\pipisyaserver\monitors_state.txt) else (echo 111)"
            r'"'
        )
        res = await self._ssh_client.run(cmd)
        if not res.ok:
            return f"Ошибка: {res.output}"
        mask = res.output.strip()
        return mask if _MONITOR_MASK_RE.fullmatch(mask) else "111"

    async def _handle_monitors_set(self, target: str, state: str) -> str:
        cmd = (
            rf'cmd /c "echo {target}:{state}>>C:\pipisyaserver\monitors_queue.txt '
            r'& schtasks /run /tn SetMonitors"'
        )
        res = await self._ssh_client.run(cmd)
        if not res.ok:
            return f"Ошибка: {res.output}"
        if target == "all":
            return "Все мониторы включены" if state == "1" else "Все мониторы выключены"
        return (
            f"Монитор {target} включён"
            if state == "1"
            else f"Монитор {target} выключен"
        )

    async def execute(self, raw_action: str) -> str:
        normalized = raw_action.lower().strip()

        if normalized == "monitors:status":
            return await self._handle_monitors_status()

        monitor_match = _MONITOR_CMD_RE.fullmatch(normalized)
        if monitor_match is not None:
            return await self._handle_monitors_set(
                monitor_match.group("target"),
                monitor_match.group("state"),
            )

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
