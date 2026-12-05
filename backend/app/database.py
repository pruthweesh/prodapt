"""Synchronous SQLAlchemy database connection and session handling.
"""

from __future__ import annotations

import logging
from typing import Any, Generator, Optional

from fastapi import HTTPException
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models.base import Base

logger = logging.getLogger(__name__)

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker[Session]] = None


def create_engine_for_url(url: str, **kwargs: Any) -> Engine:
    """Create a SQLAlchemy engine for the given database URL.

    For SQLite URLs, enables ``PRAGMA foreign_keys=ON`` on every connection.
    For PostgreSQL URLs, enables ``pool_pre_ping=True`` by default.
    """
    engine_kwargs: dict[str, Any] = {"echo": False, "future": True}
    if url.startswith("sqlite"):
        connect_args = dict(kwargs.pop("connect_args", {}))
        connect_args.setdefault("check_same_thread", False)
        engine_kwargs["connect_args"] = connect_args
    else:
        engine_kwargs.setdefault("pool_pre_ping", True)

    engine_kwargs.update(kwargs)
    created_engine = create_engine(url, **engine_kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(created_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return created_engine


def get_engine() -> Engine:
    """Lazily initialize and return the production SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_engine_for_url(str(settings.DATABASE_URL))
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Lazily initialize and return the production sessionmaker."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
        )
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a DB session and ensures rollback on error."""
    db = get_session_factory()()
    try:
        yield db
    except HTTPException:
        try:
            db.rollback()
        except Exception:
            pass
        raise
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        logger.exception("Database transaction failed, rolled back")
        raise
    finally:
        db.close()


def verify_postgis() -> bool:
    """Verify PostGIS extension exists on the configured PostgreSQL server."""
    with get_engine().connect() as conn:
        try:
            result = conn.execute(text("SELECT postgis_full_version();"))
            _ = result.fetchone()
            return True
        except Exception as exc:
            logger.warning("PostGIS extension not found: %s", exc)
            return False
