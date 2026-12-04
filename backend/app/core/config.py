import os
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SQLITE_URL = "sqlite:///./railcrew_demo.db"
VERCEL_SQLITE_URL = "sqlite:////tmp/railcrew_demo.db"


def normalize_database_url(url: str) -> str:
    """Normalize Postgres schemes to psycopg3 and handle Vercel ephemeral /tmp SQLite fallback."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    APP_NAME: str = "Railway Crew Management System (Demo Prototype)"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEMO_MODE: bool = True

    SECRET_KEY: str = "change-me-in-production-demo-prototype-only"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    DATABASE_URL: str = DEFAULT_SQLITE_URL
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @model_validator(mode="after")
    def _configure_serverless_db(self) -> "Settings":
        # On Vercel / serverless functions, the code directory is read-only;
        # redirect default local SQLite path to /tmp unless an external DB is configured.
        is_serverless = bool(
            os.getenv("VERCEL")
            or os.getenv("VERCEL_ENV")
            or os.getenv("NOW_REGION")
            or os.getenv("AWS_LAMBDA_FUNCTION_NAME")
            or not os.access(".", os.W_OK)
        )
        if is_serverless and self.DATABASE_URL == DEFAULT_SQLITE_URL:
            self.DATABASE_URL = VERCEL_SQLITE_URL
        self.DATABASE_URL = normalize_database_url(self.DATABASE_URL)
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        vercel_url = os.getenv("VERCEL_URL")
        if vercel_url:
            origins.append(f"https://{vercel_url}")
        return origins

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
