from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.schemas.command import CommandResponse
from app.websocket.manager import ConnectionManager, get_connection_manager


class CommandService:
    def __init__(
        self,
        connection_manager: ConnectionManager,
        settings: Settings,
    ) -> None:
        self._connection_manager = connection_manager
        self._settings = settings

    async def execute(self, command: str) -> CommandResponse:
        result = await self._connection_manager.send_command(
            command,
            timeout=self._settings.command_timeout_seconds,
        )
        return CommandResponse(result=result)


def get_command_service(
    connection_manager: Annotated[ConnectionManager, Depends(get_connection_manager)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CommandService:
    return CommandService(connection_manager=connection_manager, settings=settings)


CommandSrv = Annotated[CommandService, Depends(get_command_service)]
