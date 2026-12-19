from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from tgbot.core.messages import (
    MONITOR_OFF_ICON,
    MONITOR_ON_ICON,
    MONITORS_ALL_OFF_LABEL,
    MONITORS_ALL_ON_LABEL,
)


def normalize_monitor_mask(mask: str) -> str:
    cleaned = mask.strip()
    if len(cleaned) == 3 and set(cleaned) <= {"0", "1"}:
        return cleaned
    return "111"


def apply_mask_change(mask: str, target: str, state: str) -> str:
    normalized = normalize_monitor_mask(mask)
    if target == "all":
        return state * 3
    chars = list(normalized)
    chars[int(target) - 1] = state
    return "".join(chars)


def build_monitors_keyboard(mask: str) -> InlineKeyboardMarkup:
    normalized = normalize_monitor_mask(mask)
    toggle_row: list[InlineKeyboardButton] = []
    for idx in (1, 2, 3):
        is_on = normalized[idx - 1] == "1"
        next_state = "0" if is_on else "1"
        next_mask = apply_mask_change(normalized, str(idx), next_state)
        icon = MONITOR_ON_ICON if is_on else MONITOR_OFF_ICON
        toggle_row.append(
            InlineKeyboardButton(
                text=f"{idx} {icon}",
                callback_data=f"mon:{idx}:{next_state}:{next_mask}",
            )
        )

    presets_row = [
        InlineKeyboardButton(
            text=MONITORS_ALL_ON_LABEL,
            callback_data="mon:all:1:111",
        ),
        InlineKeyboardButton(
            text=MONITORS_ALL_OFF_LABEL,
            callback_data="mon:all:0:000",
        ),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[toggle_row, presets_row])
