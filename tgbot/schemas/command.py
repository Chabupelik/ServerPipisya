from __future__ import annotations

from pydantic import BaseModel


class CommandResult(BaseModel):
    status: str
    result: str


class ApiErrorResponse(BaseModel):
    status: str = "error"
    message: str | None = None
    detail: str | None = None
