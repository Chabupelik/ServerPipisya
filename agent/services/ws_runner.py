from __future__ import annotations

import asyncio
import logging

import websockets

from agent.core.config import AgentSettings
from agent.schemas.messages import AgentAction, AgentResult
from agent.services.action_service import ActionService

logger = logging.getLogger(__name__)


class AgentWsRunner:
    def __init__(
        self,
        settings: AgentSettings,
        action_service: ActionService,
    ) -> None:
        self._settings = settings
        self._action_service = action_service

    async def handle_raw_message(self, raw_message: str | bytes) -> str:
        payload = AgentAction.model_validate_json(raw_message)
        logger.info("Получена команда: %s", payload.action)
        result = await self._action_service.execute(payload.action)
        return AgentResult(result=result).model_dump_json()

    async def run_forever(self) -> None:
        ws_url = self._settings.resolved_ws_url
        masked_url = self._settings.masked_ws_url

        while True:
            try:
                logger.info("Подключение к %s...", masked_url)
                async with websockets.connect(
                    ws_url,
                    ping_interval=30,
                    ping_timeout=10,
                    open_timeout=10,
                    close_timeout=5,
                ) as ws:
                    logger.info("Успешно подключено к VPS!")
                    while True:
                        raw_msg = await ws.recv()
                        response_json = await self.handle_raw_message(raw_msg)
                        await asyncio.wait_for(
                            ws.send(response_json),
                            timeout=self._settings.ws_send_timeout_seconds,
                        )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(
                    "Ошибка сокета (%s), реконнект через %.0f сек...",
                    exc,
                    self._settings.reconnect_delay_seconds,
                )
                await asyncio.sleep(self._settings.reconnect_delay_seconds)
