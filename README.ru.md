# ServerPipisya

[English](README.md) | **Русский**

Система удалённого управления домашним ПК через Telegram-бота и HTTP API без проброса портов на роутере: публичный хаб на VPS принимает команды и передаёт их по постоянному WebSocket-соединению локальному агенту на телефоне в домашней сети.

Агент в LAN выполняет Wake-on-LAN, проверяет доступность ПК по ICMP и запускает системные действия или задачи Windows Task Scheduler по SSH.

---

## Архитектура

Проект разделён на три независимых компонента: **Backend Hub** (`app/` на FastAPI), **Telegram Bot** (`tgbot/` на Aiogram 3) и **Phone Agent** (`agent/` на Python + WebSockets).

```text
┌──────────────────────────────┐     ┌──────────────────────────────────┐
│     Telegram (пользователь)  │     │  HTTP Shortcuts / внешние клиенты│
└──────────────┬───────────────┘     └────────────────┬─────────────────┘
               │ Polling                              │ POST /api/command
               ▼                                      │ GET  /api/cmd
┌──────────────────────────────┐     POST             │
│   Telegram Bot (tgbot/)      ├────────────────────► │
│   Aiogram 3, Reply-клавиатура│                      ▼
└──────────────────────────────┘     ┌──────────────────────────────────┐
                                     │   Backend Hub (app/, VPS :20000) │
                                     │   FastAPI, Pydantic v2, WS Hub   │
                                     └────────────────▲─────────────────┘
                                                      │ WSS /ws/agent?token=...
                                     ┌────────────────┴─────────────────┐
                                     │   Phone Agent (agent/, LAN)      │
                                     │   Alpine / OpenRC, автореконнект │
                                     └────────┬───────────────┬─────────┘
                                        WoL   │               │ SSH / Ping
                                              ▼               ▼
                                     ┌──────────────────────────────────┐
                                     │          Домашний ПК (Win)       │
                                     └──────────────────────────────────┘
```

### Слои компонентов
* **Backend Hub (`app/`):** роутеры `app/api/v1/` (`commands.py`, `websocket.py`), зависимости и проверка секрета через `hmac.compare_digest` (`app/api/dependencies.py`), сервисный слой (`app/services/`), схемы Pydantic v2 (`app/schemas/`), настройки через `pydantic-settings` (`app/core/config.py`) и синхронизированный `ConnectionManager` (`app/websocket/manager.py`).
* **Telegram Bot (`tgbot/`):** роутеры (`tgbot/routers/`), фильтры доступа по `ALLOWED_TG_USER_ID` (владелец) и `GUEST_TG_USER_IDS` (гости) (`tgbot/filters/`), `ResponseMiddleware` поверх `BotReply` (`tgbot/middlewares/`), сервис с уведомлениями владельца о действиях гостей (`tgbot/services/`), HTTP-репозиторий для общения с хабом (`tgbot/repositories/backend_api.py`) и схемы (`tgbot/schemas/`).
* **Phone Agent (`agent/`):** WebSocket-раннер с маскированием токена в логах и автореконнектом (`agent/services/ws_runner.py`), диспетчер действий (`agent/services/action_service.py`), сборщик телеметрии батареи/аптайма/RAM (`agent/services/telemetry_service.py`), клиенты WoL и SSH (`agent/clients/`), Pydantic-схемы и настройки (`agent/schemas/`, `agent/core/`).

---

## Команды и API

### Кнопки и команды Telegram-бота

Владелец (`ALLOWED_TG_USER_ID`) видит все кнопки и имеет полный доступ. Гости (`GUEST_TG_USER_IDS`, через запятую) видят и могут запускать только команды из `GUEST_ALLOWED_COMMANDS` (по умолчанию `wake,sleep,ping`); о каждом запуске команды гостем бот отправляет уведомление владельцу, а действия владельца никому не рассылаются.

| Кнопка | Команда | Действие агента |
|---|---|---|
| `⚡ Вкл` | `/wake` | Отправка Wake-on-LAN magic packet |
| `💤 Сон` | `/sleep` | `schtasks /run /tn SleepPC` по SSH |
| `🛑 Выкл` | `/shutdown` | `shutdown /s /t 1` по SSH |
| `🖥 Мониторы` | `/monitors` | Открыть inline-меню управления мониторами `1`–`3` (`SetMonitors` по SSH) |
| `🔄 Рестарт 3` | `/restart3` | `schtasks /run /tn RestartDisplay3` по SSH |
| `🚀 Deskrift` | `/deskrift` | `schtasks /run /tn RunDeskrift` по SSH |
| `📊 Пинг` | `/ping` | ICMP-пинг (`ping -c 2 -W 1`) до ПК |
| `📱 Сервер` | `/server` | Статус телефона: заряд, статус батареи, аптайм, RAM |

### HTTP и WebSocket эндпоинты

* `WS /ws/agent?token=<HUB_SECRET>` — подключение агента (код `1008` при неверном токене; таймаут ожидания ответа — `COMMAND_TIMEOUT_SECONDS`, по умолчанию 15 с).
* `POST /api/command` — выполнение команды из JSON `{"command": "<action>"}` с заголовком `X-Token: <HUB_SECRET>`.
* `GET /api/cmd?c=<action>&token=<HUB_SECRET>` — выполнение команды через GET-запрос (удобно для HTTP Shortcuts).
* `GET /health` и `GET /ready` — внутренние пробы (доступны только с приватных/loopback IP без внешних прокси-заголовков, успешные вызовы не засоряют лог; `/ready` проверяет работу API и активное WebSocket-подключение агента на телефоне, возвращая `200` или `503`).

