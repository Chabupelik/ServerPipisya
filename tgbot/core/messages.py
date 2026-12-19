from __future__ import annotations

import html

from aiogram import types

START_TEXT = "Пульт управления ПК готов:"
MONITORS_LOADING_TEXT = "⏳ Проверяю мониторы..."
MONITORS_TITLE_TEXT = "🖥 Управление мониторами:"
MONITORS_ALL_ON_LABEL = "☀️ Все вкл"
MONITORS_ALL_OFF_LABEL = "🌑 Все выкл"
MONITOR_ON_ICON = "✅"
MONITOR_OFF_ICON = "⬜"
ACCESS_DENIED_TEXT = "⛔️ Нет прав"
INVALID_COMMAND_TEXT = "❌ Неверная команда"
AGENT_ERROR_PREFIX = "Ошибка:"


def format_executing(command_label: str) -> str:
    return f"⏳ Выполняю: {command_label}..."


def format_error(detail: str) -> str:
    return f"❌ Ошибка: {detail}"


def format_agent_error(message: str) -> str:
    return f"❌ {message}"


def format_status_code_error(status_code: int) -> str:
    return f"Код ответа {status_code}"


def format_actor(user: types.User) -> str:
    name = html.escape(user.full_name)
    username = f" (@{html.escape(user.username)})" if user.username else ""
    return f"{name}{username} [<code>{user.id}</code>]"


def format_guest_notification(
    user: types.User,
    command_label: str,
    outcome: str,
) -> str:
    actor = format_actor(user)
    return (
        "🔔 <b>Гостевая команда</b>\n"
        f"👤 {actor}\n"
        f"⚙️ <b>Команда:</b> <code>{html.escape(command_label)}</code>\n"
        f"📄 <b>Результат:</b> {html.escape(outcome)}"
    )
