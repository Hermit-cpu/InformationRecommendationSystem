"""路由汇总。"""

from . import (
    admin_accounts,
    admin_common,
    admin_content,
    admin_sources,
    admin_translation,
    ai,
    articles,
    auth,
    feeds,
    jobs,
    library,
    me,
)

ALL_ROUTERS = (
    auth.router,
    auth.password_router,
    articles.router,
    me.router,
    library.router,
    feeds.router,
    jobs.router,
    ai.router,
    admin_sources.router,
    admin_content.router,
    admin_accounts.router,
    admin_translation.router,
)

__all__ = ["ALL_ROUTERS"]
