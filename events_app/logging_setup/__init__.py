"""Structured logging for the events application.

Two channels are configured:

- ``app``: general application logging (debug, info, warnings, errors)
- ``audit``: security-relevant events (create, update, delete, auth, errors)

Both use rotating file handlers with sensible retention and structured JSON
output for machine consumption. A separate correlation ID is attached to
each top-level user action via :func:`with_correlation_id`.
"""

from events_app.logging_setup.config import (
    configure_logging,
    get_app_logger,
    get_audit_logger,
    with_correlation_id,
)

__all__ = [
    "configure_logging",
    "get_app_logger",
    "get_audit_logger",
    "with_correlation_id",
]
