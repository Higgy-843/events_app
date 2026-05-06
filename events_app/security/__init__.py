"""Security primitives for the events application.

Centralises input validation, path safety checks, and rules for what
the application is willing to do with untrusted input.

Keep this module narrow and well-tested. Security logic should not be
duplicated elsewhere in the codebase.
"""

from events_app.security.validators import (
    PathSecurityError,
    SecurityError,
    sanitise_text,
    validate_satno,
    validate_workbook_path,
)

__all__ = [
    "PathSecurityError",
    "SecurityError",
    "sanitise_text",
    "validate_satno",
    "validate_workbook_path",
]
