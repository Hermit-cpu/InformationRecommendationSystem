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
from .models.catalog import Source
from .models.feed import AlgorithmConfig, RuntimeConfig
from .models.jobs import Job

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


def create_local_user(
    username: str, password: str, role: str, display_name: str
) -> None:
    """仅用于本地联调/E2E；账号不强制首次改密。"""
    db = SessionLocal()
    try:
        existing = db.execute(
            select(User).where(User.username_key == username.lower())
        ).scalar_one_or_none()
        if existing is not None:
            print(f"用户 {username} 已存在，跳过创建。")
            return
        db.add(
            User(
                username=username,
                username_key=username.lower(),
                display_name=display_name,
                password_hash=hash_password(password),
                role=role,
                must_change_password=False,
            )
        )
        db.commit()
        print(f"已创建本地账号 {username}（{role}）。")
    finally:
        db.close()


def build_feature_model_command(max_features: int, activate: bool) -> None:
    from .reco.features import build_feature_model

    db = SessionLocal()
    try:
        try:
            row = build_feature_model(db, max_features=max_features)
        except ValueError:
            print("没有可用于构建特征的文章。")
            return
        if activate:
            runtime = db.get(RuntimeConfig, 1)
            if runtime is None:
                print("运行配置未初始化，未启用。")
                return
            runtime.active_feature_model_id = row.id
            runtime.revision += 1
            db.commit()
        print(
            f"特征模型 {row.feature_hash[:12]}："
            f"{row.document_count} 篇，{len(row.vocabulary or [])} 词"
            f"{'，已启用' if activate else ''}。"
        )
    finally:
        db.close()


def cleanup_ai() -> None:
    from .ai.service import expire_ai

    db = SessionLocal()
    try:
        count = expire_ai(db)
        print(f"AI 到期清理完成：{count} 条记录。")
    finally:
        db.close()


def enqueue_translations(limit: int) -> None:
    from .models.catalog import ArticleVersion
    from .translate.service import configured

    db = SessionLocal()
    try:
        if not configured(db):
            print("翻译服务未配置；未创建任务。")
            return
        versions = db.execute(
            select(ArticleVersion)
            .where(ArticleVersion.translation_status == "none")
            .limit(limit)
        ).scalars().all()
        for version in versions:
            db.add(
                Job(
                    kind="translate_version",
                    access_scope="system",
                    payload={"version_id": str(version.id)},
                )
            )
        db.commit()
        print(f"已排队 {len(versions)} 个标题+摘要翻译任务。")
    finally:
        db.close()


def enqueue_fulltext(limit: int) -> None:
    from .ingest.fulltext import enqueue_fulltext_jobs

    db = SessionLocal()
    try:
        created = enqueue_fulltext_jobs(db, limit=limit)
        print(f"已排队 {created} 个全文抓取任务（仅许可来源）。")
    finally:
        db.close()


def seed_sources_command() -> None:
    from .seed_sources import seed_sources

    db = SessionLocal()
    try:
        created, updated = seed_sources(db)
        print(f"来源清单已同步：新增 {created}，更新 {updated}。")
    finally:
        db.close()


def enqueue_ingests() -> None:
    """为所有启用来源创建采集任务；worker 独立执行，不依赖页面。"""
    from .jobs.engine import create_job

    db = SessionLocal()
    try:
        sources = db.execute(
            select(Source).where(Source.enabled.is_(True))
        ).scalars().all()
        created = 0
        pending = db.execute(
            select(Job).where(
                Job.kind == "source_ingest",
                Job.state.in_(("queued", "running", "retry_wait")),
            )
        ).scalars().all()
        for source in sources:
            if any(
                (job.payload or {}).get("source_id") == str(source.id)
                for job in pending
            ):
                continue
            create_job(
                db,
                kind="source_ingest",
                access_scope="system",
                payload={"source_id": str(source.id)},
            )
            created += 1
        db.commit()
        print(f"已排队 {created} 个采集任务；请运行 worker 执行。")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="infosys 后端初始化")
    sub = parser.add_subparsers(dest="command", required=True)

    init_parser = sub.add_parser("init-admin", help="创建首个管理员")
    init_parser.add_argument("--username", required=True)
    init_parser.add_argument("--password", required=True)
    init_parser.add_argument("--display-name", default="管理员")

    sub.add_parser("cleanup-ai", help="执行 AI 结果与对话到期清理")
    sub.add_parser("seed-sources", help="同步内置来源清单")
    sub.add_parser("enqueue-ingests", help="为所有启用来源创建采集任务")
    feature_parser = sub.add_parser(
        "build-feature-model", help="构建版本化 TF-IDF 特征模型"
    )
    feature_parser.add_argument("--max-features", type=int, default=20000)
    feature_parser.add_argument("--activate", action="store_true")
    translate_parser = sub.add_parser(
        "enqueue-translations", help="为未翻译版本排队标题+摘要翻译"
    )
    translate_parser.add_argument("--limit", type=int, default=50)
    fulltext_parser = sub.add_parser(
        "enqueue-fulltext", help="为许可来源排队全文抓取"
    )
    fulltext_parser.add_argument("--limit", type=int, default=30)
    user_parser = sub.add_parser("create-local-user", help="创建本地联调账号")
    user_parser.add_argument("--username", required=True)
    user_parser.add_argument("--password", required=True)
    user_parser.add_argument("--role", default="reader", choices=("reader", "admin"))
    user_parser.add_argument("--display-name", default="联调账号")

    args = parser.parse_args()
    if args.command == "init-admin":
        ensure_runtime_config()
        init_admin(args.username, args.password, args.display_name)
    elif args.command == "cleanup-ai":
        cleanup_ai()
    elif args.command == "seed-sources":
        ensure_runtime_config()
        seed_sources_command()
    elif args.command == "enqueue-ingests":
        enqueue_ingests()
    elif args.command == "build-feature-model":
        build_feature_model_command(args.max_features, args.activate)
    elif args.command == "enqueue-translations":
        enqueue_translations(args.limit)
    elif args.command == "enqueue-fulltext":
        enqueue_fulltext(args.limit)
    elif args.command == "create-local-user":
        create_local_user(
            args.username, args.password, args.role, args.display_name
        )


if __name__ == "__main__":
    main()
