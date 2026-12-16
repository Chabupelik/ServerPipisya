from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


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
        icon = "✅" if is_on else "⬜"
        toggle_row.append(
            InlineKeyboardButton(
                text=f"{idx} {icon}",
                callback_data=f"mon:{idx}:{next_state}:{next_mask}",
            )
        )

    presets_row = [
        InlineKeyboardButton(
            text="☀️ Все вкл",
            callback_data="mon:all:1:111",
        ),
        InlineKeyboardButton(
            text="🌑 Все выкл",
            callback_data="mon:all:0:000",
        ),
    ]
    return InlineKeyboardMarkup(inline_keyboard=[toggle_row, presets_row])
