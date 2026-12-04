"""Lazy SQLAlchemy database engine setup.

No automatic schema generation (create_all) or DDL is executed at startup.
The engine is created on demand only when DATABASE_URL is explicitly configured.
"""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.exceptions import ServiceNotConfiguredError


class Base(DeclarativeBase):
    """Base declarative class for SmartPC ORM models mapped to schema 'smartpc'."""


_engine: Engine | None = None
_engine_url: str | None = None
_session_factory: sessionmaker[Session] | None = None


def normalize_sqlalchemy_postgres_url(raw_url: str) -> str:
    """Ensure standard postgres/postgresql URLs use the installed psycopg v3 driver."""
    stripped = raw_url.strip()
    if stripped.startswith("postgres://"):
        return "postgresql+psycopg://" + stripped.removeprefix("postgres://")
    if stripped.startswith("postgresql://"):
        return "postgresql+psycopg://" + stripped.removeprefix("postgresql://")
    return stripped


def reset_engine() -> None:
    """Dispose and reset cached engine state (used by isolated tests)."""
    global _engine, _engine_url, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _engine_url = None
    _session_factory = None


def get_engine(settings: Settings | None = None) -> Engine:
    """Return a lazily initialized SQLAlchemy Engine if DATABASE_URL is configured."""
    global _engine, _engine_url, _session_factory
    cfg = settings or get_settings()
    if not cfg.database_url:
        raise ServiceNotConfiguredError("database")

    normalized_url = normalize_sqlalchemy_postgres_url(cfg.database_url)
    if _engine is None or _engine_url != normalized_url:
        if _engine is not None:
            _engine.dispose()
        _engine = create_engine(
            normalized_url,
            pool_pre_ping=True,
            future=True,
        )
        _engine_url = normalized_url
        _session_factory = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _engine


def get_db_session(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy Session when DATABASE_URL is configured."""
    get_engine(settings)
    assert _session_factory is not None
    session = _session_factory()
    try:
        yield session
    finally:
        session.close()
