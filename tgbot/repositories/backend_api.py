from __future__ import annotations

from typing import Any

import aiohttp


class BackendApiRepository:
    def __init__(
        self,
        api_base: str,
        hub_secret: str = "",
        timeout: int = 20,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.hub_secret = hub_secret
        self.timeout = timeout
        self._session: aiohttp.ClientSession | None = None

    async def open(self) -> None:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self.timeout)
            )

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def _headers(self, *, json_body: bool = False) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.hub_secret:
            headers["X-Token"] = self.hub_secret
        if json_body:
            headers["Content-Type"] = "application/json"
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> tuple[int, Any]:
        url = f"{self.api_base}{path}"
        headers = self._headers(json_body=json is not None)
        req_timeout = aiohttp.ClientTimeout(total=self.timeout)

        if self._session is not None and not self._session.closed:
            async with self._session.request(
                method,
                url,
                json=json,
                params=params,
                headers=headers,
                timeout=req_timeout,
            ) as resp:
                return await self._parse_response(resp)

        async with aiohttp.ClientSession(timeout=req_timeout) as temp_session:
            async with temp_session.request(
                method,
                url,
                json=json,
                params=params,
                headers=headers,
            ) as resp:
                return await self._parse_response(resp)

    @staticmethod
    async def _parse_response(resp: aiohttp.ClientResponse) -> tuple[int, Any]:
        try:
            data = await resp.json(content_type=None)
        except Exception:
            data = await resp.text()
        return resp.status, data

    async def send_command(self, command: str) -> tuple[int, Any]:
        return await self._request("POST", "/api/command", json={"command": command})
