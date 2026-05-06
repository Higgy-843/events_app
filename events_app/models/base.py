"""Database engine, session factory, and initialisation helpers.

A single engine is shared across the application for the prototype's
single-user model. SQLite enforces serial writes via its own locking, so
``check_same_thread=False`` is safe here as long as we do not share a
:class:`~sqlalchemy.orm.Session` across threads.

The ``WAL`` journal mode is enabled to give the GUI thread non-blocking
reads while a background timer thread (used in later iterations) writes
audit-related state.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


def utc_now() -> datetime:
    """Return the current UTC time, timezone-aware."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class AuditMixin:
    """Adds ``created_at`` and ``updated_at`` columns to a model.

    These columns are populated server-side (well, ORM-side) so model code
    does not need to remember to set them. ``updated_at`` advances on every
    flush via SQLAlchemy's ``onupdate`` mechanism.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


def default_db_path() -> Path:
    r"""Return the platform-appropriate SQLite file path.

    Windows: ``%APPDATA%\\Bluestaq\\EventsApp\\events.db``.
    Other:   ``$XDG_DATA_HOME/bluestaq/events_app/events.db`` or
             ``~/.bluestaq/events_app/events.db``.
    """
    if os.name == "nt":
        root = os.environ.get("APPDATA") or str(Path.home())
        base = Path(root) / "Bluestaq" / "EventsApp"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = (
            Path(xdg) / "bluestaq" / "events_app"
            if xdg
            else Path.home() / ".bluestaq" / "events_app"
        )
    base.mkdir(parents=True, exist_ok=True)
    return base / "events.db"


# Module-level singletons. Assigned by :func:`get_engine` on first use and
# reset by :func:`reset_engine_for_testing`.
_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def _enable_sqlite_pragmas(dbapi_conn: Any, _conn_record: Any) -> None:
    """Apply SQLite pragmas on every new connection.

    - ``foreign_keys=ON`` enforces FK constraints (off by default in SQLite).
    - ``journal_mode=WAL`` gives non-blocking reads with concurrent writes.
    - ``synchronous=NORMAL`` is the standard recommendation with WAL.
    """
    cursor = dbapi_conn.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


def get_engine(db_path: Path | None = None) -> Engine:
    """Return the singleton SQLAlchemy engine.

    Args:
        db_path: Optional override for the SQLite file path. Used in tests.

    Returns:
        The active engine.
    """
    global _engine, _SessionLocal
    if _engine is None:
        path = db_path or default_db_path()
        _engine = create_engine(
            f"sqlite:///{path}",
            echo=False,
            future=True,
            connect_args={"check_same_thread": False},
        )
        event.listen(_engine, "connect", _enable_sqlite_pragmas)
        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def get_session() -> Session:
    """Return a new session bound to the singleton engine."""
    if _SessionLocal is None:
        get_engine()
    if _SessionLocal is None:  # pragma: no cover - guarded by get_engine above
        raise RuntimeError("Session factory not initialised; call get_engine() first")
    return _SessionLocal()


def init_db(db_path: Path | None = None) -> None:
    """Create all tables if they do not exist.

    Idempotent. Subsequent calls do nothing. Should be called once at app
    start; Alembic handles schema evolution thereafter.
    """
    engine = get_engine(db_path)
    # Ensure model modules register their tables on Base.metadata
    from events_app.models.event import Event  # noqa: F401
    from events_app.models.launch import Launch  # noqa: F401

    Base.metadata.create_all(engine)


def reset_engine_for_testing() -> None:
    """Discard the singleton engine and session factory.

    Tests use this to swap the database path between test cases. Production
    code must not call this.
    """
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
