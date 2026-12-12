from __future__ import annotations

from pydantic import BaseModel


class PhoneTelemetry(BaseModel):
    battery_capacity: str = "н/д"
    battery_status: str = "н/д"
    temperature: str = "н/д"
    uptime: str = "н/д"
    ram: str = "н/д"
