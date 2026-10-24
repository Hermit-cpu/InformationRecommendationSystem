"""ETag 与 If-Match / If-None-Match 条件更新。"""

from __future__ import annotations

import re

from fastapi import Request

from .problems import ProblemError

_ETAG_RE = re.compile(r'^"([^"]*)"$')


def revision_etag(resource_type: str, resource_id: str, revision: int) -> str:
    return f'"{resource_type}-{resource_id}-r{revision}"'


def current_revision_from_if_match(
    request: Request, current_revision: int, resource_type: str, resource_id: str
) -> None:
    """校验 If-Match；不匹配时抛出 412。缺少头时按 400 处理。"""
    header = request.headers.get("if-match")
    if header is None:
        raise ProblemError(
            400, "PRECONDITION_REQUIRED", "缺少版本条件，请携带 If-Match 后重试。"
        )
    if header.strip() == "*":
        return
    match = _ETAG_RE.match(header.strip())
    if match is None:
        raise ProblemError(400, "INVALID_ETAG", "If-Match 格式无效。")
    expected = revision_etag(resource_type, resource_id, current_revision)
    if match.group(1) != expected[1:-1]:
        raise ProblemError(
            412,
            "REVISION_CONFLICT",
            "当前内容已被另一个页面修改，请重新读取最新内容后再保存。",
        )


def require_create_precondition(request: Request) -> None:
    """单例资源创建要求 If-None-Match: *。"""
    header = request.headers.get("if-none-match")
    if header is None or header.strip() != "*":
        raise ProblemError(
            400, "PRECONDITION_REQUIRED", "新建资源需携带 If-None-Match: *。"
        )
