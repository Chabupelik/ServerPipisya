from __future__ import annotations

import logging
import sys

from agent.clients.ssh_client import SshClient
from agent.core.config import AgentSettings, get_settings
from agent.services.action_service import ActionService
from agent.services.telemetry_service import TelemetryService
from agent.services.ws_runner import AgentWsRunner


def create_runner(settings: AgentSettings | None = None) -> AgentWsRunner:
    cfg = settings or get_settings()
    ssh_client = SshClient(
        host=cfg.win_host,
        user=cfg.win_user,
        key_path=cfg.ssh_key_path,
        ssh_timeout=cfg.ssh_timeout_seconds,
        ping_timeout=cfg.ping_timeout_seconds,
    )
    telemetry_service = TelemetryService()
    action_service = ActionService(
        settings=cfg,
        ssh_client=ssh_client,
        telemetry_service=telemetry_service,
    )
    return AgentWsRunner(settings=cfg, action_service=action_service)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    cfg = get_settings()
    if not cfg.resolved_ws_url:
        raise RuntimeError("VPS_WS_URL environment variable is required")

    runner = create_runner(cfg)
    await runner.run_forever()
