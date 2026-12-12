from __future__ import annotations

from aiogram import Router, types
from aiogram.filters import CommandStart

from tgbot.filters.access import AllowedUserFilter
from tgbot.schemas.response import BotReply
from tgbot.services.remote_service import RemoteService

router = Router(name="common_commands")


@router.message(CommandStart(), AllowedUserFilter())
async def start_command(
    message: types.Message,
    remote_service: RemoteService,
) -> BotReply:
    user_id = message.from_user.id if message.from_user else 0
    return remote_service.start_reply(user_id)
