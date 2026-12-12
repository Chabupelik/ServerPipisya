from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

from aiogram import types
from aiogram.types import ReplyKeyboardMarkup

from tgbot.core.config import BotSettings
from tgbot.filters.access import AllowedUserFilter, RemoteCommandFilter
from tgbot.main import create_container, create_dispatcher
from tgbot.middlewares.response import ResponseMiddleware
from tgbot.repositories.backend_api import BackendApiRepository
from tgbot.routers.common import start_command
from tgbot.services.remote_service import RemoteService


class FakeBackendApiRepo(BackendApiRepository):
    def __init__(self) -> None:
        super().__init__(api_base="http://backend:20000", hub_secret="secret")
        self.sent_commands: list[str] = []
        self.response: tuple[int, Any] = (200, {"status": "success", "result": "OK"})
        self.exception: Exception | None = None

    async def open(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def send_command(self, command: str) -> tuple[int, Any]:
        self.sent_commands.append(command)
        if self.exception is not None:
            raise self.exception
        return self.response


class BotArchitectureAndLogicTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.settings = BotSettings(
            tg_bot_token="123:test",
            allowed_tg_user_id=101,
            backend_url="http://backend:20000",
            hub_secret="secret",
        )
        self.backend_api = FakeBackendApiRepo()
        self.remote_service = RemoteService(self.backend_api)

    async def test_allowed_user_filter(self) -> None:
        flt = AllowedUserFilter()

        allowed_msg = cast(
            types.Message, SimpleNamespace(from_user=SimpleNamespace(id=101))
        )
        denied_msg = cast(
            types.Message, SimpleNamespace(from_user=SimpleNamespace(id=202))
        )
        no_user_msg = cast(types.Message, SimpleNamespace(from_user=None))

        self.assertTrue(await flt(allowed_msg, self.settings))
        self.assertFalse(await flt(denied_msg, self.settings))
        self.assertFalse(await flt(no_user_msg, self.settings))

        zero_settings = BotSettings(tg_bot_token="123:test", allowed_tg_user_id=0)
        self.assertFalse(await flt(allowed_msg, zero_settings))

    async def test_remote_command_filter(self) -> None:
        flt = RemoteCommandFilter()

        btn_msg = cast(types.Message, SimpleNamespace(text="⚡ Вкл"))
        slash_msg = cast(types.Message, SimpleNamespace(text="  /ping  "))
        unknown_msg = cast(types.Message, SimpleNamespace(text="hello"))
        empty_msg = cast(types.Message, SimpleNamespace(text=None))

        self.assertEqual(
            await flt(btn_msg),
            {"command_name": "wake", "command_label": "⚡ Вкл"},
        )
        self.assertEqual(
            await flt(slash_msg),
            {"command_name": "ping", "command_label": "/ping"},
        )
        self.assertFalse(await flt(unknown_msg))
        self.assertFalse(await flt(empty_msg))

    async def test_response_middleware_and_start_command(self) -> None:
        mw = ResponseMiddleware()
        message = MagicMock(spec=types.Message)
        message.answer = AsyncMock()

        async def start_h(ev: types.TelegramObject, data: dict[str, Any]) -> Any:
            return await start_command(cast(types.Message, ev), self.remote_service)

        res = await mw(start_h, message, {})
        self.assertIsNone(res)
        message.answer.assert_awaited_once()
        self.assertEqual(
            message.answer.await_args.args[0], "Пульт управления ПК готов:"
        )
        markup = message.answer.await_args.kwargs["reply_markup"]
        self.assertIsInstance(markup, ReplyKeyboardMarkup)
        self.assertEqual(len(markup.keyboard), 3)

    async def test_execute_command_success_error_and_exception(self) -> None:
        status_msg = MagicMock(spec=types.Message)
        status_msg.edit_text = AsyncMock()

        message = MagicMock(spec=types.Message)
        message.answer = AsyncMock(return_value=status_msg)

        self.backend_api.response = (200, {"status": "success", "result": "*Pong*"})
        await self.remote_service.execute_command(message, "ping", "📊 Пинг")
        message.answer.assert_awaited_with("⏳ Выполняю: 📊 Пинг...")
        status_msg.edit_text.assert_awaited_with("*Pong*", parse_mode="Markdown")
        self.assertEqual(self.backend_api.sent_commands[-1], "ping")

        self.backend_api.response = (503, {"message": "serverpipisya офлайн"})
        await self.remote_service.execute_command(message, "wake", "/wake")
        status_msg.edit_text.assert_awaited_with("❌ Ошибка: serverpipisya офлайн")

        self.backend_api.exception = RuntimeError("connection refused")
        await self.remote_service.execute_command(message, "sleep", "/sleep")
        status_msg.edit_text.assert_awaited_with("❌ Ошибка: connection refused")

    async def test_container_and_dispatcher_router_order(self) -> None:
        container = create_container(self.settings, self.backend_api)
        dp = create_dispatcher(container)
        self.assertEqual(
            [r.name for r in dp.sub_routers],
            ["common_commands", "remote_commands"],
        )


if __name__ == "__main__":
    unittest.main()
