from __future__ import annotations

from aiogram import Router, types

from tgbot.filters.access import AllowedUserFilter, RemoteCommandFilter
from tgbot.services.remote_service import RemoteService

router = Router(name="remote_commands")


@router.message(AllowedUserFilter(), RemoteCommandFilter())
async def remote_command(
    message: types.Message,
    command_name: str,
    command_label: str,
    remote_service: RemoteService,
) -> None:
    await remote_service.execute_command(message, command_name, command_label)
