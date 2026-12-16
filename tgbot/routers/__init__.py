from __future__ import annotations

from aiogram import Dispatcher

from tgbot.routers import common, monitors, remote


def setup_routers(dp: Dispatcher) -> None:
    dp.include_router(common.router)
    dp.include_router(monitors.router)
    dp.include_router(remote.router)
