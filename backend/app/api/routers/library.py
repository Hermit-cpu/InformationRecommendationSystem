"""多组收藏、分组管理与单篇笔记。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session as DbSession

from ...db import get_db
from ...models.account import User
from ...models.catalog import Article, ArticleVersion
from ...models.personal import (
    Favorite,
    FavoriteGroup,
    FavoriteGroupItem,
    Note,
    UserArticleState,
)
from ..cursors import decode_cursor, encode_cursor
from ..deps import current_user, session_context, write_guard
from ..etag import current_revision_from_if_match, require_create_precondition
from ..problems import ProblemError
from ..serializers import (
    DEFAULT_VIEWER_STATE,
    load_media_by_version,
    load_origins_by_article,
    load_viewer_states,
    serialize_card,
)

router = APIRouter(
    prefix="/me",
    tags=["library"],
    dependencies=[Depends(session_context), Depends(write_guard)],
)

PAGE_SIZE = 20
RESERVED_GROUP_NAMES = {"全部收藏", "未分组", "all", "ungrouped"}


def _favorite_etag(favorite: Favorite) -> str:
    return f'"favorite-{favorite.id}-r{favorite.revision}"'


def _group_etag(group: FavoriteGroup) -> str:
    return f'"group-{group.id}-r{group.revision}"'


def _note_etag(note: Note) -> str:
    return f'"note-{note.id}-r{note.revision}"'


def _serialize_favorite(
    db: DbSession, user: User, favorite: Favorite, article: Article,
    version: ArticleVersion,
) -> dict:
    group_ids = [
        str(row)
        for row in db.execute(
            select(FavoriteGroupItem.group_id).where(
                FavoriteGroupItem.favorite_id == favorite.id
            )
        ).scalars()
    ]
    viewer = load_viewer_states(db, user.id, [article.id]).get(
        article.id, dict(DEFAULT_VIEWER_STATE)
    )
    origins = load_origins_by_article(db, [article.id])
    media = load_media_by_version(db, [version.id])
    return {
        "favorite_id": str(favorite.id),
        "article": serialize_card(
            article,
            version,
            origins.get(article.id, []),
            media.get(version.id, []),
            viewer,
        ),
        "group_ids": group_ids,
        "revision": favorite.revision,
        "etag": _favorite_etag(favorite),
    }


def _load_favorite_article(
    db: DbSession, favorite: Favorite
) -> tuple[Article, ArticleVersion] | None:
    article = db.get(Article, favorite.article_id)
    if article is None or article.current_version_id is None:
        return None
    version = db.get(ArticleVersion, article.current_version_id)
    if version is None:
        return None
    return article, version


class GroupCreateInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class GroupPatchInput(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    position: int | None = None


class GroupsInput(BaseModel):
    group_ids: list[uuid.UUID] = Field(max_length=50)


class NoteInput(BaseModel):
    body: str = Field(min_length=1, max_length=50000)


@router.get("/favorites")
def list_favorites(
    group_id: uuid.UUID | None = None,
    ungrouped: bool = False,
    q: str | None = None,
    cursor: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    conditions = [Favorite.user_id == user.id]
    if group_id is not None:
        group = db.get(FavoriteGroup, group_id)
        if group is None or group.user_id != user.id:
            raise ProblemError(404, "GROUP_NOT_FOUND", "分组不存在。")
        conditions.append(
            Favorite.id.in_(
                select(FavoriteGroupItem.favorite_id).where(
                    FavoriteGroupItem.group_id == group_id
                )
            )
        )
    if ungrouped:
        conditions.append(
            ~Favorite.id.in_(
                select(FavoriteGroupItem.favorite_id).where(
                    FavoriteGroupItem.user_id == user.id
                )
            )
        )
    if q:
        keyword = str(q).strip()
        conditions.append(
            or_(
                ArticleVersion.title.icontains(keyword),
                ArticleVersion.summary.icontains(keyword),
            )
        )
    filter_context = {
        "group_id": str(group_id) if group_id else "",
        "ungrouped": bool(ungrouped),
        "q": q or "",
    }
    if cursor:
        payload = decode_cursor(cursor)
        if any(
            payload.get(key) != value
            for key, value in filter_context.items()
        ):
            raise ProblemError(
                400,
                "CURSOR_EXPIRED",
                "翻页游标与当前筛选条件不匹配，请重新查询。",
            )
        conditions.append(
            (Favorite.created_at < payload["last_created"])
            | (
                (Favorite.created_at == payload["last_created"])
                & (Favorite.id < payload["last_id"])
            )
        )
    rows = (
        db.execute(
            select(Favorite, Article, ArticleVersion)
            .join(Article, Favorite.article_id == Article.id)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(*conditions)
            .order_by(Favorite.created_at.desc(), Favorite.id.desc())
            .limit(PAGE_SIZE + 1)
        )
        .all()
    )
    has_more = len(rows) > PAGE_SIZE
    rows = rows[:PAGE_SIZE]
    items = [
        _serialize_favorite(db, user, favorite, article, version)
        for favorite, article, version in rows
    ]
    next_cursor = None
    if has_more and rows:
        last = rows[-1][0]
        next_cursor = encode_cursor(
            {
                **filter_context,
                "last_created": last.created_at.isoformat(),
                "last_id": str(last.id),
            }
        )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.put("/articles/{article_id}/favorite")
def add_favorite(
    article_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    favorite = db.execute(
        select(Favorite).where(
            Favorite.user_id == user.id, Favorite.article_id == article.id
        )
    ).scalar_one_or_none()
    if favorite is None:
        favorite = Favorite(user_id=user.id, article_id=article.id)
        db.add(favorite)
        user.preference_revision += 1
        db.flush()
    pair = _load_favorite_article(db, favorite)
    if pair is None:
        raise ProblemError(404, "ARTICLE_NOT_READY", "文章暂无可用版本。")
    article_row, version = pair
    db.commit()
    return _serialize_favorite(db, user, favorite, article_row, version)


@router.delete("/articles/{article_id}/favorite")
def remove_favorite(
    article_id: uuid.UUID,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    favorite = db.execute(
        select(Favorite).where(
            Favorite.user_id == user.id, Favorite.article_id == article.id
        )
    ).scalar_one_or_none()
    if favorite is None:
        raise ProblemError(404, "FAVORITE_NOT_FOUND", "尚未收藏该文章。")
    pair = _load_favorite_article(db, favorite)
    if pair is None:
        raise ProblemError(
            409, "ARTICLE_NOT_READY", "文章暂无可用版本，暂不能取消收藏。"
        )
    snapshot = _serialize_favorite(db, user, favorite, pair[0], pair[1])
    # 取消收藏清除全部组关系；笔记与历史保留，不作负反馈。
    db.execute(
        delete(FavoriteGroupItem).where(FavoriteGroupItem.favorite_id == favorite.id)
    )
    db.delete(favorite)
    user.preference_revision += 1
    db.commit()
    return snapshot


@router.put("/articles/{article_id}/favorite/groups")
def set_favorite_groups(
    article_id: uuid.UUID,
    body: GroupsInput,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    favorite = db.execute(
        select(Favorite).where(
            Favorite.user_id == user.id, Favorite.article_id == article.id
        )
    ).scalar_one_or_none()
    if favorite is None:
        raise ProblemError(
            409, "FAVORITE_REQUIRED", "请先收藏该文章，再设置分组。"
        )
    current_revision_from_if_match(
        request, favorite.revision, "favorite", str(favorite.id)
    )
    desired = list(dict.fromkeys(body.group_ids))
    groups = {
        group.id: group
        for group in db.execute(
            select(FavoriteGroup).where(FavoriteGroup.user_id == user.id)
        ).scalars()
    }
    for group_id in desired:
        if group_id not in groups:
            raise ProblemError(
                404, "GROUP_NOT_FOUND", "分组不存在或不属于当前用户。"
            )
    existing = {
        row.group_id
        for row in db.execute(
            select(FavoriteGroupItem).where(
                FavoriteGroupItem.favorite_id == favorite.id
            )
        ).scalars()
    }
    to_add = set(desired) - existing
    to_remove = existing - set(desired)
    if to_add or to_remove:
        user.preference_revision += 1
    for group_id in to_remove:
        db.execute(
            delete(FavoriteGroupItem).where(
                FavoriteGroupItem.favorite_id == favorite.id,
                FavoriteGroupItem.group_id == group_id,
            )
        )
    for group_id in to_add:
        db.add(
            FavoriteGroupItem(
                favorite_id=favorite.id,
                group_id=group_id,
                user_id=user.id,
            )
        )
    favorite.revision += 1  # 修改组归属不新增收藏事件或推荐加分
    db.commit()
    pair = _load_favorite_article(db, favorite)
    if pair is None:
        raise ProblemError(404, "ARTICLE_NOT_READY", "文章暂无可用版本。")
    return _serialize_favorite(db, user, favorite, pair[0], pair[1])


@router.get("/favorite-groups")
def list_groups(
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    groups = (
        db.execute(
            select(FavoriteGroup)
            .where(FavoriteGroup.user_id == user.id)
            .order_by(FavoriteGroup.position, FavoriteGroup.created_at)
        )
        .scalars()
        .all()
    )
    counts = {
        row.group_id: row.count
        for row in db.execute(
            select(
                FavoriteGroupItem.group_id,
                func.count(FavoriteGroupItem.favorite_id).label("count"),
            )
            .where(FavoriteGroupItem.user_id == user.id)
            .group_by(FavoriteGroupItem.group_id)
        )
    }
    return [
        {
            "id": str(group.id),
            "name": group.name,
            "position": group.position,
            "count": counts.get(group.id, 0),
            "revision": group.revision,
            "etag": _group_etag(group),
        }
        for group in groups
    ]


@router.post("/favorite-groups")
def create_group(
    body: GroupCreateInput,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    name = body.name.strip()
    name_key = name.casefold()
    if name_key in RESERVED_GROUP_NAMES:
        raise ProblemError(
            422, "GROUP_NAME_RESERVED", "该名称为系统视图保留，不能用作分组名。"
        )
    existing = db.execute(
        select(FavoriteGroup).where(
            FavoriteGroup.user_id == user.id,
            FavoriteGroup.name_key == name_key,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ProblemError(409, "GROUP_NAME_EXISTS", "已存在同名分组。")
    max_position = db.execute(
        select(func.max(FavoriteGroup.position)).where(
            FavoriteGroup.user_id == user.id
        )
    ).scalar_one()
    group = FavoriteGroup(
        user_id=user.id,
        name=name,
        name_key=name_key,
        position=(max_position or 0) + 1,
    )
    db.add(group)
    db.commit()
    return {
        "id": str(group.id),
        "name": group.name,
        "position": group.position,
        "count": 0,
        "revision": group.revision,
        "etag": _group_etag(group),
    }


@router.patch("/favorite-groups/{group_id}")
def patch_group(
    group_id: uuid.UUID,
    body: GroupPatchInput,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    group = db.get(FavoriteGroup, group_id)
    if group is None or group.user_id != user.id:
        raise ProblemError(404, "GROUP_NOT_FOUND", "分组不存在。")
    current_revision_from_if_match(
        request, group.revision, "group", str(group.id)
    )
    if body.name is not None:
        name = body.name.strip()
        name_key = name.casefold()
        if name_key in RESERVED_GROUP_NAMES:
            raise ProblemError(
                422, "GROUP_NAME_RESERVED", "该名称为系统视图保留。"
            )
        conflict = db.execute(
            select(FavoriteGroup).where(
                FavoriteGroup.user_id == user.id,
                FavoriteGroup.name_key == name_key,
                FavoriteGroup.id != group.id,
            )
        ).scalar_one_or_none()
        if conflict is not None:
            raise ProblemError(409, "GROUP_NAME_EXISTS", "已存在同名分组。")
        group.name = name
        group.name_key = name_key
    if body.position is not None:
        group.position = body.position
    group.revision += 1
    db.commit()
    count = db.execute(
        select(func.count())
        .select_from(FavoriteGroupItem)
        .where(FavoriteGroupItem.group_id == group.id)
    ).scalar_one()
    return {
        "id": str(group.id),
        "name": group.name,
        "position": group.position,
        "count": count,
        "revision": group.revision,
        "etag": _group_etag(group),
    }


@router.delete("/favorite-groups/{group_id}")
def delete_group(
    group_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    group = db.get(FavoriteGroup, group_id)
    if group is None or group.user_id != user.id:
        raise ProblemError(404, "GROUP_NOT_FOUND", "分组不存在。")
    current_revision_from_if_match(
        request, group.revision, "group", str(group.id)
    )
    relations = db.execute(
        select(FavoriteGroupItem).where(FavoriteGroupItem.group_id == group.id)
    ).scalars().all()
    affected_favorites = {item.favorite_id for item in relations}
    db.execute(
        delete(FavoriteGroupItem).where(FavoriteGroupItem.group_id == group.id)
    )
    db.delete(group)
    db.commit()
    # 删除分组只解除该组关系；收藏、其他分组与笔记保留。
    return {
        "removed_relations": len(relations),
        "retained_favorites": len(affected_favorites),
    }


def _serialize_note(note: Note) -> dict:
    return {
        "id": str(note.id),
        "article_id": str(note.article_id),
        "body": note.body if note.deleted_at is None else None,
        "status": "deleted" if note.deleted_at is not None else "active",
        "revision": note.revision,
        "updated_at": note.updated_at.isoformat(),
        "etag": _note_etag(note),
    }


@router.get("/articles/{article_id}/note")
def get_note(
    article_id: uuid.UUID,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    note = db.execute(
        select(Note).where(
            Note.user_id == user.id, Note.article_id == article_id
        )
    ).scalar_one_or_none()
    if note is None:
        raise ProblemError(404, "NOTE_NOT_FOUND", "该文章尚未创建笔记。")
    response.headers["ETag"] = _note_etag(note)
    return _serialize_note(note)


@router.put("/articles/{article_id}/note")
def save_note(
    article_id: uuid.UUID,
    body: NoteInput,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    article = db.get(Article, article_id)
    if article is None:
        raise ProblemError(404, "ARTICLE_NOT_FOUND", "文章不存在。")
    note = db.execute(
        select(Note).where(
            Note.user_id == user.id, Note.article_id == article.id
        )
    ).scalar_one_or_none()
    if note is None:
        require_create_precondition(request)
        note = Note(user_id=user.id, article_id=article.id, body=body.body)
        db.add(note)
    else:
        current_revision_from_if_match(
            request, note.revision, "note", str(note.id)
        )
        note.body = body.body
        note.deleted_at = None  # 在已删除空壳上显式重建
    from .me import _record_event  # 复用事件记录

    _record_event(db, user, event_type="note_saved", article_id=article.id)
    note.revision = (note.revision or 0) + 1
    db.commit()
    response.headers["ETag"] = _note_etag(note)
    return _serialize_note(note)


@router.delete("/articles/{article_id}/note")
def delete_note(
    article_id: uuid.UUID,
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    note = db.execute(
        select(Note).where(
            Note.user_id == user.id, Note.article_id == article_id
        )
    ).scalar_one_or_none()
    if note is None:
        raise ProblemError(404, "NOTE_NOT_FOUND", "该文章尚未创建笔记。")
    current_revision_from_if_match(
        request, note.revision, "note", str(note.id)
    )
    note.body = None  # 清空正文，保留版本空壳阻止旧页面误写回
    note.deleted_at = note.updated_at = _utcnow()
    note.revision += 1
    db.commit()
    response.headers["ETag"] = _note_etag(note)
    return _serialize_note(note)


def _utcnow():
    from datetime import UTC, datetime

    return datetime.now(UTC)


@router.get("/notes")
def list_notes(
    q: str | None = None,
    article_id: uuid.UUID | None = None,
    group_id: uuid.UUID | None = None,
    cursor: str | None = None,
    user: User = Depends(current_user),
    db: DbSession = Depends(get_db),
):
    conditions = [
        Note.user_id == user.id,
        Note.deleted_at.is_(None),
        Note.body.is_not(None),
    ]
    if article_id is not None:
        conditions.append(Note.article_id == article_id)
    if q:
        keyword = str(q).strip()
        conditions.append(Note.body.icontains(keyword))
    if group_id is not None:
        group = db.get(FavoriteGroup, group_id)
        if group is None or group.user_id != user.id:
            raise ProblemError(404, "GROUP_NOT_FOUND", "分组不存在。")
        conditions.append(
            Note.article_id.in_(
                select(Favorite.article_id).where(
                    Favorite.user_id == user.id,
                    Favorite.id.in_(
                        select(FavoriteGroupItem.favorite_id).where(
                            FavoriteGroupItem.group_id == group_id
                        )
                    ),
                )
            )
        )
    filter_context = {
        "q": q or "",
        "article_id": str(article_id) if article_id else "",
        "group_id": str(group_id) if group_id else "",
    }
    if cursor:
        payload = decode_cursor(cursor)
        if any(
            payload.get(key) != value
            for key, value in filter_context.items()
        ):
            raise ProblemError(
                400,
                "CURSOR_EXPIRED",
                "翻页游标与当前筛选条件不匹配，请重新查询。",
            )
        conditions.append(
            (Note.updated_at < payload["last_updated"])
            | (
                (Note.updated_at == payload["last_updated"])
                & (Note.id < payload["last_id"])
            )
        )
    rows = (
        db.execute(
            select(Note, Article, ArticleVersion)
            .join(Article, Note.article_id == Article.id)
            .join(ArticleVersion, Article.current_version_id == ArticleVersion.id)
            .where(*conditions)
            .order_by(Note.updated_at.desc(), Note.id.desc())
            .limit(PAGE_SIZE + 1)
        )
        .all()
    )
    has_more = len(rows) > PAGE_SIZE
    rows = rows[:PAGE_SIZE]
    article_ids = [article.id for _, article, _ in rows]
    viewer_states = load_viewer_states(db, user.id, article_ids)
    origins = load_origins_by_article(db, article_ids)
    media = load_media_by_version(db, [version.id for _, _, version in rows])
    items = [
        {
            "note": _serialize_note(note),
            "article": serialize_card(
                article,
                version,
                origins.get(article.id, []),
                media.get(version.id, []),
                viewer_states.get(article.id, dict(DEFAULT_VIEWER_STATE)),
            ),
        }
        for note, article, version in rows
    ]
    next_cursor = None
    if has_more and rows:
        last_note = rows[-1][0]
        next_cursor = encode_cursor(
            {
                **filter_context,
                "last_updated": last_note.updated_at.isoformat(),
                "last_id": str(last_note.id),
            }
        )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}
