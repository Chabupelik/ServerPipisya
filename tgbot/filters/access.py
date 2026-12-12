from __future__ import annotations

from aiogram import types
from aiogram.filters import BaseFilter

from tgbot.core.commands import COMMAND_MAP
from tgbot.core.config import BotSettings


class AllowedUserFilter(BaseFilter):
    async def __call__(self, message: types.Message, settings: BotSettings) -> bool:
        if message.from_user is None:
            return False
        return settings.is_allowed(message.from_user.id)


class RemoteCommandFilter(BaseFilter):
    async def __call__(
        self,
        message: types.Message,
        settings: BotSettings,
    ) -> bool | dict[str, str]:
        if message.from_user is None or not message.text:
            return False
        raw_text = message.text.strip()
        command_name = COMMAND_MAP.get(raw_text)
        if not command_name:
            return False
        if not settings.can_execute(message.from_user.id, command_name):
            return False
        return {"command_name": command_name, "command_label": raw_text}
