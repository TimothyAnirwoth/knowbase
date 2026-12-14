from functools import lru_cache

from pydantic import Field, model_validator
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
    chunk_size_chars: int = Field(default=1200, gt=100, le=10000)
    chunk_overlap_chars: int = Field(default=150, ge=0, le=2000)
    embedding_provider: str = "openai"
    embedding_api_key: str | None = None
    embedding_model: str = "text-embedding-3-small"
    llm_provider: str = "openai"
    llm_api_key: str | None = None
    llm_model: str = "gpt-4.1-mini"
    secret_key: str = Field(
        default="local-development-only-change-me-before-deployment",
        min_length=32,
    )
    access_token_expire_minutes: int = Field(default=15, gt=0, le=60)
    refresh_token_expire_days: int = Field(default=7, gt=0, le=90)

    @model_validator(mode="after")
    def validate_settings(self) -> "Settings":
        if self.chunk_overlap_chars >= self.chunk_size_chars:
            raise ValueError("chunk_overlap_chars must be smaller than chunk_size_chars")
        if self.embedding_provider != "openai":
            raise ValueError("Only the openai embedding provider is currently supported")
        if self.llm_provider != "openai":
            raise ValueError("Only the openai language model provider is currently supported")
        if self.app_env not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production")
        if self.app_env == "production":
            if self.secret_key == "local-development-only-change-me-before-deployment":
                raise ValueError("SECRET_KEY must be explicitly configured in production")
            if len(self.secret_key) < 48 or len(set(self.secret_key)) < 12:
                raise ValueError(
                    "Production SECRET_KEY must be at least 48 characters with high entropy"
                )
            if "change-this-local-password" in self.database_url:
                raise ValueError(
                    "DATABASE_URL must not use the local development password in production"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
