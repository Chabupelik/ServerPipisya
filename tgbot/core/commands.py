from __future__ import annotations

KEYBOARD_LAYOUT: tuple[tuple[str, ...], ...] = (
    ("⚡ Вкл", "💤 Сон", "🛑 Выкл"),
    ("🖥 Мониторы", "🔄 Рестарт 3"),
    ("🚀 Deskrift", "📊 Пинг", "📱 Сервер"),
)

MONITORS_TRIGGERS: frozenset[str] = frozenset({"🖥 Мониторы", "/monitors"})

COMMAND_MAP: dict[str, str] = {
    "⚡ Вкл": "wake",
    "/wake": "wake",
    "💤 Сон": "sleep",
    "/sleep": "sleep",
    "🛑 Выкл": "shutdown",
    "/shutdown": "shutdown",
    "🔄 Рестарт 3": "restart3",
    "/restart3": "restart3",
    "🚀 Deskrift": "deskrift",
    "/deskrift": "deskrift",
    "📊 Пинг": "ping",
    "/ping": "ping",
    "📱 Сервер": "server",
    "/server": "server",
}
