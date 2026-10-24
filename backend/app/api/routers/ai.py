"""AI 域接口：阶段4只提供诚实的未接入状态。

真实模型调用、密钥加密、解读/追问与到期清理在阶段6接入；
在此之前这些端点不返回任何模拟成功结果。
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from ...db import get_db
from ...models.account import User
from ..deps import current_user, session_context, write_guard
from ..problems import ProblemError

router = APIRouter(
    tags=["ai"], dependencies=[Depends(session_context), Depends(write_guard)]
)


@router.get("/model-protocols")
def list_protocols(user: User = Depends(current_user)):
    # 只返回后端确实实现的协议；openai_chat_completions 在阶段6实现后才列出。
    return []


@router.get("/me/model-config")
def get_model_config(user: User = Depends(current_user)):
    raise ProblemError(
        404, "MODEL_CONFIG_NOT_FOUND", "尚未配置个人模型。"
    )


@router.put("/me/model-config")
def save_model_config(user: User = Depends(current_user)):
    raise ProblemError(
        501,
        "AI_NOT_IMPLEMENTED",
        "个人模型配置将在阶段6接入真实实现，当前未开放。",
    )


@router.delete("/me/model-config")
def delete_model_config(user: User = Depends(current_user)):
    raise ProblemError(
        501, "AI_NOT_IMPLEMENTED", "个人模型配置将在阶段6接入真实实现。"
    )


@router.post("/me/model-config/validations")
def validate_model_config(user: User = Depends(current_user)):
    raise ProblemError(
        501, "AI_NOT_IMPLEMENTED", "模型校验将在阶段6接入真实实现。"
    )


@router.get("/me/ai-runs")
def list_ai_runs(
    article_id: uuid.UUID | None = None,
    article_version_id: uuid.UUID | None = None,
    user: User = Depends(current_user),
):
    # 真实调用尚未接入，本人不会存在历史解读结果；如实返回空列表。
    return []


@router.post("/me/ai-runs")
def create_ai_run(user: User = Depends(current_user)):
    raise ProblemError(
        409,
        "MODEL_CONFIG_REQUIRED",
        "尚未配置个人模型；AI 解读将在阶段6接入后开放。",
    )


@router.get("/me/ai-runs/{run_id}")
def get_ai_run(run_id: uuid.UUID, user: User = Depends(current_user)):
    raise ProblemError(404, "AI_RUN_NOT_FOUND", "解读结果不存在。")


@router.post("/me/article-conversations")
def create_conversation(user: User = Depends(current_user)):
    raise ProblemError(
        501,
        "AI_NOT_IMPLEMENTED",
        "文章内追问将在阶段6接入真实实现。",
    )


@router.get("/me/article-conversations")
def list_conversations(user: User = Depends(current_user)):
    return []


@router.get("/me/article-conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID, user: User = Depends(current_user)
):
    raise ProblemError(404, "CONVERSATION_NOT_FOUND", "对话不存在。")


@router.get("/me/article-conversations/{conversation_id}/turns")
def list_turns(
    conversation_id: uuid.UUID, user: User = Depends(current_user)
):
    raise ProblemError(404, "CONVERSATION_NOT_FOUND", "对话不存在。")


@router.post("/me/article-conversations/{conversation_id}/turns")
def ask_turn(
    conversation_id: uuid.UUID, user: User = Depends(current_user)
):
    raise ProblemError(
        501, "AI_NOT_IMPLEMENTED", "文章内追问将在阶段6接入真实实现。"
    )


@router.delete("/me/article-conversations/{conversation_id}")
def delete_conversation(
    conversation_id: uuid.UUID, user: User = Depends(current_user)
):
    raise ProblemError(404, "CONVERSATION_NOT_FOUND", "对话不存在。")
