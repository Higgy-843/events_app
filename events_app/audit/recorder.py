"""Audit recorder.

Provides an :class:`AuditEvent` dataclass and an :func:`audit` helper that
funnels events through the audit logger. Use the :class:`AuditAction` enum
rather than free strings so consumers (SIEM, BI tools) get a stable
vocabulary.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from events_app.logging_setup import get_audit_logger


class AuditAction(StrEnum):
    """Enumerated audit actions.

    Values are stable strings for forward-compatibility with downstream
    consumers; do not change a value once shipped.
    """

    ENTRY_CREATED = "entry.created"
    ENTRY_UPDATED = "entry.updated"
    ENTRY_DELETED = "entry.deleted"
    WORKBOOK_IMPORTED = "workbook.imported"
    WORKBOOK_EXPORTED = "workbook.exported"
    DB_INITIALISED = "db.initialised"
    APP_STARTED = "app.started"
    APP_STOPPED = "app.stopped"
    ERROR = "error"


@dataclass(slots=True, frozen=True)
class AuditEvent:
    """A single audit record.

    Attributes:
        action: Enumerated action.
        entity_type: Entity affected, e.g. ``"launch"`` or ``"event"``.
        entity_id: Database ID of the affected entity, if known.
        details: Free-form structured details. Must be JSON-serialisable.
        actor: Identifier of the user or process. Defaults to the OS user.
        timestamp: UTC datetime of the action.
    """

    action: AuditAction
    entity_type: str | None = None
    entity_id: int | None = None
    details: dict[str, Any] = field(default_factory=dict)
    actor: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_log_extra(self) -> dict[str, Any]:
        """Return a dict suitable for the ``extra`` argument of ``logger.log``."""
        d = asdict(self)
        # Enum is not directly JSON-serialisable; flatten to its string value
        d["action"] = self.action.value
        d["timestamp"] = self.timestamp.isoformat()
        return d


def _default_actor() -> str:
    """Return the active OS user, or ``"unknown"`` if it can't be determined."""
    import getpass

    try:
        return getpass.getuser()
    except Exception:  # pragma: no cover - getpass should always work, defensive
        return "unknown"


def audit(
    action: AuditAction,
    *,
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor: str | None = None,
    **details: Any,
) -> None:
    """Record an audit event.

    Args:
        action: Enumerated action.
        entity_type: Entity affected.
        entity_id: Affected entity's primary key.
        actor: Override the default actor (the OS user).
        **details: Additional structured fields. Must be JSON-serialisable.

    Example:
        >>> audit(AuditAction.ENTRY_CREATED, entity_type="launch",
        ...       entity_id=42, ref="8b6b")
    """
    event = AuditEvent(
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        actor=actor or _default_actor(),
    )
    logger = get_audit_logger()
    logger.info(event.action.value, extra=event.to_log_extra())
