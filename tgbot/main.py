from __future__ import annotations

import logging
import sys
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from tgbot.core.config import BotSettings, get_settings
from tgbot.middlewares.response import ResponseMiddleware
from tgbot.repositories.backend_api import BackendApiRepository
from tgbot.routers import setup_routers
from tgbot.services.remote_service import RemoteService

logger = logging.getLogger(__name__)


def create_container(
    settings: BotSettings | None = None,
    backend_api: BackendApiRepository | None = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    backend_repo = backend_api or BackendApiRepository(
        cfg.normalized_backend_url,
        cfg.hub_secret,
        cfg.request_timeout_seconds,
    )
    return {
        "settings": cfg,
        "backend_api": backend_repo,
        "remote_service": RemoteService(backend_repo, cfg),
    }


def create_dispatcher(container: dict[str, Any]) -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    for key, value in container.items():
        dp[key] = value

    dp.message.outer_middleware(ResponseMiddleware())
    setup_routers(dp)
    return dp


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    container = create_container()
    settings: BotSettings = container["settings"]
    if not settings.tg_bot_token:
        raise RuntimeError("TG_BOT_TOKEN environment variable is required")

    backend_api: BackendApiRepository = container["backend_api"]
    bot = Bot(token=settings.tg_bot_token)
    dp = create_dispatcher(container)

    await backend_api.open()
    try:
        logger.info("Starting PC Remote Hub Telegram Bot...")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await backend_api.close()
        await bot.session.close()
