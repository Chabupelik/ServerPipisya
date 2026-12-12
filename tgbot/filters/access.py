from __future__ import annotations

from aiogram import types
from aiogram.filters import BaseFilter

from tgbot.core.commands import COMMAND_MAP
from tgbot.core.config import BotSettings


class AllowedUserFilter(BaseFilter):
    async def __call__(self, message: types.Message, settings: BotSettings) -> bool:
        if message.from_user is None or settings.allowed_tg_user_id == 0:
            return False
        return message.from_user.id == settings.allowed_tg_user_id


class RemoteCommandFilter(BaseFilter):
    async def __call__(self, message: types.Message) -> bool | dict[str, str]:
        if not message.text:
            return False
        raw_text = message.text.strip()
        command_name = COMMAND_MAP.get(raw_text)
        if not command_name:
            return False
        return {"command_name": command_name, "command_label": raw_text}
