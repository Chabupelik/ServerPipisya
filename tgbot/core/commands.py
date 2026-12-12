from __future__ import annotations

KEYBOARD_LAYOUT: tuple[tuple[str, ...], ...] = (
    ("⚡ Вкл", "💤 Сон", "🛑 Выкл"),
    ("🎬 Кино (1+2)", "🔄 Рестарт 3"),
    ("🚀 Deskrift", "📊 Пинг", "📱 Сервер"),
)

COMMAND_MAP: dict[str, str] = {
    "⚡ Вкл": "wake",
    "/wake": "wake",
    "💤 Сон": "sleep",
    "/sleep": "sleep",
    "🛑 Выкл": "shutdown",
    "/shutdown": "shutdown",
    "🎬 Кино (1+2)": "movie",
    "/movie": "movie",
    "🔄 Рестарт 3": "restart3",
    "/restart3": "restart3",
    "🚀 Deskrift": "deskrift",
    "/deskrift": "deskrift",
    "📊 Пинг": "ping",
    "/ping": "ping",
    "📱 Сервер": "server",
    "/server": "server",
}
