from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup
from pydantic import BaseModel, ConfigDict


class BotReply(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    answer: str | None = None
    reply_markup: ReplyKeyboardMarkup | InlineKeyboardMarkup | None = None
    parse_mode: str | None = None
    disable_notification: bool = False
