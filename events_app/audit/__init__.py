"""Audit trail for the events application.

Audit events are an explicit, structured record of state changes. Each
event carries an action, an entity identifier, optional before/after
snapshots, and the active correlation ID. Storage is the audit logger
configured by :mod:`events_app.logging_setup`.

This module deliberately exposes a small, narrow API. Audit calls should
look the same in every part of the codebase.
"""

from events_app.audit.recorder import AuditAction, AuditEvent, audit

__all__ = ["AuditAction", "AuditEvent", "audit"]
