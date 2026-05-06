"""Integration tests for the repository service.

Each test runs against a fresh SQLite database. The repository functions
emit audit events; we verify both the data outcome and the audit record.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from events_app.models import Event, Launch, get_session
from events_app.services import repository as repo

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_db", "isolated_logging")]


def _read_audit(log_dir: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in (log_dir / "audit.log").read_text().splitlines()
        if line.strip()
    ]


def test_create_launch_persists_and_audits(isolated_logging: Path) -> None:
    with get_session() as session:
        launch = repo.create(
            session,
            Launch,
            ref="TEST-1",
            vehicle="Falcon 9",
            payload="Starlink-9",
        )
        assert launch.id is not None
        assert launch.ref == "TEST-1"

    records = _read_audit(isolated_logging)
    assert any(r["action"] == "entry.created" and r["entity_type"] == "launch" for r in records)


def test_create_event_persists_and_audits(isolated_logging: Path) -> None:
    with get_session() as session:
        event = repo.create(
            session,
            Event,
            ref="EVT-1",
            description="State Update",
            orbit="LEO",
        )
        assert event.id is not None

    records = _read_audit(isolated_logging)
    assert any(r["action"] == "entry.created" and r["entity_type"] == "event" for r in records)


def test_list_all_returns_in_descending_id_order() -> None:
    with get_session() as session:
        repo.create(session, Launch, ref="A")
        repo.create(session, Launch, ref="B")
        repo.create(session, Launch, ref="C")

    with get_session() as session:
        rows = repo.list_all(session, Launch)
        assert [r.ref for r in rows] == ["C", "B", "A"]


def test_list_all_ascending_option() -> None:
    with get_session() as session:
        repo.create(session, Launch, ref="A")
        repo.create(session, Launch, ref="B")

    with get_session() as session:
        rows = repo.list_all(session, Launch, descending=False)
        assert [r.ref for r in rows] == ["A", "B"]


def test_update_modifies_specified_fields_only_by_default() -> None:
    with get_session() as session:
        launch = repo.create(session, Launch, ref="ORIG", vehicle="Falcon 9", site="KSC")

    with get_session() as session:
        repo.update(session, Launch, launch.id, {"vehicle": "Atlas V"})

    with get_session() as session:
        fresh = session.get(Launch, launch.id)
        assert fresh.vehicle == "Atlas V"
        assert fresh.site == "KSC"  # unchanged
        assert fresh.ref == "ORIG"  # unchanged


def test_update_blanks_unspecified_when_requested() -> None:
    """When the GUI saves a partially-filled form, blankable fields should clear."""
    with get_session() as session:
        launch = repo.create(
            session, Launch, ref="ORIG", vehicle="Falcon 9", site="KSC", orbit="LEO"
        )

    with get_session() as session:
        repo.update(
            session,
            Launch,
            launch.id,
            {"vehicle": "Atlas V"},
            blank_unspecified=True,
            blankable_attrs={"ref", "vehicle", "site", "orbit"},
        )

    with get_session() as session:
        fresh = session.get(Launch, launch.id)
        assert fresh.vehicle == "Atlas V"
        assert fresh.site is None  # blanked
        assert fresh.orbit is None  # blanked


def test_update_returns_none_for_missing_id() -> None:
    with get_session() as session:
        result = repo.update(session, Launch, 99999, {"ref": "X"})
        assert result is None


def test_update_emits_audit_with_changed_keys(isolated_logging: Path) -> None:
    with get_session() as session:
        launch = repo.create(session, Launch, ref="ORIG", vehicle="Falcon 9")

    with get_session() as session:
        repo.update(session, Launch, launch.id, {"vehicle": "Atlas V"})

    records = _read_audit(isolated_logging)
    update_events = [r for r in records if r["action"] == "entry.updated"]
    assert len(update_events) == 1
    assert "vehicle" in update_events[0]["details"]["changed"]


def test_delete_removes_row_and_audits(isolated_logging: Path) -> None:
    with get_session() as session:
        launch = repo.create(session, Launch, ref="DOOMED")

    with get_session() as session:
        deleted = repo.delete(session, Launch, launch.id)
        assert deleted is True

    with get_session() as session:
        assert session.get(Launch, launch.id) is None

    records = _read_audit(isolated_logging)
    assert any(r["action"] == "entry.deleted" for r in records)


def test_delete_returns_false_for_missing_id() -> None:
    with get_session() as session:
        assert repo.delete(session, Launch, 99999) is False
