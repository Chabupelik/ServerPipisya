from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import verify_header_token, verify_query_token
from app.schemas.command import CommandRequest, CommandResponse
from app.services.command_service import CommandSrv

router = APIRouter(tags=["commands"])


@router.post(
    "/command",
    response_model=CommandResponse,
    dependencies=[Depends(verify_header_token)],
)
async def execute_command(
    body: CommandRequest,
    service: CommandSrv,
) -> CommandResponse:
    return await service.execute(body.command)


@router.get(
    "/cmd",
    response_model=CommandResponse,
    dependencies=[Depends(verify_query_token)],
)
async def execute_get_command(
    c: Annotated[str, Query(min_length=1)],
    service: CommandSrv,
) -> CommandResponse:
    return await service.execute(c)
