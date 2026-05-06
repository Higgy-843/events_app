"""Unit tests for logging configuration."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from events_app.logging_setup import (
    configure_logging,
    get_app_logger,
    get_audit_logger,
    with_correlation_id,
)
from events_app.logging_setup.config import JsonFormatter, reset_for_testing


@pytest.fixture(autouse=True)
def _reset() -> None:
    """Each test gets a fresh logging configuration."""
    reset_for_testing()
    yield
    reset_for_testing()


def test_json_formatter_produces_valid_json() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    out = formatter.format(record)
    parsed = json.loads(out)
    assert parsed["level"] == "INFO"
    assert parsed["msg"] == "hello"
    assert parsed["logger"] == "test"


def test_json_formatter_includes_correlation_id() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="t",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="m",
        args=(),
        exc_info=None,
    )
    with with_correlation_id("abc-123"):
        out = formatter.format(record)
    parsed = json.loads(out)
    assert parsed["correlation_id"] == "abc-123"


def test_json_formatter_includes_extras() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="t",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="m",
        args=(),
        exc_info=None,
    )
    record.user = "alice"
    record.count = 5
    parsed = json.loads(formatter.format(record))
    assert parsed["user"] == "alice"
    assert parsed["count"] == 5


def test_correlation_id_resets_after_block() -> None:
    with with_correlation_id("first"):
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="t",
            level=logging.INFO,
            pathname="",
            lineno=1,
            msg="m",
            args=(),
            exc_info=None,
        )
        first = json.loads(formatter.format(record))
        assert first["correlation_id"] == "first"

    record = logging.LogRecord(
        name="t",
        level=logging.INFO,
        pathname="",
        lineno=1,
        msg="m",
        args=(),
        exc_info=None,
    )
    after = json.loads(JsonFormatter().format(record))
    assert after["correlation_id"] == "-"


def test_correlation_id_auto_generates(tmp_path: Path) -> None:
    with with_correlation_id() as cid:
        assert cid
        assert len(cid) == 32  # uuid4().hex


def test_configure_logging_writes_to_file(tmp_path: Path) -> None:
    configure_logging(level="INFO", log_dir=tmp_path, console=False)
    get_app_logger().info("test_message", extra={"foo": "bar"})

    # Force flush
    for h in logging.getLogger("app").handlers:
        h.flush()

    log_file = tmp_path / "app.log"
    assert log_file.exists()
    content = log_file.read_text()
    assert "test_message" in content
    parsed = json.loads(content.splitlines()[-1])
    assert parsed["foo"] == "bar"


def test_configure_logging_is_idempotent(tmp_path: Path) -> None:
    configure_logging(log_dir=tmp_path, console=False)
    configure_logging(log_dir=tmp_path, console=False)  # second call no-op

    handlers = logging.getLogger("app").handlers
    # Exactly one rotating file handler; no duplication
    assert sum(1 for h in handlers if isinstance(h, logging.handlers.RotatingFileHandler)) == 1


def test_audit_logger_separate_from_app_logger(tmp_path: Path) -> None:
    configure_logging(log_dir=tmp_path, console=False)
    get_audit_logger().info("audit_only", extra={"action": "test"})
    get_app_logger().info("app_only")

    for h in logging.getLogger("audit").handlers + logging.getLogger("app").handlers:
        h.flush()

    audit_text = (tmp_path / "audit.log").read_text()
    app_text = (tmp_path / "app.log").read_text()
    assert "audit_only" in audit_text
    assert "audit_only" not in app_text
    assert "app_only" in app_text
    assert "app_only" not in audit_text
