# ADR-0002: Audit logging design

- Status: Accepted
- Date: 2026-05-05
- Author: Technical Director (Space)

## Context

The events application records data that may be subject to operational review, security audit, or incident investigation. We need an audit trail that is structured, machine-readable, separated from general application logging, and ready to forward to a central SIEM in a later iteration.

## Decision

Audit events are emitted through `events_app.audit.audit()` using an enumerated `AuditAction` and a structured `AuditEvent` dataclass. The audit logger is configured separately from the application logger, writing JSON-formatted records to `audit.log` in the application data folder. The file rotates weekly and retains thirteen weeks of history.

Every state-changing operation must call `audit()`:

- Entry created, updated, deleted (via the repository service)
- Workbook imported, exported (via the import/export services)
- Application started, stopped (via the main window)

The audit logger is fed by `logging.handlers.TimedRotatingFileHandler` with a `JsonFormatter`. Each record carries:

- ISO-8601 UTC timestamp
- Action string (stable, enumerated)
- Entity type and ID where relevant
- Free-form structured details
- Actor (the OS user, by default)
- Correlation ID linking the event to the originating user gesture

## Rationale

**Separate logger.** Audit events have different retention and integrity requirements from debug logs. Mixing them makes both harder to handle.

**Enumerated actions.** Free-string actions drift over time and break downstream consumers. The enum forces a known vocabulary and makes the audit log self-describing.

**JSON format.** Plain text is fine for human reading but expensive to parse for tooling. JSON one-record-per-line lets `jq`, Splunk, ELK, and SIEM parsers ingest the file unchanged.

**Correlation IDs from the GUI.** Without them, a single delete operation looks like a sequence of unrelated database writes. The correlation ID stitches the gesture together.

**Append-only via retention.** True immutability requires write-protected storage which Phase 1 cannot provide. Thirteen weeks of rotation is sufficient for routine review and short-term investigations; long-term retention requires forwarding to a central SIEM, which is a Phase 3 deliverable.

## Consequences

- Every new write path must emit an audit event. Contributors are reminded by the PR template checklist.
- The audit log file grows unbounded over thirteen weeks under heavy use. At one record per second, that is roughly 8 GB. Acceptable for the expected operator usage of tens to hundreds of writes per day.
- The SIEM forwarder is a Phase 3 task. Until then, audit logs are local-only.

## Alternatives considered

- **Single combined log.** Rejected because filtering audit-only events would be brittle.
- **Audit table in the database.** Rejected for Phase 1 because the database is local and would be lost or tampered with by the same threats the audit log is meant to protect against. Reconsidered for Phase 3 where the database lives on a server.
- **No correlation IDs.** Rejected because it makes incident reconstruction much harder for the cost of a context manager.
