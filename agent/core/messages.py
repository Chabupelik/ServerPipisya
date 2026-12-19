from __future__ import annotations

from agent.schemas.telemetry import PhoneTelemetry

DEFAULT_ERROR_PREFIX = "Ошибка"
SLEEP_SUCCESS_TEXT = "ПК отправлен в спящий режим"
SHUTDOWN_SUCCESS_TEXT = "Windows выключается"
SHUTDOWN_ERROR_PREFIX = "Ошибка выключения"
RESTART3_SUCCESS_TEXT = "Экран 3 перезагружен!"
DESKRIFT_SUCCESS_TEXT = "Deskrift запущен!"
DESKRIFT_ERROR_PREFIX = "Ошибка запуска"

WOL_SENT_TEXT = "Магический пакет отправлен!"
ALL_MONITORS_ON_TEXT = "Все мониторы включены"
ALL_MONITORS_OFF_TEXT = "Все мониторы выключены"
NOT_AVAILABLE_TEXT = "н/д"

BATTERY_STATUS_LABELS: dict[str, str] = {
    "Charging": "⚡ Заряжается",
    "Discharging": "🔋 Разряжается",
    "Not charging": "⏸ Не заряжается",
    "Full": "✅ Заряжен",
}


def format_error(detail: str, prefix: str = DEFAULT_ERROR_PREFIX) -> str:
    return f"{prefix}: {detail}"


def format_monitor_state(target: str, enabled: bool) -> str:
    if target == "all":
        return ALL_MONITORS_ON_TEXT if enabled else ALL_MONITORS_OFF_TEXT
    state_label = "включён" if enabled else "выключен"
    return f"Монитор {target} {state_label}"


def format_ping_status(host: str, online: bool | None) -> str:
    if online is True:
        return f"Статус ПК ({host}): 🟢 Онлайн"
    if online is False:
        return f"Статус ПК ({host}): 🔴 Офлайн"
    return f"Статус ПК ({host}): 🔴 Офлайн (таймаут)"


def format_unknown_command(command: str) -> str:
    return f"Неизвестная команда: {command}"


def format_phone_status(telemetry: PhoneTelemetry) -> str:
    return (
        "📱 *Сервер (serverpipisya)*\n\n"
        f"🔋 Заряд: *{telemetry.battery_capacity}%*\n"
        f"🔌 Статус: {telemetry.battery_status}\n"
        f"⏱ Аптайм: {telemetry.uptime}\n"
        f"🧠 Память: {telemetry.ram}"
    )
