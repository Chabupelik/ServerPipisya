from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, types
from aiogram.dispatcher.event.bases import UNHANDLED

from tgbot.schemas.response import BotReply


class ResponseMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: types.TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        result = await handler(event, data)
        if result is UNHANDLED or not isinstance(result, BotReply):
            return result

        if isinstance(event, types.Message) and result.answer is not None:
            kwargs: dict[str, Any] = {}
            if result.reply_markup is not None:
                kwargs["reply_markup"] = result.reply_markup
            if result.parse_mode is not None:
                kwargs["parse_mode"] = result.parse_mode
            if result.disable_notification:
                kwargs["disable_notification"] = True
            await event.answer(result.answer, **kwargs)

        return None
