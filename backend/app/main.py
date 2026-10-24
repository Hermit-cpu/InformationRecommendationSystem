"""infosys API 应用工厂。"""

from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api.problems import (
    ProblemError,
    http_exception_handler,
    problem_error_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from .api.routers import ALL_ROUTERS
from .config import get_settings

logger = logging.getLogger("infosys.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    inline_worker = None
    if settings.dev_inline_worker:
        from .jobs.worker import InlineWorker

        inline_worker = InlineWorker()
        inline_worker.start()
        logger.warning("开发模式：内嵌 worker 线程已启动（生产环境请使用独立 worker 进程）")
    yield
    if inline_worker is not None:
        inline_worker.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="infosys API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request.state.request_id = request.headers.get("x-request-id") or str(
            uuid.uuid4()
        )
        response = await call_next(request)
        response.headers["x-request-id"] = request.state.request_id
        # 含身份与个人状态的响应不做跨账号缓存
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("cache-control", "no-store")
        return response

    if settings.additional_allowed_origins:
        # 仅显式登记的开发源；未登记时 CORS 中间件不启用，浏览器同站访问。
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[origin.rstrip("/") for origin in settings.additional_allowed_origins],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.add_exception_handler(ProblemError, problem_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    for router in ALL_ROUTERS:
        app.include_router(router, prefix="/api/v1")

    @app.get("/api/v1/health", tags=["ops"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()
