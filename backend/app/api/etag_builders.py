"""各资源的修订版 ETag 构造。集中在此，避免查询代码旁的字符串拼装。"""

from __future__ import annotations


def account_etag(user) -> str:
    return f'"user-{user.id}-r{user.revision}"'


def source_etag(source) -> str:
    return f'"source-{source.id}-r{source.revision}"'


def article_etag(article) -> str:
    return f'"article-{article.id}-r{article.revision}"'


def curation_etag(curation) -> str:
    return f'"curation-{curation.id}-r{curation.revision}"'


def runtime_etag(runtime) -> str:
    return f'"runtime-{runtime.id}-r{runtime.revision}"'
