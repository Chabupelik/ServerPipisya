from __future__ import annotations

import logging
import sys
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.dependencies import (
    ConnectionMgr,
    get_client_ip,
    require_internal_network,
)
from app.api.v1 import commands, websocket
from app.core.config import get_settings
from app.schemas.common import ResponseError, ResponseOK

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("serverpipisya_api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("PC Remote Hub API started")
    yield
    logger.info("PC Remote Hub API stopped")


settings = get_settings()

app = FastAPI(
    title="PC Remote Hub API",
    version="2.0.0",
    docs_url="/docs" if settings.show_docs else None,
    redoc_url="/redoc" if settings.show_docs else None,
    openapi_url="/openapi.json" if settings.show_docs else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_QUIET_LOG_PATHS = frozenset({"/health", "/ready"})


@app.middleware("http")
async def log_requests_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    start_time = time.time()
    response: Response = await call_next(request)

    if request.url.path in _QUIET_LOG_PATHS and response.status_code < 400:
        return response

    process_time_ms = (time.time() - start_time) * 1000
    client_ip = get_client_ip(request)
    url_path = (
        f"{request.url.path}?{request.url.query}"
        if request.url.query
        else request.url.path
    )

    logger.info(
        '%s - "%s %s" %s (%.2fms)',
        client_ip,
        request.method,
        url_path,
        response.status_code,
        process_time_ms,
    )
    return response


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=ResponseError(message=str(exc.detail)).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = [
        f"[{' -> '.join(str(x) for x in e['loc'])}]: {e['msg']}" for e in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ResponseError(
            message="Ошибка валидации входных данных",
            details=errors,
        ).model_dump(),
    )


@app.exception_handler(ValidationError)
async def pydantic_validation_exception_handler(
    request: Request, exc: ValidationError
) -> JSONResponse:
    errors = [
        f"[{' -> '.join(str(x) for x in e['loc'])}]: {e['msg']}" for e in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ResponseError(
            message="Ошибка валидации входных данных",
            details=errors,
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("%s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ResponseError(
            message="Внутренняя ошибка сервера. Пожалуйста, попробуйте позже."
        ).model_dump(),
    )


@app.get(
    "/health",
    response_model=ResponseOK[dict[str, str]],
    summary="Liveness check",
    dependencies=[Depends(require_internal_network)],
    include_in_schema=False,
)
async def health_check() -> ResponseOK[dict[str, str]]:
    return ResponseOK(data={"message": "API is alive"})


@app.get(
    "/ready",
    response_model=ResponseOK[dict[str, str]],
    summary="Readiness check",
    dependencies=[Depends(require_internal_network)],
    include_in_schema=False,
)
async def ready_check(
    connection_manager: ConnectionMgr,
) -> ResponseOK[dict[str, str]] | JSONResponse:
    if not connection_manager.is_connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ResponseError(
                message="Агент serverpipisya не подключён"
            ).model_dump(),
        )
    return ResponseOK(data={"api": "ok", "agent": "connected"})


app.include_router(commands.router, prefix="/api")
app.include_router(websocket.router)
