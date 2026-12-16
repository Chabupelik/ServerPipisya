from __future__ import annotations

import html
import logging
import re
from typing import Any

from aiogram import types
from aiogram.exceptions import TelegramBadRequest

from tgbot.core.config import BotSettings
from tgbot.keyboards.monitors import build_monitors_keyboard, normalize_monitor_mask
from tgbot.keyboards.remote import build_remote_keyboard
from tgbot.repositories.backend_api import BackendApiRepository
from tgbot.schemas.command import ApiErrorResponse, CommandResult
from tgbot.schemas.response import BotReply

logger = logging.getLogger(__name__)

_MONITOR_CALLBACK_RE = re.compile(
    r"^mon:(?P<target>[1-3]|all):(?P<state>[01]):(?P<mask>[01]{3})$"
)


def _format_actor(user: types.User) -> str:
    name = html.escape(user.full_name)
    username = f" (@{html.escape(user.username)})" if user.username else ""
    return f"{name}{username} [<code>{user.id}</code>]"


def _extract_error_text(status_code: int, data: Any) -> str:
    error_text = f"Код ответа {status_code}"
    if isinstance(data, dict):
        err = ApiErrorResponse.model_validate(data)
        return err.message or err.detail or error_text
    if isinstance(data, str) and data.strip():
        return data.strip()
    return error_text


class RemoteService:
    def __init__(
        self,
        backend_api: BackendApiRepository,
        settings: BotSettings,
    ) -> None:
        self._backend_api = backend_api
        self._settings = settings

    def start_reply(self, user_id: int) -> BotReply:
        markup = (
            build_remote_keyboard()
            if self._settings.is_owner(user_id)
            else build_remote_keyboard(self._settings.guest_commands)
        )
        return BotReply(
            answer="Пульт управления ПК готов:",
            reply_markup=markup,
        )

    async def _notify_owner(
        self,
        user: types.User | None,
        bot: Any,
        command_label: str,
        outcome: str,
    ) -> None:
        if (
            user is None
            or self._settings.is_owner(user.id)
            or self._settings.allowed_tg_user_id == 0
            or bot is None
        ):
            return

        actor = _format_actor(user)
        text = (
            "🔔 <b>Гостевая команда</b>\n"
            f"👤 {actor}\n"
            f"⚙️ <b>Команда:</b> <code>{html.escape(command_label)}</code>\n"
            f"📄 <b>Результат:</b> {html.escape(outcome)}"
        )
        try:
            await bot.send_message(
                chat_id=self._settings.allowed_tg_user_id,
                text=text,
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to notify owner about guest command: %s", exc)

    async def execute_command(
        self,
        message: types.Message,
        command_name: str,
        command_label: str,
    ) -> None:
        status_msg = await message.answer(f"⏳ Выполняю: {command_label}...")
        try:
            status_code, data = await self._backend_api.send_command(command_name)
        except Exception as exc:
            logger.exception("Failed to send command '%s': %s", command_name, exc)
            err_msg = f"❌ Ошибка: {exc}"
            await status_msg.edit_text(err_msg)
            await self._notify_owner(
                message.from_user, message.bot, command_label, err_msg
            )
            return

        if status_code == 200 and isinstance(data, dict):
            parsed = CommandResult.model_validate(data)
            await status_msg.edit_text(parsed.result, parse_mode="Markdown")
            await self._notify_owner(
                message.from_user, message.bot, command_label, parsed.result
            )
            return

        error_text = _extract_error_text(status_code, data)
        err_msg = f"❌ Ошибка: {error_text}"
        await status_msg.edit_text(err_msg)
        await self._notify_owner(message.from_user, message.bot, command_label, err_msg)

    async def open_monitors_menu(self, message: types.Message) -> None:
        status_msg = await message.answer("⏳ Проверяю мониторы...")
        try:
            status_code, data = await self._backend_api.send_command("monitors:status")
        except Exception as exc:
            logger.exception("Failed to fetch monitors status: %s", exc)
            await status_msg.edit_text(f"❌ Ошибка: {exc}")
            return

        if status_code != 200 or not isinstance(data, dict):
            error_text = _extract_error_text(status_code, data)
            await status_msg.edit_text(f"❌ Ошибка: {error_text}")
            return

        parsed = CommandResult.model_validate(data)
        if parsed.result.startswith("Ошибка:"):
            await status_msg.edit_text(f"❌ {parsed.result}")
            return

        mask = normalize_monitor_mask(parsed.result)
        await status_msg.edit_text(
            "🖥 Управление мониторами:",
            reply_markup=build_monitors_keyboard(mask),
        )

    async def handle_monitor_callback(self, callback: types.CallbackQuery) -> None:
        if callback.from_user is None or not self._settings.can_execute(
            callback.from_user.id, "monitors"
        ):
            await callback.answer("⛔️ Нет прав", show_alert=True)
            return

        match = _MONITOR_CALLBACK_RE.fullmatch(callback.data) if callback.data else None
        if match is None:
            await callback.answer("❌ Неверная команда", show_alert=True)
            return

        target = match.group("target")
        state = match.group("state")
        next_mask = match.group("mask")
        cmd = f"monitors:{target}:{state}"

        try:
            status_code, data = await self._backend_api.send_command(cmd)
        except Exception as exc:
            logger.exception("Failed to execute monitor callback '%s': %s", cmd, exc)
            err_msg = f"❌ Ошибка: {exc}"
            await callback.answer(err_msg, show_alert=True)
            await self._notify_owner(callback.from_user, callback.bot, cmd, err_msg)
            return

        if status_code != 200 or not isinstance(data, dict):
            error_text = _extract_error_text(status_code, data)
            err_msg = f"❌ Ошибка: {error_text}"
            await callback.answer(err_msg, show_alert=True)
            await self._notify_owner(callback.from_user, callback.bot, cmd, err_msg)
            return

        parsed = CommandResult.model_validate(data)
        if parsed.result.startswith("Ошибка:"):
            await callback.answer(f"❌ {parsed.result}", show_alert=True)
            await self._notify_owner(
                callback.from_user, callback.bot, cmd, parsed.result
            )
            return

        if isinstance(callback.message, types.Message):
            try:
                await callback.message.edit_reply_markup(
                    reply_markup=build_monitors_keyboard(next_mask)
                )
            except TelegramBadRequest:
                pass

        await callback.answer(parsed.result)
        await self._notify_owner(callback.from_user, callback.bot, cmd, parsed.result)
