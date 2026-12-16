# ServerPipisya

**English** | [Русский](README.ru.md)

A remote home PC control system via a Telegram bot and HTTP API without router port forwarding: a public hub on a VPS accepts commands and forwards them over a persistent WebSocket connection to a local phone agent inside the home network.

The LAN agent sends Wake-on-LAN magic packets, checks PC reachability via ICMP ping, and triggers system actions or Windows Task Scheduler jobs over SSH.

---

## Architecture

The project is split into three independent components: **Backend Hub** (`app/` on FastAPI), **Telegram Bot** (`tgbot/` on Aiogram 3), and **Phone Agent** (`agent/` on Python + WebSockets).

```text
┌──────────────────────────────┐     ┌──────────────────────────────────┐
│     Telegram (user)          │     │  HTTP Shortcuts / ext. clients   │
└──────────────┬───────────────┘     └────────────────┬─────────────────┘
               │ Polling                              │ POST /api/command
               ▼                                      │ GET  /api/cmd
┌──────────────────────────────┐     POST             │
│   Telegram Bot (tgbot/)      ├────────────────────► │
│   Aiogram 3, Reply keyboard  │                      ▼
└──────────────────────────────┘     ┌──────────────────────────────────┐
                                     │   Backend Hub (app/, VPS :20000) │
                                     │   FastAPI, Pydantic v2, WS Hub   │
                                     └────────────────▲─────────────────┘
                                                      │ WSS /ws/agent?token=...
                                     ┌────────────────┴─────────────────┐
                                     │   Phone Agent (agent/, LAN)      │
                                     │   Alpine / OpenRC, auto-reconnect│
                                     └────────┬───────────────┬─────────┘
                                        WoL   │               │ SSH / Ping
                                              ▼               ▼
                                     ┌──────────────────────────────────┐
                                     │          Home PC (Windows)       │
                                     └──────────────────────────────────┘
```

### Component Layers
* **Backend Hub (`app/`):** Routers `app/api/v1/` (`commands.py`, `websocket.py`), dependencies and secret verification via `hmac.compare_digest` (`app/api/dependencies.py`), service layer (`app/services/`), Pydantic v2 schemas (`app/schemas/`), settings via `pydantic-settings` (`app/core/config.py`), and a synchronized `ConnectionManager` (`app/websocket/manager.py`).
* **Telegram Bot (`tgbot/`):** Routers (`tgbot/routers/`), access filters for `ALLOWED_TG_USER_ID` (owner) and `GUEST_TG_USER_IDS` (guests) (`tgbot/filters/`), `ResponseMiddleware` over `BotReply` (`tgbot/middlewares/`), a service that notifies the owner on guest actions (`tgbot/services/`), an HTTP repository for calling the hub (`tgbot/repositories/backend_api.py`), and schemas (`tgbot/schemas/`).
* **Phone Agent (`agent/`):** WebSocket runner with token masking in logs and auto-reconnect (`agent/services/ws_runner.py`), action dispatcher (`agent/services/action_service.py`), battery/uptime/RAM telemetry collector (`agent/services/telemetry_service.py`), WoL and SSH clients (`agent/clients/`), Pydantic schemas, and config (`agent/schemas/`, `agent/core/`).

---

## Commands and API

### Telegram Bot Buttons and Commands

The owner (`ALLOWED_TG_USER_ID`) sees all buttons and has full access. Guests (`GUEST_TG_USER_IDS`, comma-separated) only see and can invoke commands listed in `GUEST_ALLOWED_COMMANDS` (default `wake,sleep,ping`); whenever a guest triggers a command, the bot notifies the owner, whereas owner actions are never broadcast.

| Button | Command | Agent Action |
|---|---|---|
| `⚡ Вкл` | `/wake` | Send Wake-on-LAN magic packet |
| `💤 Сон` | `/sleep` | Run `schtasks /run /tn SleepPC` over SSH |
| `🛑 Выкл` | `/shutdown` | Run `shutdown /s /t 1` over SSH |
| `🖥 Мониторы` | `/monitors` | Open inline menu for monitors `1`–`3` (`SetMonitors` over SSH) |
| `🔄 Рестарт 3` | `/restart3` | Run `schtasks /run /tn RestartDisplay3` over SSH |
| `🚀 Deskrift` | `/deskrift` | Run `schtasks /run /tn RunDeskrift` over SSH |
| `📊 Пинг` | `/ping` | ICMP ping (`ping -c 2 -W 1`) to the PC |
| `📱 Сервер` | `/server` | Phone status: battery level, charging state, uptime, RAM |

### HTTP and WebSocket Endpoints

