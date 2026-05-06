"""Excel import service.

Supports two workbook shapes:

1. Original slash-delimited format with a single sheet and all data in
   column A under "Launches" and "Events" banners.
2. Structured two-sheet format produced by this application and the HTML
   prototype.

The importer auto-detects which shape is present. Inputs are validated
through :mod:`events_app.security` before reading.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from openpyxl import load_workbook

from events_app.audit import AuditAction, audit
from events_app.logging_setup import get_app_logger
from events_app.models.event import Event
from events_app.models.launch import Launch
from events_app.security import sanitise_text, validate_workbook_path

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


_log = get_app_logger()


@dataclass(slots=True)
class ImportResult:
    """Result of an import operation."""

    launches: list[Launch]
    events: list[Event]

    @property
    def total(self) -> int:
        """Total number of imported rows."""
        return len(self.launches) + len(self.events)


# ----- Shared parsing helpers -----

_SATNO_RE = re.compile(r"^(.*?)\s*\((\d+)\)\s*$")


def _split_name_and_satno(value: str) -> tuple[str, str]:
    """Split ``"Name (12345)"`` into ``("Name", "12345")``.

    Returns the original string and an empty SATNO if no parentheses match.
    """
    if not value:
        return "", ""
    match = _SATNO_RE.match(value.strip())
    if match:
        return match.group(1).strip(), match.group(2)
    return value.strip(), ""


# ----- Legacy slash-delimited reader -----


def _parse_legacy_launch(parts: list[str]) -> Launch:
    """Parse a slash-delimited launch line into a :class:`Launch` instance.

    Expected shape::

        ref / Launch / Vehicle (SATNO) / Payload (SATNO) / Site / Date / Time / Orbit

    The literal ``"Launch"`` keyword in slot 1 is optional.
    """
    working = parts[:]
    if len(working) > 1 and working[1].lower() == "launch":
        working.pop(1)
    vehicle, vehicle_satno = _split_name_and_satno(working[1] if len(working) > 1 else "")
    payload, payload_satno = _split_name_and_satno(working[2] if len(working) > 2 else "")
    return Launch(
        ref=sanitise_text(working[0] if working else None),
        vehicle=sanitise_text(vehicle),
        vehicle_satno=sanitise_text(vehicle_satno),
        payload=sanitise_text(payload),
        payload_satno=sanitise_text(payload_satno),
        site=sanitise_text(working[3] if len(working) > 3 else None),
        date=sanitise_text(working[4] if len(working) > 4 else None),
        time_utc=sanitise_text(working[5] if len(working) > 5 else None),
        orbit=sanitise_text(working[6] if len(working) > 6 else None),
    )


def _parse_legacy_event(parts: list[str]) -> Event:
    """Parse a slash-delimited event line into an :class:`Event` instance."""
    return Event(
        ref=sanitise_text(parts[0] if len(parts) > 0 else None),
        caveats=sanitise_text(parts[1] if len(parts) > 1 else None),
        description=sanitise_text(parts[2] if len(parts) > 2 else None),
        object_satnos=sanitise_text(parts[3] if len(parts) > 3 else None),
        time_window=sanitise_text(parts[4] if len(parts) > 4 else None),
        orbit=sanitise_text(parts[5] if len(parts) > 5 else None),
    )


def _read_legacy(ws: Any) -> ImportResult:
    """Read launches and events from the legacy single-sheet layout."""
    section: str | None = None
    launches: list[Launch] = []
    events: list[Event] = []

    for row in ws.iter_rows(values_only=True):
        if not row:
            continue
        cell_a = row[0] or ""
        text = str(cell_a).strip() if cell_a is not None else ""
        if not text:
            continue
        lower = text.lower()

        if lower == "launches":
            section = "launches"
            continue
        if lower == "events":
            section = "events"
            continue

        # Skip inner banners present in the original workbook
        if lower in {"what's happened", "nodal crossing points of interest"} or lower.startswith(
            "type of event"
        ):
            continue

        if "/" not in text:
            continue

        parts = [p.strip() for p in text.split("/")]
        if section == "launches":
            launches.append(_parse_legacy_launch(parts))
        elif section == "events":
            events.append(_parse_legacy_event(parts))

    return ImportResult(launches=launches, events=events)


# ----- Structured reader -----

# Map structured column headers to model attributes.
_LAUNCH_HEADER_MAP: dict[str, str] = {
    "Ref ID": "ref",
    "Date": "date",
    "Time (UTC)": "time_utc",
    "Launch Vehicle": "vehicle",
    "Vehicle SATNO": "vehicle_satno",
    "Payload": "payload",
    "Payload SATNO": "payload_satno",
    "Launch Site": "site",
    "Orbit Regime": "orbit",
    "What's Happened": "happened",
    "Next: Type of Event": "next_type",
    "Next Date & Time": "next_datetime",
    "Apogee (km)": "ap_km",
    "Perigee (km)": "pe_km",
    "Ascending Node": "ascending_node",
    "Descending Node": "descending_node",
    "Notes": "notes",
}

_EVENT_HEADER_MAP: dict[str, str] = {
    "Ref ID": "ref",
    "Caveats": "caveats",
    "Description": "description",
    "Object SATNOs": "object_satnos",
    "Time Window": "time_window",
    "Orbit Regime": "orbit",
    "What's Happened": "happened",
    "Next: Type of Event": "next_type",
    "Next Date & Time": "next_datetime",
    "Apogee (km)": "ap_km",
    "Perigee (km)": "pe_km",
    "Ascending Node": "ascending_node",
    "Descending Node": "descending_node",
    "Notes": "notes",
}


def _row_to_model(
    model_cls: type, row: tuple[Any, ...], headers: list[str], header_map: dict[str, str]
) -> Any | None:
    """Map a single sheet row to a model instance, or return None if blank."""
    kwargs: dict[str, Any] = {}
    for idx, label in enumerate(headers):
        attr = header_map.get(label)
        if not attr:
            continue
        value = row[idx] if idx < len(row) else None
        if value is None or value == "":
            continue
        # Strings get sanitised; datetimes pass through openpyxl's parsing.
        if isinstance(value, str):
            cleaned = sanitise_text(value)
            if cleaned is not None:
                kwargs[attr] = cleaned
        else:
            kwargs[attr] = value
    if not kwargs:
        return None
    return model_cls(**kwargs)


def _read_structured_sheet(ws: Any, header_map: dict[str, str], model_cls: type) -> list[Any]:
    """Read a structured sheet (title row, header row, data rows)."""
    all_rows = list(ws.iter_rows(values_only=True))
    if len(all_rows) < 3:
        return []
    headers = [str(h).strip() if h is not None else "" for h in all_rows[1]]
    out: list[Any] = []
    for row in all_rows[2:]:
        if row is None:
            continue
        if all(v is None or (isinstance(v, str) and not v.strip()) for v in row):
            continue
        obj = _row_to_model(model_cls, row, headers, header_map)
        if obj is not None:
            out.append(obj)
    return out


def import_workbook(path: str | Path) -> ImportResult:
    """Import launches and events from a workbook.

    The path is validated through the security module before any reading.
    The resulting :class:`ImportResult` contains detached ORM instances;
    use :func:`persist` to attach them to a session.

    Args:
        path: Path to the .xlsx file.

    Returns:
        The import result with launches and events lists.

    Raises:
        events_app.security.PathSecurityError: If the path is unsafe.
    """
    safe_path = validate_workbook_path(path)
    _log.info("import.start", extra={"path": str(safe_path)})

    # ``data_only=True`` returns evaluated formula values, which is what we
    # want for spreadsheet-as-data. ``read_only=True`` reduces memory but
    # disables some openpyxl features; we trade that for safety on large files.
    wb = load_workbook(safe_path, data_only=True, read_only=True)

    if "Launches" in wb.sheetnames and "Events" in wb.sheetnames:
        launches = _read_structured_sheet(wb["Launches"], _LAUNCH_HEADER_MAP, Launch)
        events = _read_structured_sheet(wb["Events"], _EVENT_HEADER_MAP, Event)
        result = ImportResult(launches=launches, events=events)
    else:
        ws = wb[wb.sheetnames[0]]
        result = _read_legacy(ws)

    _log.info(
        "import.parsed",
        extra={
            "path": str(safe_path),
            "launches": len(result.launches),
            "events": len(result.events),
        },
    )
    return result


def persist(session: Session, result: ImportResult) -> None:
    """Add imported objects to ``session`` and commit, recording an audit event.

    Args:
        session: Active SQLAlchemy session.
        result: Output of :func:`import_workbook`.
    """
    obj: Launch | Event
    for obj in result.launches:
        session.add(obj)
    for obj in result.events:
        session.add(obj)
    session.commit()
    audit(
        AuditAction.WORKBOOK_IMPORTED,
        launches=len(result.launches),
        events=len(result.events),
    )
