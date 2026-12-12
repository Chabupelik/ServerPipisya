from __future__ import annotations

import logging

from aiogram import types

from tgbot.keyboards.remote import build_remote_keyboard
from tgbot.repositories.backend_api import BackendApiRepository
from tgbot.schemas.command import ApiErrorResponse, CommandResult
from tgbot.schemas.response import BotReply

logger = logging.getLogger(__name__)


class RemoteService:
    def __init__(self, backend_api: BackendApiRepository) -> None:
        self._backend_api = backend_api

    @staticmethod
    def start_reply() -> BotReply:
        return BotReply(
            answer="Пульт управления ПК готов:",
            reply_markup=build_remote_keyboard(),
        )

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
            await status_msg.edit_text(f"❌ Ошибка: {exc}")
            return

        if status_code == 200 and isinstance(data, dict):
            parsed = CommandResult.model_validate(data)
            await status_msg.edit_text(parsed.result, parse_mode="Markdown")
            return

        error_text = f"Код ответа {status_code}"
        if isinstance(data, dict):
            err = ApiErrorResponse.model_validate(data)
            error_text = err.message or err.detail or error_text
        elif isinstance(data, str) and data.strip():
            error_text = data.strip()

        await status_msg.edit_text(f"❌ Ошибка: {error_text}")
