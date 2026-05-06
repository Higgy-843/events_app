"""Excel export service.

Writes a two-sheet workbook in the structured format used by the importer
and the HTML prototype. Preserves Bluestaq navy and blue styling.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from events_app.audit import AuditAction, audit
from events_app.logging_setup import get_app_logger
from events_app.models.event import Event
from events_app.models.launch import Launch

_log = get_app_logger()

# Bluestaq palette
_NAVY = "162646"
_BLUE1 = "385FAF"
_BORDER = "D7DCE5"

# Column definitions: (header label, model attribute, Excel column width)
_LAUNCH_COLUMNS: list[tuple[str, str, int]] = [
    ("Ref ID", "ref", 12),
    ("Date", "date", 12),
    ("Time (UTC)", "time_utc", 14),
    ("Launch Vehicle", "vehicle", 18),
    ("Vehicle SATNO", "vehicle_satno", 14),
    ("Payload", "payload", 24),
    ("Payload SATNO", "payload_satno", 14),
    ("Launch Site", "site", 22),
    ("Orbit Regime", "orbit", 14),
    ("What's Happened", "happened", 28),
    ("Next: Type of Event", "next_type", 22),
    ("Next Date & Time", "next_datetime", 20),
    ("Apogee (km)", "ap_km", 12),
    ("Perigee (km)", "pe_km", 12),
    ("Ascending Node", "ascending_node", 16),
    ("Descending Node", "descending_node", 16),
    ("Notes", "notes", 28),
]

_EVENT_COLUMNS: list[tuple[str, str, int]] = [
    ("Ref ID", "ref", 12),
    ("Caveats", "caveats", 28),
    ("Description", "description", 28),
    ("Object SATNOs", "object_satnos", 28),
    ("Time Window", "time_window", 18),
    ("Orbit Regime", "orbit", 14),
    ("What's Happened", "happened", 28),
    ("Next: Type of Event", "next_type", 22),
    ("Next Date & Time", "next_datetime", 20),
    ("Apogee (km)", "ap_km", 12),
    ("Perigee (km)", "pe_km", 12),
    ("Ascending Node", "ascending_node", 16),
    ("Descending Node", "descending_node", 16),
    ("Notes", "notes", 28),
]


_THIN = Side(border_style="thin", color=_BORDER)
_CELL_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _write_sheet(ws: Any, title: str, columns: list[tuple[str, str, int]], rows: list[Any]) -> None:
    """Write a section sheet with title banner, headers, and data rows."""
    n = len(columns)

    # Row 1: title banner merged across all columns.
    ws.cell(row=1, column=1, value=title)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    title_cell = ws.cell(row=1, column=1)
    title_cell.font = Font(name="Segoe UI", bold=True, color="FFFFFF", size=14)
    title_cell.fill = PatternFill("solid", fgColor=_NAVY)
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    # Row 2: column headers.
    for idx, (label, _attr, width) in enumerate(columns, start=1):
        cell = ws.cell(row=2, column=idx, value=label)
        cell.font = Font(name="Segoe UI", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=_BLUE1)
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        cell.border = _CELL_BORDER
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.row_dimensions[2].height = 28

    # Row 3+: data rows.
    for r_idx, row in enumerate(rows, start=3):
        for c_idx, (_label, attr, _w) in enumerate(columns, start=1):
            value = getattr(row, attr, None)
            if isinstance(value, datetime):
                cell = ws.cell(row=r_idx, column=c_idx, value=value)
                cell.number_format = "yyyy-mm-dd hh:mm"
            else:
                cell = ws.cell(row=r_idx, column=c_idx, value=value if value is not None else "")
            cell.font = Font(name="Segoe UI")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = _CELL_BORDER

    ws.freeze_panes = "A3"


def export_workbook(path: str | Path, launches: list[Launch], events: list[Event]) -> Path:
    """Write launches and events to a new .xlsx at ``path``.

    Args:
        path: Destination filename.
        launches: Detached :class:`Launch` instances to write.
        events: Detached :class:`Event` instances to write.

    Returns:
        The destination path as a :class:`Path`.
    """
    out = Path(path)
    _log.info(
        "export.start",
        extra={"path": str(out), "launches": len(launches), "events": len(events)},
    )

    wb = Workbook()
    ws1 = wb.active
    if ws1 is None:  # pragma: no cover - openpyxl always provides an active sheet
        ws1 = wb.create_sheet()
    ws1.title = "Launches"
    _write_sheet(ws1, "Launches", _LAUNCH_COLUMNS, launches)

    ws2 = wb.create_sheet("Events")
    _write_sheet(ws2, "Events", _EVENT_COLUMNS, events)

    wb.save(out)
    audit(
        AuditAction.WORKBOOK_EXPORTED,
        path=str(out),
        launches=len(launches),
        events=len(events),
    )
    return out
