from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Knowbase"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://knowbase:change-this-local-password@localhost:5432/knowbase"
    frontend_origin: str = "http://localhost:3000"
    secret_key: str = Field(
        default="local-development-only-change-me-before-deployment",
        min_length=32,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
