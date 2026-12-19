from __future__ import annotations

import asyncio

from agent.clients.ssh_client import SshClient
from agent.clients.wol import send_wol
from agent.core.commands import (
    ACTION_ALIASES,
    DEFAULT_MONITOR_MASK,
    MONITOR_CMD_RE,
    MONITOR_MASK_RE,
    MONITORS_STATUS_ACTION,
    SSH_COMMANDS,
    build_monitors_set_cmd,
    build_monitors_status_cmd,
)
from agent.core.config import AgentSettings
from agent.core.messages import (
    WOL_SENT_TEXT,
    format_error,
    format_monitor_state,
    format_ping_status,
    format_unknown_command,
)
from agent.services.telemetry_service import TelemetryService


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
        cmd = build_monitors_status_cmd(self._settings.monitors_state_path)
        res = await self._ssh_client.run(cmd)
        if not res.ok:
            return format_error(res.output)
        mask = res.output.strip()
        return mask if MONITOR_MASK_RE.fullmatch(mask) else DEFAULT_MONITOR_MASK

    async def _handle_monitors_set(self, target: str, state: str) -> str:
        cmd = build_monitors_set_cmd(
            self._settings.monitors_queue_path,
            self._settings.monitors_task_name,
            target,
            state,
        )
        res = await self._ssh_client.run(cmd)
        if not res.ok:
            return format_error(res.output)
        return format_monitor_state(target, enabled=(state == "1"))

    async def execute(self, raw_action: str) -> str:
        normalized = raw_action.lower().strip()

        if normalized == MONITORS_STATUS_ACTION:
            return await self._handle_monitors_status()

        monitor_match = MONITOR_CMD_RE.fullmatch(normalized)
        if monitor_match is not None:
            return await self._handle_monitors_set(
                monitor_match.group("target"),
                monitor_match.group("state"),
            )

        canonical = ACTION_ALIASES.get(normalized)

        if canonical == "wake":
            await asyncio.to_thread(
                send_wol,
                self._settings.win_mac,
                self._settings.wol_broadcast_ip,
                self._settings.wol_port,
            )
            return WOL_SENT_TEXT

        if canonical in SSH_COMMANDS:
            spec = SSH_COMMANDS[canonical]
            res = await self._ssh_client.run(spec.command)
            return (
                spec.success_message
                if res.ok
                else format_error(res.output, prefix=spec.error_prefix)
            )

        if canonical == "server":
            return self._telemetry_service.format_status()

        if canonical == "ping":
            online = await self._ssh_client.ping()
            return format_ping_status(self._settings.win_host, online)

        return format_unknown_command(normalized)
