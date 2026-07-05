"""运行配置，全部来自环境变量。"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    # postgres
    db_host: str = "db"
    db_port: int = 5432
    db_user: str = "finance"
    db_password: str = "finance"
    db_name: str = "finance"
    # 运行
    cors_origins: str = "*"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()