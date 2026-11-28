from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://monitor:monitorpass@localhost:5432/uptime_monitor"
    worker_tick_seconds: int = Field(default=10, ge=5)
    request_timeout_seconds: float = Field(default=10.0, gt=0)
    check_concurrency: int = Field(default=10, ge=1, le=100)
    slack_webhook_url: str | None = None
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
