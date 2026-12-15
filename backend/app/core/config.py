from decimal import Decimal
from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "ResolvIQ"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # Server
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Database
    POSTGRES_USER: str = "resolviq"
    POSTGRES_PASSWORD: str = "changeme_local_dev_only"
    POSTGRES_DB: str = "resolviq_db"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = (
        "postgresql+asyncpg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_db"
    )
    DATABASE_SYNC_URL: str = (
        "postgresql+psycopg://resolviq:changeme_local_dev_only@localhost:5432/resolviq_db"
    )

    # Redis & Celery
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Security & JWT Foundation
    JWT_SECRET_KEY: str = "dev_only_insecure_placeholder_change_in_env"
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "resolviq-api"
    JWT_AUDIENCE: str = "resolviq-clients"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REFRESH_COOKIE_NAME: str = "resolviq_refresh_token"
    REFRESH_COOKIE_SAMESITE: str = "lax"
    REFRESH_COOKIE_SECURE: bool = False
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 5
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300

    # Phase 3: Dispute Eligibility & Evidence Storage
    DISPUTE_ELIGIBILITY_DAYS: int = 120
    EVIDENCE_STORAGE_DIR: str = "storage/evidence"
    MAX_EVIDENCE_FILE_SIZE_BYTES: int = 10 * 1024 * 1024  # 10 MB

    # Phase 6: Write-Off Approval Threshold
    WRITE_OFF_APPROVAL_THRESHOLD: Decimal = Decimal("500.00")

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | List[str]) -> List[str]:
        if isinstance(value, str) and not value.startswith("["):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value  # type: ignore[return-value]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


settings = get_settings()
