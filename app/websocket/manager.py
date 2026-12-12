from __future__ import annotations

import asyncio

from fastapi import HTTPException, WebSocket, status
from starlette.websockets import WebSocketState

from app.schemas.agent import AgentAction


class ConnectionManager:
    def __init__(self) -> None:
        self.active_agent: WebSocket | None = None
        self.response_future: asyncio.Future[str] | None = None
        self._lock = asyncio.Lock()

    @property
    def is_connected(self) -> bool:
        return (
            self.active_agent is not None
            and self.active_agent.client_state == WebSocketState.CONNECTED
        )

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_agent = websocket

    def disconnect(self, websocket: WebSocket) -> None:
        if self.active_agent is websocket:
            self.active_agent = None
            if self.response_future is not None and not self.response_future.done():
                self.response_future.cancel()

    def resolve_response(self, result: str) -> None:
        if self.response_future is not None and not self.response_future.done():
            self.response_future.set_result(result)

    async def send_command(self, command: str, timeout: float = 15.0) -> str:
        async with self._lock:
            if self.active_agent is None:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="serverpipisya офлайн",
                )

            loop = asyncio.get_running_loop()
            self.response_future = loop.create_future()

            await self.active_agent.send_json(AgentAction(action=command).model_dump())

            try:
                result = await asyncio.wait_for(self.response_future, timeout=timeout)
                return str(result)
            except TimeoutError:
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="Таймаут выполнения на телефоне",
                )
            except asyncio.CancelledError:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="serverpipisya отключился",
                )
            finally:
                self.response_future = None


manager = ConnectionManager()


def get_connection_manager() -> ConnectionManager:
    return manager
