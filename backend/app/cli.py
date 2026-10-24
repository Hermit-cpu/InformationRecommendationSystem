"""初始化命令：迁移后创建首个管理员与默认运行配置。

用法：
    python -m app.cli init-admin --username admin --password <临时密码> [--display-name 管理员]
"""

from __future__ import annotations

import argparse
import json

from sqlalchemy import select

from .core.security import hash_password
from .db import SessionLocal, engine
from .models.account import User
from .models.feed import AlgorithmConfig, RuntimeConfig

BASELINE_PARAMETERS = {
    "recency_half_life_hours": 72,
    "topic_match_bonus": 0.5,
    "keyword_match_bonus": 0.3,
    "max_items": 60,
    "honest_note": "阶段4规则基线：兴趣规则匹配+时间排序，未使用训练模型",
}


def ensure_runtime_config() -> None:
    """幂等建立默认算法配置与单行运行配置。"""
    from .db import Base
    from . import models  # noqa: F401 确保表元数据注册

    db = SessionLocal()
    try:
        runtime = db.get(RuntimeConfig, 1)
        if runtime is not None:
            return
        config = AlgorithmConfig(
            algorithm="rule_based",
            schema_version=1,
            parameters=BASELINE_PARAMETERS,
            config_hash=hash_parameters(BASELINE_PARAMETERS),
            code_version="v1",
            status="ready",
        )
        db.add(config)
        db.flush()
        db.add(
            RuntimeConfig(
                id=1,
                personal_algorithm_config_id=config.id,
                world_algorithm_config_id=config.id,
            )
        )
        db.commit()
        print("已创建默认运行配置（rule_based 规则基线）。")
    finally:
        db.close()


def hash_parameters(parameters: dict) -> str:
    from .core.security import sha256_hex

    return sha256_hex(json.dumps(parameters, sort_keys=True))


def init_admin(username: str, password: str, display_name: str) -> None:
    db = SessionLocal()
    try:
        existing = db.execute(
            select(User).where(User.username_key == username.lower())
        ).scalar_one_or_none()
        if existing is not None:
            print(f"用户 {username} 已存在，跳过创建。")
            return
        user = User(
            username=username,
            username_key=username.lower(),
            display_name=display_name,
            password_hash=hash_password(password),
            role="admin",
            must_change_password=True,
        )
        db.add(user)
        db.commit()
        print(
            f"已创建管理员 {username}。首次登录后必须修改临时密码；"
            "密码不会写入日志。"
        )
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="infosys 后端初始化")
    sub = parser.add_subparsers(dest="command", required=True)

    init_parser = sub.add_parser("init-admin", help="创建首个管理员")
    init_parser.add_argument("--username", required=True)
    init_parser.add_argument("--password", required=True)
    init_parser.add_argument("--display-name", default="管理员")

    args = parser.parse_args()
    if args.command == "init-admin":
        ensure_runtime_config()
        init_admin(args.username, args.password, args.display_name)


if __name__ == "__main__":
    main()
