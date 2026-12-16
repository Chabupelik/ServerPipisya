from __future__ import annotations

from aiogram import F, Router, types

from tgbot.filters.access import AllowedUserFilter, MonitorsMenuFilter
from tgbot.services.remote_service import RemoteService

router = Router(name="monitor_controls")


@router.message(AllowedUserFilter(), MonitorsMenuFilter())
async def open_monitors_menu(
    message: types.Message,
    remote_service: RemoteService,
) -> None:
    await remote_service.open_monitors_menu(message)


@router.callback_query(AllowedUserFilter(), F.data.startswith("mon:"))
async def monitor_callback(
    callback: types.CallbackQuery,
    remote_service: RemoteService,
) -> None:
    await remote_service.handle_monitor_callback(callback)
