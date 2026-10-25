"""模型协议适配：首版只实现 OpenAI 兼容 Chat Completions。"""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from ..config import get_settings
from ..ingest.fetch import _ensure_public_target, _validate_url
from ..models.ai import ModelConfig

PROTOCOL_ID = "openai_chat_completions"


class ProviderError(Exception):
    def __init__(self, message: str, *, ambiguous: bool = False) -> None:
        super().__init__(message)
        self.ambiguous = ambiguous


@dataclass
class ProviderReply:
    content: str
    usage: dict


def protocols() -> list[dict]:
    return [
        {
            "id": PROTOCOL_ID,
            "name": "OpenAI 兼容 Chat Completions",
            "description": "文本解读、引用与追问；不代表所有兼容服务能力完全一致。",
        }
    ]


def validate_config_url(base_url: str) -> None:
    base = base_url.strip().rstrip("/")
    _validate_url(base)
    _ensure_public_target(base)


def _extract_json(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:].lstrip()
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("response is not a JSON object")
    return payload


def call_chat(
    config: ModelConfig,
    *,
    api_key: str,
    messages: list[dict],
    response_json: bool = True,
) -> tuple[dict, dict]:
    settings = get_settings()
    base = config.base_url.rstrip("/")
    validate_config_url(base)
    body: dict = {
        "model": config.model_name,
        "temperature": 0.2,
        "messages": messages,
    }
    if response_json:
        body["response_format"] = {"type": "json_object"}
    try:
        response = httpx.post(
            f"{base}/chat/completions",
            headers={
                "authorization": f"Bearer {api_key}",
                "content-type": "application/json",
            },
            json=body,
            timeout=settings.ai_timeout_seconds,
        )
    except (httpx.TimeoutException, httpx.NetworkError) as exc:
        raise ProviderError("provider network failure", ambiguous=True) from exc
    if response.status_code >= 400:
        raise ProviderError(f"provider_http_{response.status_code}")
    try:
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        parsed = _extract_json(content)
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ProviderError("provider_invalid_payload") from exc
    usage_raw = payload.get("usage") or {}
    usage = {
        "input_tokens": usage_raw.get("prompt_tokens"),
        "output_tokens": usage_raw.get("completion_tokens"),
        "source": "provider" if usage_raw else "unavailable",
    }
    return parsed, usage
