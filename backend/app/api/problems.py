"""RFC 9457 风格的统一错误响应。"""

from __future__ import annotations

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

TITLES: dict[int, str] = {
    400: "请求无效",
    401: "需要登录",
    403: "没有权限执行该操作",
    404: "对象不存在",
    409: "请求与当前状态冲突",
    410: "内容已过期",
    412: "内容已被另一个页面修改",
    422: "字段或参数不符合要求",
    429: "请求过于频繁",
    501: "该功能尚未实现",
    503: "服务暂时不可用",
}


class ProblemError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        detail: str,
        *,
        title: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self.code = code
        self.detail = detail
        self.title = title or TITLES.get(status, "请求失败")
        self.headers = headers or {}
        super().__init__(code)


def problem_response(
    status: int,
    code: str,
    detail: str,
    request: Request,
    *,
    title: str | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {
        "type": "about:blank",
        "title": title or TITLES.get(status, "请求失败"),
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": getattr(request.state, "request_id", "unknown"),
        "retryable": status in (429, 503),
    }
    return JSONResponse(
        status_code=status,
        content=body,
        media_type="application/problem+json",
        headers=headers,
    )


async def problem_error_handler(request: Request, exc: ProblemError) -> JSONResponse:
    return problem_response(
        exc.status, exc.code, exc.detail, request,
        title=exc.title, headers=exc.headers,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code = f"HTTP_{exc.status_code}"
    detail = str(exc.detail)
    headers = getattr(exc, "headers", None) or {}
    return problem_response(
        exc.status_code, code, detail, request, headers=headers
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(part) for part in first.get("loc", [])[1:]) or "请求"
    detail = f"{loc} 不符合要求：{first.get('msg', '字段无效')}"
    return problem_response(422, "VALIDATION_FAILED", detail, request)


async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    return problem_response(
        500, "INTERNAL_ERROR", "服务器内部错误，请稍后重试。", request
    )
