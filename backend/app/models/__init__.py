"""数据模型汇总导入，确保所有表注册到同一 MetaData。"""

from ..db import Base
from .account import LoginThrottle, SessionRow, User
from .ai import (
    AIConversation,
    AIInput,
    AIRun,
    AITurn,
    ModelConfig,
    TranslationConfig,
)
from .catalog import (
    Article,
    ArticleMedia,
    ArticleOrigin,
    ArticleUrlKey,
    ArticleVersion,
    ContentVersion,
    Source,
)
from .feed import (
    AlgorithmConfig,
    Curation,
    FeatureModel,
    FeedItem,
    FeedSnapshot,
    RuntimeConfig,
)
from .ingest import IngestBatch, IngestItem
from .jobs import Artifact, AuditEvent, IdempotencyRecord, Job, JobAttempt
from .personal import (
    Favorite,
    FavoriteGroup,
    FavoriteGroupItem,
    Note,
    UserArticleState,
    UserEvent,
    UserInterest,
)

__all__ = [
    "Base",
    "User",
    "SessionRow",
    "LoginThrottle",
    "ModelConfig",
    "TranslationConfig",
    "AIInput",
    "AIRun",
    "AIConversation",
    "AITurn",
    "Source",
    "Article",
    "ArticleVersion",
    "ArticleOrigin",
    "ArticleUrlKey",
    "ContentVersion",
    "ArticleMedia",
    "IngestBatch",
    "IngestItem",
    "Favorite",
    "FavoriteGroup",
    "FavoriteGroupItem",
    "Note",
    "UserArticleState",
    "UserEvent",
    "UserInterest",
    "Job",
    "JobAttempt",
    "IdempotencyRecord",
    "Artifact",
    "AuditEvent",
    "AlgorithmConfig",
    "FeatureModel",
    "RuntimeConfig",
    "Curation",
    "FeedSnapshot",
    "FeedItem",
]
