"""个人兴趣、阅读状态、事件、收藏分组与笔记模型。"""

import uuid

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base
from .account import utcnow


class UserInterest(Base):
    __tablename__ = "user_interests"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE"), primary_key=True
    )
    topic_codes: Mapped[list] = mapped_column(JSONB, default=list)
    english_keywords: Mapped[list] = mapped_column(JSONB, default=list)
    topic_catalog_version: Mapped[str] = mapped_column(String(16), default="v1")
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class UserArticleState(Base):
    __tablename__ = "user_article_states"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE"), primary_key=True
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT"), primary_key=True
    )
    is_read: Mapped[bool] = mapped_column(default=False)
    last_opened_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    disliked_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class UserEvent(Base):
    __tablename__ = "user_events"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "client_event_id", name="uq_user_events_client_id"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    client_event_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True))
    article_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(32))
    received_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    client_occurred_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    snapshot_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    payload_hash: Mapped[str] = mapped_column(String(64), default="")
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (
        UniqueConstraint("user_id", "article_id", name="uq_favorites_user_article"),
        UniqueConstraint("id", "user_id", name="uq_favorites_id_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    revision: Mapped[int] = mapped_column(BigInteger, default=1)

    items: Mapped[list["FavoriteGroupItem"]] = relationship(
        back_populates="favorite",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class FavoriteGroup(Base):
    __tablename__ = "favorite_groups"
    __table_args__ = (
        UniqueConstraint("user_id", "name_key", name="uq_favorite_groups_name"),
        UniqueConstraint("id", "user_id", name="uq_favorite_groups_id_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(80))
    name_key: Mapped[str] = mapped_column(String(80))
    position: Mapped[int] = mapped_column(Integer, default=0)
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    items: Mapped[list["FavoriteGroupItem"]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",
        passive_deletes=True,
        overlaps="favorite,items",
    )


class FavoriteGroupItem(Base):
    __tablename__ = "favorite_group_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["favorite_id", "user_id"],
            ["app.favorites.id", "app.favorites.user_id"],
            name="fk_favorite_group_items_favorite",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["group_id", "user_id"],
            ["app.favorite_groups.id", "app.favorite_groups.user_id"],
            name="fk_favorite_group_items_group",
            ondelete="CASCADE",
        ),
    )

    favorite_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    group_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True))
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    favorite: Mapped[Favorite] = relationship(back_populates="items")
    group: Mapped[FavoriteGroup] = relationship(
        back_populates="items", overlaps="favorite,items"
    )


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        UniqueConstraint("user_id", "article_id", name="uq_notes_user_article"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.users.id", ondelete="CASCADE")
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("app.articles.id", ondelete="RESTRICT")
    )
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    revision: Mapped[int] = mapped_column(BigInteger, default=1)
    deleted_at: Mapped[object | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
