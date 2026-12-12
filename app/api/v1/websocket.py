from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.api.dependencies import ConnectionMgr, is_valid_secret
from app.core.config import get_settings
from app.schemas.agent import AgentResult

logger = logging.getLogger("serverpipisya_api")

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/agent")
async def websocket_agent_endpoint(
    websocket: WebSocket,
    token: Annotated[str, Query(...)],
    connection_manager: ConnectionMgr,
) -> None:
    settings = get_settings()
    if not is_valid_secret(token, settings.hub_secret):
        await websocket.close(code=1008)
        return

    await connection_manager.connect(websocket)
    try:
        while True:
            raw_data = await websocket.receive_json()
            payload = (
                AgentResult.model_validate(raw_data)
                if isinstance(raw_data, dict)
                else AgentResult(result=str(raw_data))
            )
            connection_manager.resolve_response(payload.result)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("Agent websocket terminated with error: %s", exc)
    finally:
        connection_manager.disconnect(websocket)
