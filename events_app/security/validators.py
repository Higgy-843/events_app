"""Input validators.

Strict, opinionated validation of values that arrive from outside the
trust boundary: file paths chosen by the user, text from forms, pasted
strings. Where possible these helpers normalise and return the cleaned
value rather than raising; where the input is unsafe they raise a
``SecurityError`` subclass.
"""

from __future__ import annotations

import re
from pathlib import Path

# Maximum sizes - cheap defence against denial-of-service via huge inputs.
MAX_TEXT_LEN = 10_000
MAX_WORKBOOK_BYTES = 25 * 1024 * 1024  # 25 MB
ALLOWED_WORKBOOK_SUFFIXES = frozenset({".xlsx", ".xlsm"})

# Control characters except common whitespace are stripped from text input.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SATNO_RE = re.compile(r"^\d{1,7}$")


class SecurityError(Exception):
    """Raised when input fails a security check."""


class PathSecurityError(SecurityError):
    """Raised when a file path is unsafe (traversal, wrong type, too large)."""


def validate_workbook_path(path: str | Path) -> Path:
    """Validate a user-selected workbook path.

    Resolves the path, asserts it exists, has an allowed extension, and is
    under the configured size cap. Symlinks are resolved before checking,
    so a symlink pointing outside the user's chosen location is rejected
    only by extension and size, not by location - we trust the OS file
    picker to prevent the user from selecting unintended directories.

    Args:
        path: Path provided by the user, typically from a file dialog.

    Returns:
        The resolved, validated path.

    Raises:
        PathSecurityError: If the path is unsafe.
    """
    p = Path(path).expanduser().resolve(strict=False)

    if not p.exists():
        raise PathSecurityError(f"File does not exist: {p}")
    if not p.is_file():
        raise PathSecurityError(f"Not a regular file: {p}")
    if p.suffix.lower() not in ALLOWED_WORKBOOK_SUFFIXES:
        raise PathSecurityError(
            f"File extension {p.suffix!r} not allowed. "
            f"Permitted: {sorted(ALLOWED_WORKBOOK_SUFFIXES)}"
        )

    size = p.stat().st_size
    if size > MAX_WORKBOOK_BYTES:
        raise PathSecurityError(
            f"File too large ({size} bytes). Maximum is {MAX_WORKBOOK_BYTES} bytes."
        )

    return p


def sanitise_text(value: str | None, *, max_len: int = MAX_TEXT_LEN) -> str | None:
    """Return a cleaned text value, or None if input was None or empty.

    Strips control characters except common whitespace. Truncates to
    ``max_len`` so a deliberate or accidental megabyte-paste does not
    flood the database.

    Args:
        value: Untrusted text input.
        max_len: Maximum permitted length.

    Returns:
        The cleaned text, or None.
    """
    if value is None:
        return None
    # Defensive coercion: mypy sees only str here, but in practice the GUI
    # may pass other types if widget data binding goes wrong.
    text = value if isinstance(value, str) else str(value)

    cleaned = _CONTROL_CHARS.sub("", text).strip()
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len]
    return cleaned


def validate_satno(value: str | None) -> str | None:
    """Validate a SATNO string.

    SATNOs in the NORAD catalogue are non-negative integers up to seven
    digits. Empty input is allowed and returns None.

    Args:
        value: Untrusted SATNO input.

    Returns:
        The SATNO as a string if valid, or None if empty.

    Raises:
        SecurityError: If the value is non-empty but not a valid SATNO.
    """
    if value is None:
        return None
    cleaned = str(value).strip()
    if not cleaned:
        return None
    if not _SATNO_RE.match(cleaned):
        raise SecurityError(f"Invalid SATNO {cleaned!r}: must be 1-7 digits.")
    return cleaned
