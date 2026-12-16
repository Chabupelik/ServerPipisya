from __future__ import annotations

import unittest
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

from aiogram import Bot, types
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup

from tgbot.core.config import BotSettings
from tgbot.filters.access import (
    AllowedUserFilter,
    MonitorsMenuFilter,
    RemoteCommandFilter,
)
from tgbot.keyboards.monitors import build_monitors_keyboard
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
            guest_tg_user_ids="202, 303, invalid, 0, 101",
            guest_allowed_commands="wake, sleep, ping",
            backend_url="http://backend:20000",
            hub_secret="secret",
        )
        self.backend_api = FakeBackendApiRepo()
        self.remote_service = RemoteService(self.backend_api, self.settings)

    def test_settings_owner_and_guest_parsing(self) -> None:
        self.assertEqual(self.settings.guest_user_ids, frozenset({202, 303}))
        self.assertEqual(
            self.settings.guest_commands, frozenset({"wake", "sleep", "ping"})
        )
        self.assertTrue(self.settings.is_owner(101))
        self.assertFalse(self.settings.is_guest(101))
        self.assertTrue(self.settings.is_guest(202))
        self.assertTrue(self.settings.can_execute(101, "shutdown"))
        self.assertTrue(self.settings.can_execute(202, "wake"))
        self.assertFalse(self.settings.can_execute(202, "shutdown"))
        self.assertFalse(self.settings.can_execute(999, "wake"))

    async def test_allowed_user_and_monitors_filters(self) -> None:
        flt = AllowedUserFilter()
        mon_flt = MonitorsMenuFilter()

        owner_msg = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=101), text="🖥 Мониторы"),
        )
        guest_msg = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=202), text="/monitors"),
        )
        denied_msg = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=999), text="🖥 Мониторы"),
        )
        no_user_msg = cast(types.Message, SimpleNamespace(from_user=None, text=None))

        self.assertTrue(await flt(owner_msg, self.settings))
        self.assertTrue(await flt(guest_msg, self.settings))
        self.assertFalse(await flt(denied_msg, self.settings))
        self.assertFalse(await flt(no_user_msg, self.settings))

        self.assertTrue(await mon_flt(owner_msg, self.settings))
        self.assertFalse(await mon_flt(guest_msg, self.settings))
        self.assertFalse(await mon_flt(denied_msg, self.settings))

        zero_settings = BotSettings(tg_bot_token="123:test", allowed_tg_user_id=0)
        self.assertFalse(await flt(owner_msg, zero_settings))

    async def test_remote_command_filter(self) -> None:
        flt = RemoteCommandFilter()

        owner_wake = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=101), text="⚡ Вкл"),
        )
        owner_shutdown = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=101), text="🛑 Выкл"),
        )
        guest_ping = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=202), text="  /ping  "),
        )
        guest_shutdown = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=202), text="🛑 Выкл"),
        )
        removed_movie = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=101), text="/movie"),
        )
        unknown_msg = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=101), text="hello"),
        )
        empty_msg = cast(
            types.Message,
            SimpleNamespace(from_user=SimpleNamespace(id=101), text=None),
        )

        self.assertEqual(
            await flt(owner_wake, self.settings),
            {"command_name": "wake", "command_label": "⚡ Вкл"},
        )
        self.assertEqual(
            await flt(owner_shutdown, self.settings),
            {"command_name": "shutdown", "command_label": "🛑 Выкл"},
        )
        self.assertEqual(
            await flt(guest_ping, self.settings),
            {"command_name": "ping", "command_label": "/ping"},
        )
        self.assertFalse(await flt(guest_shutdown, self.settings))
        self.assertFalse(await flt(removed_movie, self.settings))
        self.assertFalse(await flt(unknown_msg, self.settings))
        self.assertFalse(await flt(empty_msg, self.settings))

    def test_build_monitors_keyboard(self) -> None:
        markup = build_monitors_keyboard("101")
        self.assertIsInstance(markup, InlineKeyboardMarkup)
        self.assertEqual(
            [(b.text, b.callback_data) for b in markup.inline_keyboard[0]],
            [
                ("1 ✅", "mon:1:0:001"),
                ("2 ⬜", "mon:2:1:111"),
                ("3 ✅", "mon:3:0:100"),
            ],
        )
        self.assertEqual(
            [(b.text, b.callback_data) for b in markup.inline_keyboard[1]],
            [
                ("☀️ Все вкл", "mon:all:1:111"),
                ("🌑 Все выкл", "mon:all:0:000"),
            ],
        )

    async def test_response_middleware_and_start_command_keyboards(self) -> None:
        mw = ResponseMiddleware()

        owner_msg = MagicMock(spec=types.Message)
        owner_msg.from_user = SimpleNamespace(id=101)
        owner_msg.answer = AsyncMock()

        async def start_h(ev: types.TelegramObject, data: dict[str, Any]) -> Any:
            return await start_command(cast(types.Message, ev), self.remote_service)

        res = await mw(start_h, owner_msg, {})
        self.assertIsNone(res)
        owner_msg.answer.assert_awaited_once()
        self.assertEqual(
            owner_msg.answer.await_args.args[0], "Пульт управления ПК готов:"
        )
        owner_markup = owner_msg.answer.await_args.kwargs["reply_markup"]
        self.assertIsInstance(owner_markup, ReplyKeyboardMarkup)
        self.assertEqual(
            [[btn.text for btn in row] for row in owner_markup.keyboard],
            [
                ["⚡ Вкл", "💤 Сон", "🛑 Выкл"],
                ["🖥 Мониторы", "🔄 Рестарт 3"],
                ["🚀 Deskrift", "📊 Пинг", "📱 Сервер"],
            ],
        )

        guest_msg = MagicMock(spec=types.Message)
        guest_msg.from_user = SimpleNamespace(id=202)
        guest_msg.answer = AsyncMock()

        await mw(start_h, guest_msg, {})
        guest_markup = guest_msg.answer.await_args.kwargs["reply_markup"]
        self.assertIsInstance(guest_markup, ReplyKeyboardMarkup)
        self.assertEqual(
            [[btn.text for btn in row] for row in guest_markup.keyboard],
            [["⚡ Вкл", "💤 Сон", "📊 Пинг"]],
        )

    async def test_monitors_menu_and_callbacks(self) -> None:
        status_msg = MagicMock(spec=types.Message)
        status_msg.edit_text = AsyncMock()

        owner_msg = MagicMock(spec=types.Message)
        owner_msg.from_user = SimpleNamespace(id=101)
        owner_msg.answer = AsyncMock(return_value=status_msg)

        self.backend_api.response = (200, {"status": "success", "result": "101"})
        await self.remote_service.open_monitors_menu(owner_msg)
        self.assertEqual(self.backend_api.sent_commands[-1], "monitors:status")
        status_msg.edit_text.assert_awaited_once()
        self.assertEqual(
            status_msg.edit_text.await_args.args[0],
            "🖥 Управление мониторами:",
        )
        markup = status_msg.edit_text.await_args.kwargs["reply_markup"]
        self.assertEqual(
            [b.text for b in markup.inline_keyboard[0]],
            ["1 ✅", "2 ⬜", "3 ✅"],
        )

        bot = MagicMock(spec=Bot)
        bot.send_message = AsyncMock()

        cb_msg = MagicMock(spec=types.Message)
        cb_msg.edit_reply_markup = AsyncMock()

        callback = MagicMock(spec=types.CallbackQuery)
        callback.from_user = SimpleNamespace(id=101, full_name="Owner", username=None)
        callback.bot = bot
        callback.message = cb_msg
        callback.data = "mon:1:0:001"
        callback.answer = AsyncMock()

        self.backend_api.response = (
            200,
            {"status": "success", "result": "Монитор 1 выключен"},
        )
        await self.remote_service.handle_monitor_callback(callback)
        self.assertEqual(self.backend_api.sent_commands[-1], "monitors:1:0")
        cb_msg.edit_reply_markup.assert_awaited_once()
        updated_markup = cb_msg.edit_reply_markup.await_args.kwargs["reply_markup"]
        self.assertEqual(
            [b.text for b in updated_markup.inline_keyboard[0]],
            ["1 ⬜", "2 ⬜", "3 ✅"],
        )
        callback.answer.assert_awaited_with("Монитор 1 выключен")
        bot.send_message.assert_not_awaited()

        guest_cb = MagicMock(spec=types.CallbackQuery)
        guest_cb.from_user = SimpleNamespace(id=202, full_name="Guest", username=None)
        guest_cb.bot = bot
        guest_cb.message = cb_msg
        guest_cb.data = "mon:all:0:000"
        guest_cb.answer = AsyncMock()
        await self.remote_service.handle_monitor_callback(guest_cb)
        guest_cb.answer.assert_awaited_with("⛔️ Нет прав", show_alert=True)

    async def test_execute_command_owner_no_notify_and_guest_notifies_owner(
        self,
    ) -> None:
        status_msg = MagicMock(spec=types.Message)
        status_msg.edit_text = AsyncMock()

        bot = MagicMock(spec=Bot)
        bot.send_message = AsyncMock()

        owner_message = MagicMock(spec=types.Message)
        owner_message.from_user = SimpleNamespace(
            id=101, full_name="Owner User", username="owner"
        )
        owner_message.bot = bot
        owner_message.answer = AsyncMock(return_value=status_msg)

        self.backend_api.response = (200, {"status": "success", "result": "*Pong*"})
        await self.remote_service.execute_command(owner_message, "ping", "📊 Пинг")
        owner_message.answer.assert_awaited_with("⏳ Выполняю: 📊 Пинг...")
        status_msg.edit_text.assert_awaited_with("*Pong*", parse_mode="Markdown")
        self.assertEqual(self.backend_api.sent_commands[-1], "ping")
        bot.send_message.assert_not_awaited()

        guest_message = MagicMock(spec=types.Message)
        guest_message.from_user = SimpleNamespace(
            id=202, full_name="Guest <User>", username="guest_nick"
        )
        guest_message.bot = bot
        guest_message.answer = AsyncMock(return_value=status_msg)

        self.backend_api.response = (
            200,
            {"status": "success", "result": "Магический пакет отправлен!"},
        )
        await self.remote_service.execute_command(guest_message, "wake", "⚡ Вкл")
        bot.send_message.assert_awaited_once()
        notify_kwargs = bot.send_message.await_args.kwargs
        self.assertEqual(notify_kwargs["chat_id"], 101)
        self.assertEqual(notify_kwargs["parse_mode"], "HTML")
        self.assertIn("Guest &lt;User&gt; (@guest_nick)", notify_kwargs["text"])
        self.assertIn("202", notify_kwargs["text"])
        self.assertIn("⚡ Вкл", notify_kwargs["text"])
        self.assertIn("Магический пакет отправлен!", notify_kwargs["text"])

        bot.send_message.reset_mock()
        self.backend_api.response = (503, {"message": "serverpipisya офлайн"})
        await self.remote_service.execute_command(guest_message, "wake", "/wake")
        status_msg.edit_text.assert_awaited_with("❌ Ошибка: serverpipisya офлайн")
        self.assertIn(
            "serverpipisya офлайн", bot.send_message.await_args.kwargs["text"]
        )

        bot.send_message = AsyncMock(side_effect=RuntimeError("notify failed"))
        self.backend_api.exception = RuntimeError("connection refused")
        await self.remote_service.execute_command(guest_message, "sleep", "/sleep")
        status_msg.edit_text.assert_awaited_with("❌ Ошибка: connection refused")
        bot.send_message.assert_awaited_once()

    async def test_container_and_dispatcher_router_order(self) -> None:
        container = create_container(self.settings, self.backend_api)
        dp = create_dispatcher(container)
        self.assertEqual(
            [r.name for r in dp.sub_routers],
            ["common_commands", "monitor_controls", "remote_commands"],
        )


if __name__ == "__main__":
    unittest.main()
