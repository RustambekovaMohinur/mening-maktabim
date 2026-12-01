from functools import lru_cache
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Mening Maktabim — Smart School OS API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    AUTO_CREATE_TABLES: bool = True

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/mening_maktabim",
        description="PostgreSQL connection string (local or Neon DB)",
    )

    # JWT & Security
    SECRET_KEY: str = Field(
        default="dev-insecure-secret-change-me-immediately-in-production-64chars",
        min_length=32,
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # AI Configuration
    AI_PROVIDER: str = "auto"  # auto | gemini | openai | anthropic
    GEMINI_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-2.0-flash"
    OPENAI_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_MODEL: str = "claude-3-5-haiku-latest"
    AI_HTTP_TIMEOUT_SECONDS: float = 35.0
    AI_ALLOW_DETERMINISTIC_FALLBACK: bool = True

    # School Geofence Defaults
    SCHOOL_DEFAULT_LAT: float = 41.311081
    SCHOOL_DEFAULT_LON: float = 69.240562
    SCHOOL_RADIUS_METERS: float = 150.0
    SCHOOL_TIMEZONE: str = "Asia/Tashkent"

    # API & Rate Limiting
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]
    )
    CORS_ORIGIN_REGEX: str | None = r"^https://.*\.vercel\.app$"
    RATE_LIMIT_DEFAULT: str = "120/minute"

    # Gamification Business Rules
    STAR_SHOP_GRADE_BOOST_COST: int = 20
    STAR_SHOP_MIN_ELIGIBLE_SCORE: float = 2.0
    STAR_SHOP_MAX_SCORE: float = 5.0
    DEFAULT_MAX_ANTICHEAT_VIOLATIONS: int = 2

    @field_validator("AI_PROVIDER")
    @classmethod
    def normalize_ai_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {"auto", "gemini", "openai", "anthropic"}
        if normalized not in allowed:
            raise ValueError(f"AI_PROVIDER must be one of {sorted(allowed)}")
        return normalized

    @field_validator("GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", mode="before")
    @classmethod
    def empty_str_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def build_async_database_config(self) -> tuple[str, dict[str, Any]]:
        """Normalize PostgreSQL URLs (including Neon DB sslmode/channel_binding) for asyncpg."""
        raw_url = self.DATABASE_URL.strip()
        connect_args: dict[str, Any] = {}

        if raw_url.startswith("sqlite"):
            return raw_url, connect_args

        if raw_url.startswith("postgres://"):
            raw_url = "postgresql+asyncpg://" + raw_url[len("postgres://") :]
        elif raw_url.startswith("postgresql://"):
            raw_url = "postgresql+asyncpg://" + raw_url[len("postgresql://") :]
        elif raw_url.startswith("postgresql+psycopg2://"):
            raw_url = "postgresql+asyncpg://" + raw_url[len("postgresql+psycopg2://") :]

        parsed = urlparse(raw_url)
        query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))

        # asyncpg does not accept libpq query params like sslmode or channel_binding
        sslmode = query_params.pop("sslmode", None)
        query_params.pop("channel_binding", None)

        hostname = (parsed.hostname or "").lower()
        is_neon = "neon.tech" in hostname
        is_pooler = "-pooler" in hostname

        if sslmode and sslmode.lower() in {"require", "verify-ca", "verify-full", "prefer"}:
            connect_args["ssl"] = "require"
        elif is_neon:
            connect_args["ssl"] = "require"

        # PgBouncer / Neon transaction pooler compatibility for asyncpg
        if is_neon or is_pooler:
            connect_args["statement_cache_size"] = 0

        clean_query = urlencode(query_params)
        normalized_url = urlunparse(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path,
                parsed.params,
                clean_query,
                parsed.fragment,
            )
        )
        return normalized_url, connect_args


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