---

## Стек технологий

| Компонент | Технологии |
|---|---|
| **Backend Hub** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, WebSockets |
| **Telegram Bot** | Python 3.12, Aiogram 3, `aiohttp`, Pydantic v2, `pydantic-settings` |
| **Phone Agent** | Python 3.12, `websockets`, Pydantic v2, `pydantic-settings`, OpenSSH, UDP WoL |
| **Инфраструктура и проверки** | Docker, Docker Compose, GitHub Actions, OpenRC, Ruff, Mypy, Pytest, Pre-commit |

---

## Структура репозитория

```text
.
├── app/                      # FastAPI хаб: api/v1, core, schemas, services, websocket
├── tgbot/                    # Telegram-бот: core, filters, keyboards, middlewares, repositories, routers, schemas, services, Dockerfile
├── agent/                    # Агент для телефона: clients (ssh, wol), core, schemas, services, tests, .env.example
├── tests/                    # Юнит-тесты Backend Hub
├── .github/workflows/        # CI/CD: параллельные проверки, сборка Docker, деплой на VPS и телефон, уведомления в Telegram
├── docker-compose.yml        # backend (127.0.0.1:20000) и bot
├── Dockerfile                # Сборка backend-образа на python:3.12-slim
├── pyproject.toml            # Конфигурация ruff и mypy
├── README.md                 # Документация на английском (основная)
├── README.ru.md              # Документация на русском
├── .pre-commit-config.yaml   # Хуки ruff, ruff-format, mypy и conventional-pre-commit
├── requirements.txt          # Зависимости backend
├── requirements-dev.txt      # Зависимости для разработки и CI
└── .env.example              # Шаблон переменных окружения для VPS
```

---

## Сборка и запуск

### 1. Серверная часть (VPS, Docker Compose)

1. Клонируйте репозиторий и создайте `.env`:
   ```bash
   git clone https://github.com/Chabupelik/ServerPipisya.git
   cd ServerPipisya
   cp .env.example .env
   ```

2. Заполните `.env`:
   ```env
   HUB_SECRET=put_random_secret_here
   TG_BOT_TOKEN=1234567890:example_bot_token
   ALLOWED_TG_USER_ID=123456789
   GUEST_TG_USER_IDS=
   GUEST_ALLOWED_COMMANDS=wake,sleep,ping
   BACKEND_URL=http://backend:20000
   SHOW_DOCS=False
   COMMAND_TIMEOUT_SECONDS=15.0
   ```

3. Запустите сервисы:
   ```bash
   docker compose up -d --build
   ```
   Backend слушает `127.0.0.1:20000` — перед ним рекомендуется поставить Nginx/Caddy с TLS для проксирования `/ws/agent` и `/api/`.

### 2. Агент на телефоне (Alpine / OpenRC)

1. Создайте `.env` в корне репозитория на телефоне (или `agent/.env`) по шаблону [agent/.env.example](agent/.env.example):
   ```env
   VPS_WS_URL=wss://example.com/ws/agent
   HUB_SECRET=put_random_secret_here
   WIN_USER=Admin
   WIN_HOST=192.168.1.100
   WIN_MAC=00:11:22:33:44:55
   SSH_KEY_PATH=/path/to/id_rsa_win
   ```

2. Создайте виртуальное окружение и установите зависимости:
   ```bash
   python3 -m venv --system-site-packages .venv
   .venv/bin/pip install -r agent/requirements.txt
   ```

3. Настройте сервис OpenRC (`/etc/init.d/serverpipisya`) на запуск из корня проекта:
   ```sh
   directory="/home/<user>/ServerPipisya"
   command="/home/<user>/ServerPipisya/.venv/bin/python"
   command_args="-m agent.client"
   ```

### 3. CI/CD (`.github/workflows/deploy.yml`)

Пайплайн при пуше в `main`:
1. Параллельно проверяет **Bot**, **Backend** и **Agent** (`ruff check`, `ruff format --check`, `mypy`, `pytest`).
2. Проверяет `docker compose config` и собирает Docker-образы.
3. Деплоит на VPS (`deploy-vps`) и через локальный SSH-туннель на VPS (`127.0.0.1:15922`) обновляет телефон (`deploy-phone`) и перезапускает сервис. На VPS и телефоне используется `git sparse-checkout`, поэтому на сервере нет `agent/`, а на телефоне — файлов VPS; зависимости агента переустанавливаются только при изменении хэша `agent/requirements.txt`.
4. Отправляет отчёт со статусами этапов и временем выполнения (МСК) в Telegram.

Необходимые **Secrets** и **Variables** в GitHub:
* Secrets: `SERVER_IP`, `SERVER_USER`, `SSH_PRIVATE_KEY`, `BOT_TOKEN`, `TG_NOTIFY_CHAT_ID`
* Variables (опционально): `SERVER_PORT` (по умолчанию `22`), `PHONE_SSH_PORT` (по умолчанию `15922`), `PHONE_SSH_USER` (по умолчанию `SERVER_USER`)

### 4. Локальная разработка и проверки

```bash
pip install -r requirements.txt -r tgbot/requirements.txt -r agent/requirements.txt -r requirements-dev.txt
pre-commit install

ruff check app tests tgbot agent
ruff format --check app tests tgbot agent
mypy app tgbot agent
python -m pytest -v tests tgbot/tests agent/tests
```

---

## Лицензия

Проект распространяется под лицензией **[MIT](LICENSE)**.
