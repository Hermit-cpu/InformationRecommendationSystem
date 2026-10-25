"""AI 域：个人模型配置、解读、文章内追问与到期元数据。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from ...ai.inputs import InsufficientInput
from ...ai.protocols import (
    PROTOCOL_ID,
    ProviderError,
    call_chat,
    protocols,
    validate_config_url,
)
from ...ai.service import (
    cancel_run,
    create_conversation,
    create_explanation,
    create_turn,
    delete_conversation,
    delete_run,
    get_run,
    list_conversations,
    list_runs,
    list_turns,
    serialize_conversation,
    serialize_model_config,
    serialize_run,
    serialize_turn,
    user_model_config,
)
from ...config import get_settings
from ...core.crypto import encrypt_secret
from ...core.idempotency import (
    canonical_request_hash,
    ensure_same_request,
    find_or_prepare,
    require_key,
)
from ...db import get_db
from ...models.account import User
from ...models.ai import AIConversation, AIInput, AIRun, AITurn, ModelConfig
from ..deps import current_user, session_context, write_guard
from ..etag import (
    current_revision_from_if_match,
    require_create_precondition,
)
from ..problems import ProblemError

router = APIRouter(
    tags=["ai"], dependencies=[Depends(session_context), Depends(write_guard)]
)


class ModelConfigInput(BaseModel):
    protocol: str
    base_url: str = Field(min_length=1, max_length=2048)
    model_name: str = Field(min_length=1, max_length=256)
    api_key: str | None = Field(default=None, max_length=2048)
    acknowledge_possible_usage: bool = False


class ModelValidationInput(BaseModel):
    revision: int
    acknowledge_possible_usage: bool = False


class RunInput(BaseModel):
    article_id: uuid.UUID
    article_version_id: uuid.UUID
    operation: str = "article_explanation"
    generation_mode: str = "reuse_or_create"
    input_strategy: str = "prefer_body_allow_summary"
    output_language: str = "zh-CN"


class ConversationInput(BaseModel):
    root_run_id: uuid.UUID


class TurnInput(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def _model_etag(config: ModelConfig) -> str:
    return f'"model-config-{config.id}-r{config.revision}"'


@router.get("/model-protocols")
def list_protocols(user: User = Depends(current_user)):
    return protocols()


@router.get("/me/model-config")
def get_model_config(
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    config = user_model_config(db, user.id)
    if config is None:
        raise ProblemError(404, "MODEL_CONFIG_NOT_FOUND", "尚未配置个人模型。")
    response.headers["ETag"] = _model_etag(config)
    return serialize_model_config(config)


@router.put("/me/model-config")
def save_model_config(
    body: ModelConfigInput,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if body.protocol != PROTOCOL_ID:
        raise ProblemError(
            422, "UNSUPPORTED_PROTOCOL", "当前只支持 OpenAI 兼容协议。"
        )
    base_url = body.base_url.strip().rstrip("/")
    validate_config_url(base_url)
    model_name = body.model_name.strip()
    if not model_name:
        raise ProblemError(422, "MODEL_NAME_INVALID", "模型名称不能为空。")

    current = user_model_config(db, user.id)
    any_config = db.execute(
        select(ModelConfig)
        .where(ModelConfig.user_id == user.id)
        .order_by(ModelConfig.updated_at.desc())
    ).scalars().first()
    if current is None:
        require_create_precondition(request)
    else:
        current_revision_from_if_match(
            request, current.revision, "model-config", str(current.id)
        )
    target = current or any_config
    if target is not None and target.deleted_at is not None:
        target.deleted_at = None
    if target is None:
        target = ModelConfig(
            user_id=user.id,
            protocol=body.protocol,
            base_url=base_url,
            model_name=model_name,
            revision=1,
            validation_status="unvalidated",
        )
        db.add(target)
    else:
        if (
            body.api_key is None
            and (target.base_url != base_url or target.protocol != body.protocol)
        ):
            raise ProblemError(
                422,
                "MODEL_KEY_REQUIRED",
                "更换协议或服务地址时必须重新提供密钥。",
            )
        target.protocol = body.protocol
        target.base_url = base_url
        target.model_name = model_name
        target.revision += 1
        target.validation_status = "unvalidated"
        target.validation_revision = None
    if body.api_key is not None:
        key = body.api_key.strip()
        if not key or "\n" in key or "\r" in key:
            raise ProblemError(422, "MODEL_KEY_INVALID", "密钥不能为空或包含换行。")
        target.secret_ciphertext = encrypt_secret(key)
        target.secret_hint = f"…{key[-4:]}" if len(key) >= 4 else "已配置"
        target.key_version = "fernet-v1"
    if not target.secret_ciphertext:
        raise ProblemError(422, "MODEL_KEY_REQUIRED", "首次配置必须提供密钥。")
    target.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(target)
    response.headers["ETag"] = _model_etag(target)
    return serialize_model_config(target)


@router.delete("/me/model-config")
def delete_model_config(
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    config = user_model_config(db, user.id)
    if config is None:
        raise ProblemError(404, "MODEL_CONFIG_NOT_FOUND", "尚未配置个人模型。")
    current_revision_from_if_match(
        request, config.revision, "model-config", str(config.id)
    )
    config.deleted_at = datetime.now(UTC)
    config.secret_ciphertext = None
    config.secret_hint = None
    config.validation_status = "unvalidated"
    config.revision += 1
    db.commit()
    return {"ok": True}


@router.post("/me/model-config/validations")
def validate_model_config(
    body: ModelValidationInput,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if not body.acknowledge_possible_usage:
        raise ProblemError(
            422, "ACK_REQUIRED", "校验会真实调用模型，请确认可能产生用量。"
        )
    config = user_model_config(db, user.id)
    if config is None:
        raise ProblemError(404, "MODEL_CONFIG_NOT_FOUND", "尚未配置个人模型。")
    if body.revision != config.revision:
        raise ProblemError(412, "REVISION_CONFLICT", "配置版本已变化，请重新读取。")
    from ...core.crypto import decrypt_secret

    key = decrypt_secret(config.secret_ciphertext)
    if not key:
        raise ProblemError(409, "MODEL_CONFIG_REQUIRED", "密钥不可用。")
    config.validation_status = "validating"
    db.commit()
    validation_error = None
    try:
        call_chat(
            config,
            api_key=key,
            messages=[
                {
                    "role": "user",
                    "content": 'Reply with JSON {"ok": true} only.',
                }
            ],
        )
    except ProviderError as exc:
        config.validation_status = "unknown" if exc.ambiguous else "failed"
        validation_error = str(exc)
    except Exception:
        config.validation_status = "failed"
        validation_error = "internal_error"
    else:
        config.validation_status = "succeeded"
    config.validation_revision = config.revision
    db.commit()
    response.headers["ETag"] = _model_etag(config)
    result = serialize_model_config(config)
    result["validation_error"] = validation_error
    return result


@router.get("/me/ai-runs")
def list_ai_runs(
    article_id: uuid.UUID | None = None,
    article_version_id: uuid.UUID | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    return [
        serialize_run(db, row)
        for row in list_runs(
            db,
            user,
            article_id=article_id,
            version_id=article_version_id,
        )
    ]


@router.post("/me/ai-runs")
def create_ai_run(
    body: RunInput,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    if body.operation != "article_explanation":
        raise ProblemError(422, "OPERATION_INVALID", "该入口只创建文章解读。")
    run, reused = create_explanation(
        db,
        user,
        article_id=body.article_id,
        version_id=body.article_version_id,
        output_language=body.output_language,
        generation_mode=body.generation_mode,
        input_strategy=body.input_strategy,
    )
    response.status_code = 200 if reused else 202
    return serialize_run(db, run, reused=reused)


@router.get("/me/ai-runs/{run_id}")
def get_ai_run(
    run_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    return serialize_run(db, get_run(db, user, run_id))


@router.post("/me/ai-runs/{run_id}/cancellations")
def cancel_ai_run(
    run_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    return cancel_run(db, user, run_id)


@router.get("/me/ai-runs/{run_id}/input")
def get_ai_run_input(
    run_id: uuid.UUID,
    segment_key: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    run = get_run(db, user, run_id)
    row = db.get(AIInput, run.input_id) if run.input_id else None
    if row is None or row.availability != "available":
        raise ProblemError(410, "AI_INPUT_UNAVAILABLE", "输入材料已不可用。")
    segments = row.segments or []
    if segment_key:
        segments = [
            item for item in segments if item.get("segment_key") == segment_key
        ]
    return {
        "input_id": str(row.id),
        "scope": row.scope,
        "availability": row.availability,
        "truncated": row.truncated,
        "segments": segments,
    }


@router.delete("/me/ai-runs/{run_id}")
def remove_ai_run(
    run_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    delete_run(db, user, run_id)
    return {"ok": True}


@router.post("/me/article-conversations", status_code=201)
def start_conversation(
    body: ConversationInput,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    convo = create_conversation(db, user, body.root_run_id)
    return serialize_conversation(db, convo)


@router.get("/me/article-conversations")
def get_conversations(
    article_id: uuid.UUID | None = None,
    root_run_id: uuid.UUID | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    rows = list_conversations(db, user, article_id)
    if root_run_id is not None:
        rows = [row for row in rows if row.root_run_id == root_run_id]
    return [serialize_conversation(db, row) for row in rows]


@router.get("/me/article-conversations/{conversation_id}")
def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    row = db.get(AIConversation, conversation_id)
    if row is None or row.user_id != user.id:
        raise ProblemError(404, "CONVERSATION_NOT_FOUND", "对话不存在。")
    return serialize_conversation(db, row)


@router.get("/me/article-conversations/{conversation_id}/turns")
def get_turns(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    return list_turns(db, user, conversation_id)


@router.post("/me/article-conversations/{conversation_id}/turns", status_code=202)
def submit_turn(
    conversation_id: uuid.UUID,
    body: TurnInput,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    key = require_key(request)
    request_hash = canonical_request_hash(request)
    existing = find_or_prepare(
        db,
        user_id=user.id,
        operation="ai_followup",
        key=key,
        request_hash=request_hash,
    )
    if existing is not None:
        ensure_same_request(existing, request_hash)
        turn = db.get(AITurn, existing.resource_id)
        if turn is not None:
            return serialize_turn(db, turn)
    convo = db.get(AIConversation, conversation_id)
    if convo is None or convo.user_id != user.id:
        raise ProblemError(404, "CONVERSATION_NOT_FOUND", "对话不存在。")
    current_revision_from_if_match(
        request, convo.revision, "conversation", str(convo.id)
    )
    if len(body.question.strip()) > get_settings().ai_max_question_chars:
        raise ProblemError(422, "QUESTION_TOO_LONG", "问题过长，请缩短后重试。")
    return create_turn(
        db,
        user,
        conversation_id,
        question=body.question.strip(),
        request_hash=request_hash,
        idempotency_key=key,
    )


@router.delete("/me/article-conversations/{conversation_id}")
def remove_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    convo = db.get(AIConversation, conversation_id)
    if convo is None or convo.user_id != user.id:
        raise ProblemError(404, "CONVERSATION_NOT_FOUND", "对话不存在。")
    current_revision_from_if_match(
        request, convo.revision, "conversation", str(convo.id)
    )
    delete_conversation(db, user, conversation_id)
    return {"ok": True}
