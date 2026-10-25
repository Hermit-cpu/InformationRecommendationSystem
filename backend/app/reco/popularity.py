"""站内热度：截止当前时间的打开事件与当前收藏，按用户/文章去重。"""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.personal import Favorite, UserEvent


def popularity_scores(
    db: Session, article_ids: list[uuid.UUID], window_days: int = 7
) -> tuple[dict[uuid.UUID, float], bool]:
    if not article_ids:
        return {}, False
    since = datetime.now(UTC) - timedelta(days=max(window_days, 1))
    counts: Counter[uuid.UUID] = Counter()
    rows = db.execute(
        select(
            UserEvent.article_id,
            func.count(func.distinct(UserEvent.user_id)),
        )
        .where(
            UserEvent.article_id.in_(article_ids),
            UserEvent.event_type == "detail_open",
            UserEvent.received_at >= since,
        )
        .group_by(UserEvent.article_id)
    ).all()
    for article_id, count in rows:
        if article_id is not None:
            counts[article_id] += int(count)
    rows = db.execute(
        select(
            Favorite.article_id,
            func.count(func.distinct(Favorite.user_id)),
        )
        .where(Favorite.article_id.in_(article_ids))
        .group_by(Favorite.article_id)
    ).all()
    for article_id, count in rows:
        counts[article_id] += int(count)
    if not counts:
        return {}, False
    maximum = max(counts.values())
    return {
        article_id: count / maximum for article_id, count in counts.items()
    }, True
