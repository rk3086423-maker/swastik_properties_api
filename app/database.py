import logging
from collections.abc import AsyncGenerator
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings

logger = logging.getLogger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _async_database_url(url: str) -> str:
    """
    SQLAlchemy async needs an async driver in the URL.

    - `postgresql://...` defaults to psycopg2 (sync) → rewrite to `postgresql+asyncpg://`
    - `postgres://...` → same
    - `sqlite://...` → `sqlite+aiosqlite://`
    """
    u = url.strip()
    if u.startswith("sqlite+aiosqlite://"):
        return u
    if u.startswith("sqlite://"):
        return "sqlite+aiosqlite://" + u[len("sqlite://") :]

    if u.startswith("postgres://"):
        u = "postgresql://" + u[len("postgres://") :]

    if u.startswith("postgresql+asyncpg://"):
        return u

    if u.startswith("postgresql://"):
        logger.info(
            "DATABASE_URL uses postgresql:// without +asyncpg; using asyncpg (postgresql+asyncpg://)."
        )
        return "postgresql+asyncpg://" + u[len("postgresql://") :]

    return u


def _ensure_ssl_query(url: str) -> str:
    """Supabase requires TLS; add ssl=require if missing (common asyncpg + Supabase setup)."""
    parsed = urlparse(url)
    if "supabase" not in (parsed.hostname or "").lower():
        return url
    q = parse_qs(parsed.query)
    if any(k.lower() in ("ssl", "sslmode") for k in q):
        return url
    q["ssl"] = ["require"]
    new_query = urlencode(q, doseq=True)
    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        )
    )


def _validate_and_log_url(url: str) -> None:
    try:
        mu = make_url(url)
    except Exception as e:
        raise ValueError(
            "DATABASE_URL is not a valid SQLAlchemy URL. "
            "If your password has @, #, or :, URL-encode it (e.g. @ → %40)."
        ) from e
    if not mu.host:
        raise ValueError(
            "DATABASE_URL has no host (check .env for line breaks, spaces, or a missing @host part)."
        )
    logger.info("Database host=%s port=%s db=%s", mu.host, mu.port, mu.database)


def get_engine() -> AsyncEngine:
    """Single async engine per process, built from DATABASE_URL the first time it is needed."""
    global _engine
    if _engine is None:
        raw = get_settings().database_url
        normalized = _ensure_ssl_query(_async_database_url(raw))
        _validate_and_log_url(normalized)
        _engine = create_async_engine(
            normalized,
            echo=False,
            poolclass=NullPool,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


def reset_engine() -> None:
    """Drop cached engine/session factory (e.g. after reload_settings())."""
    global _engine, _session_factory
    _engine = None
    _session_factory = None


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
