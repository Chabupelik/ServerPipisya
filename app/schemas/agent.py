from __future__ import annotations

from pydantic import BaseModel


class AgentAction(BaseModel):
    action: str


class AgentResult(BaseModel):
    result: str = "OK"
