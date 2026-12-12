from __future__ import annotations

import hmac
import ipaddress
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Query, Request, status
from starlette.requests import HTTPConnection

from app.core.config import get_settings
from app.websocket.manager import ConnectionManager, get_connection_manager

ConnectionMgr = Annotated[ConnectionManager, Depends(get_connection_manager)]


def get_client_ip(request: HTTPConnection) -> str:
    cf_ip = request.headers.get("cf-connecting-ip")
    if cf_ip:
        return cf_ip.strip()

    x_real_ip = request.headers.get("x-real-ip")
    if x_real_ip:
        return x_real_ip.strip()

    x_forwarded_for = request.headers.get("x-forwarded-for")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()

    if request.client and request.client.host:
        return request.client.host

    return "unknown"


def _is_internal_ip(raw_ip: str) -> bool:
    candidate = raw_ip.strip()
    if candidate == "testclient":
        return True
    try:
        addr = ipaddress.ip_address(candidate)
        return addr.is_private or addr.is_loopback
    except ValueError:
        return False


def require_internal_network(request: Request) -> None:
    if request.headers.get("cf-connecting-ip"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not Found",
        )

    x_real_ip = request.headers.get("x-real-ip")
    if x_real_ip and not _is_internal_ip(x_real_ip):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not Found",
        )

    x_forwarded_for = request.headers.get("x-forwarded-for")
    if x_forwarded_for:
        for hop in x_forwarded_for.split(","):
            if not _is_internal_ip(hop):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Not Found",
                )

    peer_host = request.client.host if request.client else ""
    if not _is_internal_ip(peer_host):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not Found",
        )


RequireInternalNetwork = Annotated[None, Depends(require_internal_network)]


def is_valid_secret(candidate: str | None, expected: str) -> bool:
    if not expected or not candidate:
        return False
    return hmac.compare_digest(candidate, expected)


def verify_header_token(
    x_token: Annotated[str | None, Header(alias="X-Token")] = None,
) -> None:
    settings = get_settings()
    if not is_valid_secret(x_token, settings.hub_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный токен",
        )


def verify_query_token(
    token: Annotated[str, Query(...)],
) -> None:
    settings = get_settings()
    if not is_valid_secret(token, settings.hub_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный токен",
        )
