from __future__ import annotations

import html
import logging

from aiogram import types

from tgbot.core.config import BotSettings
from tgbot.keyboards.remote import build_remote_keyboard
from tgbot.repositories.backend_api import BackendApiRepository
from tgbot.schemas.command import ApiErrorResponse, CommandResult
from tgbot.schemas.response import BotReply

logger = logging.getLogger(__name__)


def _format_actor(user: types.User) -> str:
    name = html.escape(user.full_name)
    username = f" (@{html.escape(user.username)})" if user.username else ""
    return f"{name}{username} [<code>{user.id}</code>]"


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
        message: types.Message,
        command_label: str,
        outcome: str,
    ) -> None:
        if (
            message.from_user is None
            or self._settings.is_owner(message.from_user.id)
            or self._settings.allowed_tg_user_id == 0
            or message.bot is None
        ):
            return

        actor = _format_actor(message.from_user)
        text = (
            "🔔 <b>Гостевая команда</b>\n"
            f"👤 {actor}\n"
            f"⚙️ <b>Команда:</b> <code>{html.escape(command_label)}</code>\n"
            f"📄 <b>Результат:</b> {html.escape(outcome)}"
        )
        try:
            await message.bot.send_message(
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
            await self._notify_owner(message, command_label, err_msg)
            return

        if status_code == 200 and isinstance(data, dict):
            parsed = CommandResult.model_validate(data)
            await status_msg.edit_text(parsed.result, parse_mode="Markdown")
            await self._notify_owner(message, command_label, parsed.result)
            return

        error_text = f"Код ответа {status_code}"
        if isinstance(data, dict):
            err = ApiErrorResponse.model_validate(data)
            error_text = err.message or err.detail or error_text
        elif isinstance(data, str) and data.strip():
            error_text = data.strip()

        err_msg = f"❌ Ошибка: {error_text}"
        await status_msg.edit_text(err_msg)
        await self._notify_owner(message, command_label, err_msg)
