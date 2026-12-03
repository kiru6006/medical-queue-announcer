from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "Medicall Queue"
    default_timezone: str = "Asia/Kolkata"

    secret_key: str = Field(
        default="dev-only-change-me-32-bytes-minimum-secret-key",
        min_length=32,
    )
    session_cookie_name: str = "mq_session"
    csrf_cookie_name: str = "mq_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    session_ttl_minutes: int = 480
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    demo_seed_enabled: bool = True

    database_url: str = (
        "postgresql+asyncpg://medicall:medicall_dev_password@localhost:5432/medicall_queue"
    )
    cors_origins: str = "http://localhost:5173,http://localhost:5174"
    redis_url: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
