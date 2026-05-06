"""Logging configuration.

Logs are written in JSON format to make machine ingestion straightforward
(e.g. for SIEM forwarding in a future iteration). The :class:`JsonFormatter`
keeps the schema flat and predictable.

Two named loggers are exposed:

- ``app`` for general application logging.
- ``audit`` for security-relevant events (entry created, updated, deleted,
  imports, exports, configuration changes).

Both loggers use rotating file handlers under the user's app data folder.
"""

from __future__ import annotations

import contextvars
import json
import logging
import logging.handlers
import os
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Correlation ID is attached to each top-level user action so logs from
# nested helpers can be tied back to the originating click. ContextVars
# work cleanly in both sync and async contexts.
_correlation_id: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="-")


class JsonFormatter(logging.Formatter):
    """Render log records as flat JSON objects, one per line."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record into a JSON string.

        Args:
            record: The log record to format.

        Returns:
            A single-line JSON string with a stable schema.
        """
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "correlation_id": _correlation_id.get(),
            "process": record.process,
            "thread": record.threadName,
        }

        # Include any extra fields attached via ``extra={...}``.
        # Skip the standard LogRecord attributes to avoid duplication.
        std_attrs = set(logging.LogRecord("", 0, "", 0, "", None, None).__dict__)
        std_attrs.update({"message", "asctime"})
        for k, v in record.__dict__.items():
            if k in std_attrs or k.startswith("_"):
                continue
            try:
                json.dumps(v)
                payload[k] = v
            except (TypeError, ValueError):
                payload[k] = repr(v)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def default_log_dir() -> Path:
    r"""Return the platform-appropriate log directory.

    On Windows this resolves under ``%APPDATA%\\Bluestaq\\EventsApp\\logs``.
    On other platforms we fall back to XDG_DATA_HOME or the user's home.
    """
    if os.name == "nt":
        root = os.environ.get("APPDATA") or str(Path.home())
        base = Path(root) / "Bluestaq" / "EventsApp" / "logs"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = (
            Path(xdg) / "bluestaq" / "events_app" / "logs"
            if xdg
            else Path.home() / ".bluestaq" / "events_app" / "logs"
        )
    base.mkdir(parents=True, exist_ok=True)
    return base


# Sentinel preventing duplicate handler attachment on repeated configure calls.
_configured = False


def configure_logging(
    *,
    level: str = "INFO",
    log_dir: Path | None = None,
    console: bool = True,
) -> None:
    """Configure application and audit loggers.

    Safe to call repeatedly; subsequent calls are no-ops to prevent
    duplicate handlers.

    Args:
        level: Minimum level for the application logger. Audit logger always
            captures INFO and above.
        log_dir: Directory for log files. Defaults to :func:`default_log_dir`.
        console: Whether to also stream application logs to stderr.
    """
    global _configured
    if _configured:
        return

    log_dir = log_dir or default_log_dir()
    formatter = JsonFormatter()

    # ---- Application logger ----
    app_logger = logging.getLogger("app")
    app_logger.setLevel(level)
    app_logger.propagate = False

    app_file = logging.handlers.RotatingFileHandler(
        log_dir / "app.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    app_file.setFormatter(formatter)
    app_logger.addHandler(app_file)

    if console:
        console_h = logging.StreamHandler(sys.stderr)
        console_h.setFormatter(formatter)
        app_logger.addHandler(console_h)

    # ---- Audit logger ----
    # Append-only by retention, weekly rotation, 13 weeks (~3 months).
    audit_logger = logging.getLogger("audit")
    audit_logger.setLevel(logging.INFO)
    audit_logger.propagate = False

    audit_file = logging.handlers.TimedRotatingFileHandler(
        log_dir / "audit.log",
        when="W0",  # rotate weekly on Mondays
        interval=1,
        backupCount=13,
        encoding="utf-8",
        utc=True,
    )
    audit_file.setFormatter(formatter)
    audit_logger.addHandler(audit_file)

    _configured = True
    app_logger.info("logging.configured", extra={"log_dir": str(log_dir), "level": level})


def get_app_logger() -> logging.Logger:
    """Return the application logger. Configures logging if not already done."""
    if not _configured:
        configure_logging()
    return logging.getLogger("app")


def get_audit_logger() -> logging.Logger:
    """Return the audit logger. Configures logging if not already done."""
    if not _configured:
        configure_logging()
    return logging.getLogger("audit")


@contextmanager
def with_correlation_id(cid: str | None = None) -> Iterator[str]:
    """Attach a correlation ID to all log records emitted within the block.

    Args:
        cid: An explicit correlation ID. If None, a new UUID4 is generated.

    Yields:
        The active correlation ID.

    Example:
        >>> with with_correlation_id() as cid:
        ...     get_app_logger().info("starting work")
        ...     do_work()
    """
    cid = cid or uuid.uuid4().hex
    token = _correlation_id.set(cid)
    try:
        yield cid
    finally:
        _correlation_id.reset(token)


def reset_for_testing() -> None:
    """Test-only: tear down handlers so each test gets a fresh configuration.

    This must not be used in production code paths.
    """
    global _configured
    for name in ("app", "audit"):
        logger = logging.getLogger(name)
        for h in list(logger.handlers):
            h.close()
            logger.removeHandler(h)
    _configured = False
