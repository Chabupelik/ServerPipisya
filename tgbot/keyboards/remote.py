from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from tgbot.core.commands import KEYBOARD_LAYOUT


def build_remote_keyboard() -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=label) for label in row] for row in KEYBOARD_LAYOUT]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)
