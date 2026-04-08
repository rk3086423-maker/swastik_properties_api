"""
Application settings.

Load order:
1. Optional: `load_dotenv()` reads `.env` into `os.environ` (local dev).
2. `Settings()` reads from `os.environ`. Values there override Python defaults below.

Defaults on fields apply only when the variable is not set — they never override
a real environment variable or a value loaded from `.env` before `Settings()`.

Production: set `LOAD_DOTENV=false` (or `0`) so `.env` is not read; inject env
vars via Docker/K8s/host.
"""
from functools import lru_cache
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT = Path(__file__).resolve().parent.parent

# Local dev: merge `.env` into the process environment (does not override existing env).
# Production: set LOAD_DOTENV=false and configure env on the platform.
if os.getenv("LOAD_DOTENV", "true").lower() in ("1", "true", "yes"):
    load_dotenv(_ROOT / ".env", override=False)


class Settings(BaseSettings):
    """
    Env var names (Pydantic Settings v2): `DATABASE_URL`, `JWT_SECRET`, etc.
    See `.env.example`.
    """

    model_config = SettingsConfigDict(
        env_file=None,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Required — must be set in `.env` or the environment
    database_url: str
    jwt_secret: str

    # Optional — defaults used only if unset
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080

    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    auto_create_tables: bool = True

    @field_validator("database_url", mode="before")
    @classmethod
    def strip_database_url(cls, v: object) -> str:
        if not isinstance(v, str):
            return v  # type: ignore[return-value]
        # Trim whitespace / BOM; strip accidental quotes from .env
        return v.strip().strip("\ufeff").strip('"').strip("'")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    get_settings.cache_clear()
    from app.database import reset_engine

    reset_engine()
    return get_settings()
