from __future__ import annotations

from pydantic import BaseModel, Field


class CommandRequest(BaseModel):
    command: str = Field(..., min_length=1)


class CommandResponse(BaseModel):
    status: str = "success"
    result: str
