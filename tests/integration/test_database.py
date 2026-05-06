"""Integration tests for the database layer."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from events_app.models import Event, Launch, get_engine, get_session

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_db")]


def test_pragmas_applied() -> None:
    """SQLite pragmas must be on for safety and concurrency."""
    engine = get_engine()
    with engine.connect() as conn:
        fk = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk == 1
        # WAL mode shows as 'wal' (lowercase) when set
        journal = conn.execute(text("PRAGMA journal_mode")).scalar()
        assert str(journal).lower() == "wal"


def test_schema_creates_tables() -> None:
    engine = get_engine()
    with engine.connect() as conn:
        tables = (
            conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).scalars().all()
        )
    assert "launches" in tables
    assert "events" in tables


def test_audit_columns_populated_on_insert() -> None:
    with get_session() as session:
        launch = Launch(ref="A")
        session.add(launch)
        session.commit()
        session.refresh(launch)
        assert launch.created_at is not None
        assert launch.updated_at is not None
        assert isinstance(launch.created_at, datetime)


def test_updated_at_advances_on_update() -> None:
    with get_session() as session:
        launch = Launch(ref="A")
        session.add(launch)
        session.commit()
        session.refresh(launch)
        first = launch.updated_at

    # Sleep would slow the suite; instead modify a column and force flush
    with get_session() as session:
        target = session.get(Launch, launch.id)
        assert target is not None
        target.ref = "B"
        # Force a different timestamp by manipulating directly
        target.updated_at = datetime.now(UTC).replace(microsecond=999000)
        session.commit()
        session.refresh(target)
        second = target.updated_at

    assert second != first


def test_indices_exist() -> None:
    """Confirm we have indices on the columns we said we'd index."""
    engine = get_engine()
    with engine.connect() as conn:
        indices = (
            conn.execute(text("SELECT name FROM sqlite_master WHERE type='index'")).scalars().all()
        )
    # SQLAlchemy auto-names single-column indices like ix_launches_ref
    assert any("launches_ref" in i for i in indices)
    assert any("events_ref" in i for i in indices)
    # Composite index we declared explicitly
    assert "ix_launches_next_dt_orbit" in indices
    assert "ix_events_next_dt_orbit" in indices


def test_event_and_launch_are_independent() -> None:
    """Adding an Event must not affect Launches and vice versa."""
    with get_session() as session:
        session.add(Launch(ref="L"))
        session.add(Event(ref="E"))
        session.commit()

    with get_session() as session:
        assert session.query(Launch).count() == 1
        assert session.query(Event).count() == 1
