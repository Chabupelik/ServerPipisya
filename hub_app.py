import os
import asyncio
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Header, HTTPException, Query
from pydantic import BaseModel
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

load_dotenv()

HUB_SECRET = os.getenv("HUB_SECRET", "super_secret_hub_token_xyz987")
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
ALLOWED_TG_USER_ID = int(os.getenv("ALLOWED_TG_USER_ID", "0"))

# --- МЕНЕДЖЕР ПОДКЛЮЧЕНИЙ WEBSOCKET ---
class ConnectionManager:
    def __init__(self):
        self.active_agent: WebSocket | None = None
        self.response_future: asyncio.Future | None = None
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_agent = websocket

    def disconnect(self, websocket: WebSocket):
        if self.active_agent is websocket:
            self.active_agent = None
            if self.response_future and not self.response_future.done():
                self.response_future.cancel()

    async def send_command(self, cmd: str) -> str:
        async with self._lock:
            if not self.active_agent:
                raise HTTPException(status_code=503, detail="serverpipisya офлайн")

            loop = asyncio.get_running_loop()
            self.response_future = loop.create_future()

            await self.active_agent.send_json({"action": cmd})

            try:
                # Ожидаем ответ от телефона (WoL/SSH/статус) до 15 сек
                result = await asyncio.wait_for(self.response_future, timeout=15.0)
                return str(result)
            except asyncio.TimeoutError:
                raise HTTPException(status_code=504, detail="Таймаут выполнения на телефоне")
            finally:
                self.response_future = None

manager = ConnectionManager()

# --- ТЕЛЕГРАМ БОТ ---
tg_bot = Bot(token=TG_BOT_TOKEN) if TG_BOT_TOKEN else None
dp = Dispatcher()

keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="⚡ Вкл"), KeyboardButton(text="💤 Сон"), KeyboardButton(text="🛑 Выкл")],
        [KeyboardButton(text="🎬 Кино (1+2)"), KeyboardButton(text="🔄 Рестарт 3")],
        [KeyboardButton(text="🚀 Deskrift"), KeyboardButton(text="📊 Пинг"), KeyboardButton(text="📱 Сервер")]
    ],
    resize_keyboard=True
)

COMMAND_MAP = {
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

@dp.message(F.text == "/start")
async def cmd_start(msg: types.Message):
    if msg.from_user.id != ALLOWED_TG_USER_ID:
        return
    await msg.answer("Пульт управления ПК готов:", reply_markup=keyboard)

@dp.message(F.text)
async def handle_tg_command(msg: types.Message):
    if msg.from_user.id != ALLOWED_TG_USER_ID:
        return

    cmd = COMMAND_MAP.get(msg.text.strip())
    if not cmd:
        return

    rep = await msg.answer(f"⏳ Выполняю: {msg.text}...")
    try:
        res = await manager.send_command(cmd)
        await rep.edit_text(res, parse_mode="Markdown")
    except HTTPException as e:
        await rep.edit_text(f"❌ Ошибка: {e.detail}")
    except Exception as e:
        await rep.edit_text(f"❌ Ошибка: {str(e)}")

# --- ЖИЗНЕННЫЙ ЦИКЛ FASTAPI И БОТА ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    polling_task = None
    if tg_bot:
        polling_task = asyncio.create_task(dp.start_polling(tg_bot))
    yield
    if tg_bot and polling_task:
        await dp.stop_polling()
        polling_task.cancel()
        await tg_bot.session.close()

app = FastAPI(title="PC Remote Hub API", lifespan=lifespan)

class CommandRequest(BaseModel):
    command: str

# WebSocket, к которому подключается телефон
@app.websocket("/ws/agent")
async def websocket_agent_endpoint(websocket: WebSocket, token: str = Query(...)):
    if token != HUB_SECRET:
        await websocket.close(code=1008)
        return

    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if manager.response_future and not manager.response_future.done():
                manager.response_future.set_result(data.get("result", "OK"))
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)

# POST запрос для внешних интеграций
@app.post("/api/command")
async def execute_command(req: CommandRequest, x_token: str = Header(None)):
    if x_token != HUB_SECRET:
        raise HTTPException(status_code=401, detail="Неверный токен")
    res = await manager.send_command(req.command)
    return {"status": "success", "result": res}

# GET запрос для приложения HTTP Shortcuts
@app.get("/api/cmd")
async def execute_get_command(c: str = Query(...), token: str = Query(...)):
    if token != HUB_SECRET:
        raise HTTPException(status_code=401, detail="Неверный токен")
    res = await manager.send_command(c)
    return {"status": "success", "result": res}