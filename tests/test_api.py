from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

from fastapi import HTTPException, Request, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect, WebSocketState

from app.api.dependencies import require_internal_network
from app.core.config import Settings
from app.main import app as fastapi_app
from app.schemas.command import CommandResponse
from app.services.command_service import get_command_service
from app.websocket.manager import ConnectionManager, manager


class ApiAndWebsocketTests(unittest.IsolatedAsyncioTestCase):
    async def test_connection_manager_lifecycle_and_errors(self) -> None:
        conn_mgr = ConnectionManager()

        with self.assertRaises(HTTPException) as offline_ctx:
            await conn_mgr.send_command("ping")
        self.assertEqual(offline_ctx.exception.status_code, 503)
        self.assertEqual(offline_ctx.exception.detail, "serverpipisya офлайн")

        fake_ws = MagicMock(spec=WebSocket)
        fake_ws.accept = AsyncMock()
        fake_ws.send_json = AsyncMock()
        fake_ws.client_state = WebSocketState.CONNECTED

        await conn_mgr.connect(fake_ws)
        self.assertTrue(conn_mgr.is_connected)

        async def resolve_soon() -> None:
            await asyncio.sleep(0.01)
            conn_mgr.resolve_response("pong")

        task = asyncio.create_task(resolve_soon())
        result = await conn_mgr.send_command("ping", timeout=1.0)
        await task
        self.assertEqual(result, "pong")
        fake_ws.send_json.assert_awaited_with({"action": "ping"})

        with self.assertRaises(HTTPException) as timeout_ctx:
            await conn_mgr.send_command("sleep", timeout=0.02)
        self.assertEqual(timeout_ctx.exception.status_code, 504)
        self.assertEqual(timeout_ctx.exception.detail, "Таймаут выполнения на телефоне")

        async def disconnect_soon() -> None:
            await asyncio.sleep(0.01)
            conn_mgr.disconnect(fake_ws)

        disc_task = asyncio.create_task(disconnect_soon())
        with self.assertRaises(HTTPException) as disc_ctx:
            await conn_mgr.send_command("wake", timeout=1.0)
        await disc_task
        self.assertEqual(disc_ctx.exception.status_code, 503)
        self.assertFalse(conn_mgr.is_connected)

    def test_command_endpoints_auth_validation_and_success(self) -> None:
        client = TestClient(fastapi_app)
        fake_service = MagicMock()
        fake_service.execute = AsyncMock(
            return_value=CommandResponse(status="success", result="PC OK")
        )
        fastapi_app.dependency_overrides[get_command_service] = lambda: fake_service

        try:
            with patch(
                "app.api.dependencies.get_settings",
                return_value=Settings(hub_secret="top-secret"),
            ):
                missing_header = client.post("/api/command", json={"command": "ping"})
                self.assertEqual(missing_header.status_code, 401)
                self.assertEqual(missing_header.json()["message"], "Неверный токен")

                wrong_query = client.get("/api/cmd?c=ping&token=wrong")
                self.assertEqual(wrong_query.status_code, 401)
                self.assertEqual(wrong_query.json()["message"], "Неверный токен")

                empty_cmd = client.post(
                    "/api/command",
                    json={"command": ""},
                    headers={"X-Token": "top-secret"},
                )
                self.assertEqual(empty_cmd.status_code, 422)

                ok_post = client.post(
                    "/api/command",
                    json={"command": "ping"},
                    headers={"X-Token": "top-secret"},
                )
                self.assertEqual(ok_post.status_code, 200)
                self.assertEqual(
                    ok_post.json(), {"status": "success", "result": "PC OK"}
                )

                ok_get = client.get("/api/cmd?c=wake&token=top-secret")
                self.assertEqual(ok_get.status_code, 200)
                self.assertEqual(
                    ok_get.json(), {"status": "success", "result": "PC OK"}
                )
                self.assertEqual(fake_service.execute.await_count, 2)
        finally:
            fastapi_app.dependency_overrides.pop(get_command_service, None)

    def test_websocket_agent_auth_and_connection_state(self) -> None:
        client = TestClient(fastapi_app)

        with patch(
            "app.api.v1.websocket.get_settings",
            return_value=Settings(hub_secret="top-secret"),
        ):
            with self.assertRaises(WebSocketDisconnect) as bad_ws:
                with client.websocket_connect("/ws/agent?token=wrong"):
                    pass
            self.assertEqual(bad_ws.exception.code, 1008)

            with client.websocket_connect("/ws/agent?token=top-secret") as ws:
                self.assertTrue(manager.is_connected)
                ws.send_json({"result": "connected"})

            self.assertFalse(manager.is_connected)

    def test_require_internal_network_and_quiet_logs(self) -> None:
        local_req = cast(
            Request,
            SimpleNamespace(headers={}, client=SimpleNamespace(host="172.30.0.1")),
        )
        require_internal_network(local_req)

        blocked_requests: list[Any] = [
            SimpleNamespace(
                headers={"cf-connecting-ip": "1.2.3.4"},
                client=SimpleNamespace(host="172.30.0.1"),
            ),
            SimpleNamespace(
                headers={"x-real-ip": "8.8.8.8"},
                client=SimpleNamespace(host="172.30.0.1"),
            ),
            SimpleNamespace(
                headers={"x-forwarded-for": "127.0.0.1, 8.8.8.8"},
                client=SimpleNamespace(host="172.30.0.1"),
            ),
            SimpleNamespace(
                headers={},
                client=SimpleNamespace(host="8.8.8.8"),
            ),
        ]
        for req in blocked_requests:
            with self.assertRaises(HTTPException) as ctx:
                require_internal_network(cast(Request, req))
            self.assertEqual(ctx.exception.status_code, 404)

        client = TestClient(fastapi_app)
        with self.assertLogs("serverpipisya_api", level="INFO") as logs:
            r_health = client.get("/health")
            self.assertEqual(r_health.status_code, 200)

            r_ready_offline = client.get("/ready")
            self.assertEqual(r_ready_offline.status_code, 503)
            self.assertEqual(
                r_ready_offline.json(),
                {
                    "status": "error",
                    "message": "Агент serverpipisya не подключён",
                    "details": None,
                },
            )

            with patch.object(
                ConnectionManager,
                "is_connected",
                new_callable=PropertyMock,
                return_value=True,
            ):
                r_ready_online = client.get("/ready")
                self.assertEqual(r_ready_online.status_code, 200)
                self.assertEqual(
                    r_ready_online.json(),
                    {"status": "ok", "data": {"api": "ok", "agent": "connected"}},
                )

            r_ext_health = client.get("/health", headers={"X-Forwarded-For": "8.8.8.8"})
            self.assertEqual(r_ext_health.status_code, 404)

            r_ext_ready = client.get("/ready", headers={"CF-Connecting-IP": "1.2.3.4"})
            self.assertEqual(r_ext_ready.status_code, 404)

        log_output = "\n".join(logs.output)
        self.assertNotIn('"GET /health" 200', log_output)
        self.assertNotIn('"GET /ready" 200', log_output)
        self.assertIn('"GET /ready" 503', log_output)
        self.assertIn('"GET /health" 404', log_output)
        self.assertIn('"GET /ready" 404', log_output)


if __name__ == "__main__":
    unittest.main()
