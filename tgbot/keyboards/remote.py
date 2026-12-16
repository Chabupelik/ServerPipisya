from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from tgbot.core.commands import COMMAND_MAP, KEYBOARD_LAYOUT, MONITORS_TRIGGERS


def build_remote_keyboard(
    allowed_commands: frozenset[str] | None = None,
) -> ReplyKeyboardMarkup:
    if allowed_commands is None:
        rows = [
            [KeyboardButton(text=label) for label in row] for row in KEYBOARD_LAYOUT
        ]
        return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

    buttons = [
        KeyboardButton(text=label)
        for row in KEYBOARD_LAYOUT
        for label in row
        if (
            ("monitors" if label in MONITORS_TRIGGERS else COMMAND_MAP.get(label))
            in allowed_commands
        )
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)
