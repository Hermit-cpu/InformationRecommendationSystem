"""订阅抓取：协议、DNS 目标、重定向、超时与体积预算受控。"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx

from ..api.problems import ProblemError
from ..config import get_settings


def _validate_url(url: str) -> None:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ProblemError(422, "SOURCE_URL_INVALID", "来源地址格式无效。") from None
    if parts.scheme.lower() not in ("http", "https"):
        raise ProblemError(422, "SOURCE_URL_INVALID", "来源地址必须是 http/https。")
    if parts.username or parts.password:
        raise ProblemError(
            422, "SOURCE_URL_INVALID", "来源地址不允许携带账号密码。"
        )
    if not parts.netloc or not parts.hostname:
        raise ProblemError(422, "SOURCE_URL_INVALID", "来源地址缺少主机名。")


def _is_forbidden_address(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return any(
        (
            ip.is_private,
            ip.is_loopback,
            ip.is_link_local,
            ip.is_multicast,
            ip.is_reserved,
            ip.is_unspecified,
        )
    )


def _ensure_public_target(url: str) -> None:
    """阻止环回、私网、链路本地和云元数据地址；DNS 解析失败按抓取失败处理。"""
    if get_settings().allow_private_fetch:
        return
    parts = urlsplit(url)
    host = parts.hostname
    port = parts.port or (443 if parts.scheme == "https" else 80)
    if host is None:
        raise RuntimeError("missing_host")
    try:
        addresses = {
            info[4][0]
            for info in socket.getaddrinfo(
                host, port, type=socket.SOCK_STREAM
            )
        }
    except socket.gaierror as exc:
        raise RuntimeError("dns_resolution_failed") from exc
    if not addresses:
        raise RuntimeError("dns_resolution_failed")
    if any(_is_forbidden_address(address) for address in addresses):
        raise RuntimeError("forbidden_network_target")


def fetch_feed(url: str) -> bytes:
    """抓取订阅内容。每次重定向都重新校验目标，流式读取并限制体积。"""
    _validate_url(url)
    settings = get_settings()
    current = url
    for _ in range(4):
        _ensure_public_target(current)
        with httpx.Client(
            timeout=settings.fetch_timeout_seconds,
            follow_redirects=False,
            headers={"user-agent": "infosys-ingest/0.1"},
        ) as client:
            with client.stream("GET", current) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location", "")
                    if not location:
                        raise RuntimeError("redirect_without_location")
                    current = urljoin(current, location)
                    continue
                response.raise_for_status()
                chunks = bytearray()
                for chunk in response.iter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > settings.fetch_max_bytes:
                        raise RuntimeError("feed_too_large")
                return bytes(chunks)
    raise RuntimeError("too_many_redirects")
