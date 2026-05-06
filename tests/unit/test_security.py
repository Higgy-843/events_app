"""Unit tests for security validators."""

from __future__ import annotations

from pathlib import Path

import pytest

from events_app.security import (
    PathSecurityError,
    SecurityError,
    sanitise_text,
    validate_satno,
    validate_workbook_path,
)
from events_app.security.validators import MAX_TEXT_LEN

# ---- validate_workbook_path ----


def test_validate_workbook_path_accepts_valid_xlsx(tmp_path: Path) -> None:
    f = tmp_path / "ok.xlsx"
    f.write_bytes(b"PK\x03\x04minimal_xlsx_marker")
    assert validate_workbook_path(f) == f.resolve()


def test_validate_workbook_path_rejects_missing(tmp_path: Path) -> None:
    with pytest.raises(PathSecurityError, match="does not exist"):
        validate_workbook_path(tmp_path / "missing.xlsx")


def test_validate_workbook_path_rejects_directory(tmp_path: Path) -> None:
    with pytest.raises(PathSecurityError, match="Not a regular file"):
        validate_workbook_path(tmp_path)


def test_validate_workbook_path_rejects_wrong_extension(tmp_path: Path) -> None:
    f = tmp_path / "evil.exe"
    f.write_bytes(b"\x4d\x5a")  # MZ header
    with pytest.raises(PathSecurityError, match="extension"):
        validate_workbook_path(f)


def test_validate_workbook_path_rejects_oversize(tmp_path: Path, monkeypatch) -> None:
    f = tmp_path / "big.xlsx"
    f.write_bytes(b"X" * 100)
    # Patch the cap to a tiny value so we can test without writing 25 MB
    monkeypatch.setattr("events_app.security.validators.MAX_WORKBOOK_BYTES", 50)
    with pytest.raises(PathSecurityError, match="too large"):
        validate_workbook_path(f)


def test_validate_workbook_path_accepts_xlsm(tmp_path: Path) -> None:
    f = tmp_path / "macro.xlsm"
    f.write_bytes(b"PK\x03\x04")
    assert validate_workbook_path(f) == f.resolve()


# ---- sanitise_text ----


def test_sanitise_text_strips_control_chars() -> None:
    assert sanitise_text("hello\x00world\x07") == "helloworld"


def test_sanitise_text_preserves_whitespace() -> None:
    assert sanitise_text("line one\nline two\tfin") == "line one\nline two\tfin"


def test_sanitise_text_returns_none_for_empty() -> None:
    assert sanitise_text("") is None
    assert sanitise_text(None) is None
    assert sanitise_text("   ") is None


def test_sanitise_text_truncates_long_input() -> None:
    long = "x" * (MAX_TEXT_LEN + 1000)
    result = sanitise_text(long)
    assert result is not None
    assert len(result) == MAX_TEXT_LEN


def test_sanitise_text_truncates_to_custom_max() -> None:
    assert sanitise_text("abcdefgh", max_len=3) == "abc"


def test_sanitise_text_coerces_non_string() -> None:
    assert sanitise_text(12345) == "12345"  # type: ignore[arg-type]


# ---- validate_satno ----


def test_validate_satno_accepts_valid() -> None:
    assert validate_satno("12345") == "12345"
    assert validate_satno("1") == "1"
    assert validate_satno("9999999") == "9999999"


def test_validate_satno_strips_whitespace() -> None:
    assert validate_satno("  12345  ") == "12345"


def test_validate_satno_returns_none_for_empty() -> None:
    assert validate_satno("") is None
    assert validate_satno(None) is None
    assert validate_satno("   ") is None


def test_validate_satno_rejects_letters() -> None:
    with pytest.raises(SecurityError, match="Invalid SATNO"):
        validate_satno("abc")


def test_validate_satno_rejects_too_long() -> None:
    with pytest.raises(SecurityError, match="Invalid SATNO"):
        validate_satno("12345678")


def test_validate_satno_rejects_negative() -> None:
    with pytest.raises(SecurityError, match="Invalid SATNO"):
        validate_satno("-12345")
