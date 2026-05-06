"""Unit tests for the audit recorder."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from events_app.audit import AuditAction, AuditEvent, audit

pytestmark = pytest.mark.usefixtures("isolated_logging")


def _read_audit_log(log_dir: Path) -> list[dict]:
    """Parse the audit log into a list of JSON records."""
    audit_file = log_dir / "audit.log"
    if not audit_file.exists():
        return []
    return [json.loads(line) for line in audit_file.read_text().splitlines() if line.strip()]


def test_audit_event_serialises_action_as_string(isolated_logging: Path) -> None:
    audit(AuditAction.ENTRY_CREATED, entity_type="launch", entity_id=1)
    records = _read_audit_log(isolated_logging)
    assert len(records) == 1
    assert records[0]["action"] == "entry.created"
    assert records[0]["entity_type"] == "launch"
    assert records[0]["entity_id"] == 1


def test_audit_includes_default_actor(isolated_logging: Path) -> None:
    audit(AuditAction.APP_STARTED)
    records = _read_audit_log(isolated_logging)
    assert "actor" in records[0]
    assert records[0]["actor"]


def test_audit_allows_actor_override(isolated_logging: Path) -> None:
    audit(AuditAction.APP_STARTED, actor="ci-runner")
    records = _read_audit_log(isolated_logging)
    assert records[0]["actor"] == "ci-runner"


def test_audit_passes_through_extra_details(isolated_logging: Path) -> None:
    audit(
        AuditAction.WORKBOOK_IMPORTED,
        path="/tmp/test.xlsx",
        launches=5,
        events=3,
    )
    records = _read_audit_log(isolated_logging)
    details = records[0]["details"]
    assert details["path"] == "/tmp/test.xlsx"
    assert details["launches"] == 5
    assert details["events"] == 3


def test_audit_event_dataclass_to_log_extra() -> None:
    """The dataclass should produce JSON-safe output for the logger."""
    event = AuditEvent(
        action=AuditAction.ENTRY_DELETED,
        entity_type="event",
        entity_id=42,
        details={"ref": "D:abc"},
    )
    extra = event.to_log_extra()
    # Ensure round-tripping through JSON works
    json.dumps(extra)
    assert extra["action"] == "entry.deleted"
    assert extra["entity_id"] == 42


def test_audit_action_values_are_stable() -> None:
    """Sentry value: changing these strings breaks downstream consumers."""
    assert AuditAction.ENTRY_CREATED.value == "entry.created"
    assert AuditAction.ENTRY_UPDATED.value == "entry.updated"
    assert AuditAction.ENTRY_DELETED.value == "entry.deleted"
    assert AuditAction.WORKBOOK_IMPORTED.value == "workbook.imported"
    assert AuditAction.WORKBOOK_EXPORTED.value == "workbook.exported"
    assert AuditAction.APP_STARTED.value == "app.started"
    assert AuditAction.APP_STOPPED.value == "app.stopped"
