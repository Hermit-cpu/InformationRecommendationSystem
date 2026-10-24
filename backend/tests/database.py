"""测试库管理：每个测试会话用全新数据库，结构由 Alembic 迁移建立。"""

from __future__ import annotations

import os
import subprocess

TEST_DATABASE_URL = (
    "postgresql+psycopg://infosys:infosys-dev@127.0.0.1:5433/infosys_test"
)


def _run_container_command(*args: str) -> None:
    # 数据库级 DDL（dropdb/createdb）不可参数化，统一通过容器命令执行；
    # 源码内不组装 SQL 文本。
    subprocess.run(
        ["docker", "exec", "infosys-db", *args],
        check=True,
        capture_output=True,
    )


def recreate_test_database() -> None:
    _run_container_command(
        "dropdb", "--if-exists", "-U", "infosys", "infosys_test"
    )
    _run_container_command("createdb", "-U", "infosys", "infosys_test")


def setup_test_database() -> None:
    """设置环境变量、重建测试库并迁移到 head；必须在导入 app 模块之前调用。"""
    os.environ["INFOSYS_DATABASE_URL"] = TEST_DATABASE_URL
    os.environ["INFOSYS_DEV_INLINE_WORKER"] = "false"
    recreate_test_database()
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")
    from app.cli import ensure_runtime_config

    ensure_runtime_config()