* `WS /ws/agent?token=<HUB_SECRET>` — agent connection (closes with code `1008` on invalid token; response timeout is `COMMAND_TIMEOUT_SECONDS`, default `15s`).
* `POST /api/command` — execute a command from JSON `{"command": "<action>"}` with header `X-Token: <HUB_SECRET>`.
* `GET /api/cmd?c=<action>&token=<HUB_SECRET>` — execute a command via GET request (handy for HTTP Shortcuts).
* `GET /health` and `GET /ready` — internal probes (restricted to private/loopback IPs with no external proxy headers, keeping successful calls out of logs; `/ready` verifies both API health and an active WebSocket connection from the phone agent, returning `200` or `503`).

---

## Technology Stack

| Component | Technologies |
|---|---|
| **Backend Hub** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, WebSockets |
| **Telegram Bot** | Python 3.12, Aiogram 3, `aiohttp`, Pydantic v2, `pydantic-settings` |
| **Phone Agent** | Python 3.12, `websockets`, Pydantic v2, `pydantic-settings`, OpenSSH, UDP WoL |
| **Infrastructure & QA** | Docker, Docker Compose, GitHub Actions, OpenRC, Ruff, Mypy, Pytest, Pre-commit |

---

## Repository Structure

```text
.
├── app/                      # FastAPI hub: api/v1, core, schemas, services, websocket
├── tgbot/                    # Telegram bot: core, filters, keyboards, middlewares, repositories, routers, schemas, services, Dockerfile
├── agent/                    # Phone agent: clients (ssh, wol), core, schemas, services, tests, .env.example
├── tests/                    # Backend Hub unit tests
├── .github/workflows/        # CI/CD: parallel checks, Docker build, deploy to VPS & phone, Telegram notifications
├── docker-compose.yml        # backend (127.0.0.1:20000) and bot
├── Dockerfile                # Backend container image based on python:3.12-slim
├── pyproject.toml            # Ruff and Mypy configuration
├── README.md                 # English documentation (primary)
├── README.ru.md              # Russian documentation
├── .pre-commit-config.yaml   # Hooks: ruff, ruff-format, mypy, conventional-pre-commit
├── requirements.txt          # Backend dependencies
├── requirements-dev.txt      # Development and CI dependencies
└── .env.example              # VPS environment variables template
```

---

## Build & Run

### 1. Server Setup (VPS, Docker Compose)

1. Clone the repository and create `.env`:
   ```bash
   git clone https://github.com/Chabupelik/ServerPipisya.git
   cd ServerPipisya
   cp .env.example .env
   ```

2. Fill in `.env`:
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

3. Start the services:
   ```bash
   docker compose up -d --build
   ```
   Backend listens on `127.0.0.1:20000` — place Nginx/Caddy with TLS in front to proxy `/ws/agent` and `/api/`.

### 2. Phone Agent (Alpine / OpenRC)

1. Create `.env` at the repository root on the phone (or `agent/.env`) using [agent/.env.example](agent/.env.example):
   ```env
   VPS_WS_URL=wss://example.com/ws/agent
   HUB_SECRET=put_random_secret_here
   WIN_USER=Admin
   WIN_HOST=192.168.1.100
   WIN_MAC=00:11:22:33:44:55
   SSH_KEY_PATH=/path/to/id_rsa_win
   ```

2. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv --system-site-packages .venv
   .venv/bin/pip install -r agent/requirements.txt
   ```

3. Configure the OpenRC service (`/etc/init.d/serverpipisya`) to run from the project root:
   ```sh
   directory="/home/<user>/ServerPipisya"
   command="/home/<user>/ServerPipisya/.venv/bin/python"
   command_args="-m agent.client"
   ```

### 3. CI/CD (`.github/workflows/deploy.yml`)

Pipeline on push to `main`:
1. Runs **Bot**, **Backend**, and **Agent** checks in parallel (`ruff check`, `ruff format --check`, `mypy`, `pytest`).
2. Validates `docker compose config` and builds Docker images.
3. Deploys to the VPS (`deploy-vps`) and updates the phone over a local SSH tunnel on the VPS (`127.0.0.1:15922`) before restarting the service (`deploy-phone`). Both VPS and phone use `git sparse-checkout`, so the server omits `agent/` and the phone omits VPS files; agent dependencies are reinstalled only when `agent/requirements.txt` changes.
4. Sends a status and duration report (MSK) to Telegram.

Required GitHub **Secrets** and **Variables**:
* Secrets: `SERVER_IP`, `SERVER_USER`, `SSH_PRIVATE_KEY`, `BOT_TOKEN`, `TG_NOTIFY_CHAT_ID`
* Variables (optional): `SERVER_PORT` (default `22`), `PHONE_SSH_PORT` (default `15922`), `PHONE_SSH_USER` (default `SERVER_USER`)

### 4. Local Development and Checks

```bash
pip install -r requirements.txt -r tgbot/requirements.txt -r agent/requirements.txt -r requirements-dev.txt
pre-commit install

ruff check app tests tgbot agent
ruff format --check app tests tgbot agent
mypy app tgbot agent
python -m pytest -v tests tgbot/tests agent/tests
```

---

## License

This project is licensed under the **[MIT](LICENSE)** License.
