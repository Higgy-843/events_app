"""Shared pytest fixtures.

Every test that touches the database or logging gets a fresh, isolated
state. The fixtures here own that lifecycle so individual tests stay
focused on what they're verifying.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Provide a fresh SQLite database for each test.

    Patches ``default_db_path`` to point at a tmp directory, resets the
    engine singletons, and calls ``init_db`` so tables exist.
    """
    db = tmp_path / "test.db"
    from events_app.models import base as base_mod

    monkeypatch.setattr(base_mod, "default_db_path", lambda: db)
    base_mod.reset_engine_for_testing()
    base_mod.init_db()
    yield db
    base_mod.reset_engine_for_testing()


@pytest.fixture
def isolated_logging(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Configure logging to write into a tmp directory for the test.

    Returns the log directory so tests can assert on file contents.
    """
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    from events_app.logging_setup import config as cfg

    monkeypatch.setattr(cfg, "default_log_dir", lambda: log_dir)
    cfg.reset_for_testing()
    cfg.configure_logging(level="DEBUG", log_dir=log_dir, console=False)
    yield log_dir
    cfg.reset_for_testing()


@pytest.fixture
def fixtures_dir() -> Path:
    """Path to the test fixtures directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def original_workbook(fixtures_dir: Path) -> Path:
    """Path to the original slash-delimited workbook used in round-trip tests."""
    return fixtures_dir / "Events_workbook.xlsx"
