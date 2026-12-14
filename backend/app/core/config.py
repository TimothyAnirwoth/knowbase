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
    database_url: str = (
        "postgresql+asyncpg://knowbase:change-this-local-password@localhost:5432/knowbase"
    )
    frontend_origin: str = "http://localhost:3000"
    storage_driver: str = "local"
    storage_local_path: str = "../.data/uploads"
    max_upload_size_bytes: int = Field(default=20 * 1024 * 1024, gt=0, le=100 * 1024 * 1024)
    secret_key: str = Field(
        default="local-development-only-change-me-before-deployment",
        min_length=32,
    )
    access_token_expire_minutes: int = Field(default=15, gt=0, le=60)
    refresh_token_expire_days: int = Field(default=7, gt=0, le=90)


@lru_cache
def get_settings() -> Settings:
    return Settings()
