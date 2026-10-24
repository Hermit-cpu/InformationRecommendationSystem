"""Application settings loaded from environment variables (prefix INFOSYS_)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INFOSYS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "infosys"
    # 开发默认指向 docker compose 里的 PostgreSQL；生产用环境变量覆盖。
    database_url: str = (
        "postgresql+psycopg://infosys:infosys-dev@127.0.0.1:5433/infosys"
    )

    # 会话与防伪
    session_cookie_name: str = "infosys_session"
    session_ttl_seconds: int = 14 * 24 * 3600
    preauth_ttl_seconds: int = 30 * 60
    cookie_secure: bool = False
    cookie_domain: str | None = None
    # 开发时浏览器源与 API 不同端口，经 Vite 代理转发；显式登记允许的来源。
    additional_allowed_origins: list[str] = []
    login_rate_limit_attempts: int = 10
    login_rate_limit_window_seconds: int = 300

    # 游标签名与 CSRF 令牌散列密钥
    cursor_secret: str = "dev-cursor-secret-change-me"
    session_secret: str = "dev-session-secret-change-me"

    # 采集预算
    fetch_timeout_seconds: float = 20.0
    fetch_max_bytes: int = 5 * 1024 * 1024
    summary_max_chars: int = 2000

    # 任务引擎
    job_lease_seconds: int = 300
    job_poll_interval_seconds: float = 1.0
    job_max_attempts: int = 3
    idempotency_ttl_hours: int = 24
    # 开发便捷：API 进程内嵌一个 worker 线程；生产/测试保持关闭，用独立 worker。
    dev_inline_worker: bool = False

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
