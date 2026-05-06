"""Integration tests for Excel import and export.

The headline test is the full round trip: import the original workbook,
persist, export, re-import, verify nothing was lost.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from events_app.models import Event, Launch, get_session
from events_app.security import PathSecurityError
from events_app.services import excel_export, excel_import

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_db", "isolated_logging")]


# ---- import_workbook ----


def test_import_original_workbook(original_workbook: Path) -> None:
    """Real workbook must parse into at least one launch and one event."""
    if not original_workbook.exists():
        pytest.skip("Original workbook fixture not present")
    result = excel_import.import_workbook(original_workbook)
    assert len(result.launches) >= 1
    assert len(result.events) >= 1
    assert result.launches[0].ref == "8b6b"
    assert result.launches[0].orbit == "SSO"
    assert result.events[0].ref == "D:82de"


def test_import_rejects_non_xlsx(tmp_path: Path) -> None:
    f = tmp_path / "evil.exe"
    f.write_bytes(b"X")
    with pytest.raises(PathSecurityError):
        excel_import.import_workbook(f)


def test_import_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(PathSecurityError):
        excel_import.import_workbook(tmp_path / "missing.xlsx")


def test_persist_attaches_to_session(original_workbook: Path) -> None:
    if not original_workbook.exists():
        pytest.skip("Original workbook fixture not present")
    result = excel_import.import_workbook(original_workbook)
    with get_session() as session:
        excel_import.persist(session, result)
    with get_session() as session:
        assert session.query(Launch).count() == len(result.launches)
        assert session.query(Event).count() == len(result.events)


def test_persist_emits_audit_event(original_workbook: Path, isolated_logging: Path) -> None:
    if not original_workbook.exists():
        pytest.skip("Original workbook fixture not present")
    result = excel_import.import_workbook(original_workbook)
    with get_session() as session:
        excel_import.persist(session, result)

    records = [
        json.loads(line)
        for line in (isolated_logging / "audit.log").read_text().splitlines()
        if line.strip()
    ]
    assert any(r["action"] == "workbook.imported" for r in records)


# ---- export_workbook ----


def test_export_creates_two_sheet_workbook(tmp_path: Path) -> None:
    launch = Launch(ref="L-1", vehicle="Falcon 9")
    event = Event(ref="E-1", description="Update")
    with get_session() as session:
        session.add_all([launch, event])
        session.commit()
        for obj in [launch, event]:
            session.expunge(obj)

    out = tmp_path / "out.xlsx"
    excel_export.export_workbook(out, [launch], [event])

    wb = load_workbook(out)
    assert "Launches" in wb.sheetnames
    assert "Events" in wb.sheetnames

    ws = wb["Launches"]
    assert ws.cell(row=1, column=1).value == "Launches"
    assert ws.cell(row=2, column=1).value == "Ref ID"
    assert ws.cell(row=3, column=1).value == "L-1"


def test_export_handles_empty_lists(tmp_path: Path) -> None:
    out = tmp_path / "empty.xlsx"
    excel_export.export_workbook(out, [], [])
    wb = load_workbook(out)
    assert "Launches" in wb.sheetnames
    assert "Events" in wb.sheetnames
    assert wb["Launches"].max_row == 2  # title + headers only
    assert wb["Events"].max_row == 2


def test_export_preserves_datetime_as_excel_native(tmp_path: Path) -> None:
    """Datetimes must round-trip as Excel datetimes for column sorting."""
    dt = datetime(2026, 5, 1, 14, 30)
    launch = Launch(ref="DT-1", next_datetime=dt)
    with get_session() as session:
        session.add(launch)
        session.commit()
        session.expunge(launch)

    out = tmp_path / "dt.xlsx"
    excel_export.export_workbook(out, [launch], [])

    wb = load_workbook(out)
    ws = wb["Launches"]
    headers = [ws.cell(row=2, column=c).value for c in range(1, ws.max_column + 1)]
    dt_col = headers.index("Next Date & Time") + 1
    cell = ws.cell(row=3, column=dt_col)
    assert isinstance(cell.value, datetime)
    assert cell.value.year == 2026


def test_export_emits_audit_event(tmp_path: Path, isolated_logging: Path) -> None:
    out = tmp_path / "out.xlsx"
    excel_export.export_workbook(out, [], [])

    records = [
        json.loads(line)
        for line in (isolated_logging / "audit.log").read_text().splitlines()
        if line.strip()
    ]
    assert any(r["action"] == "workbook.exported" for r in records)


# ---- Round trip ----


def test_full_round_trip(tmp_path: Path, original_workbook: Path) -> None:
    """Import → persist → export → re-import: row counts and IDs preserved."""
    if not original_workbook.exists():
        pytest.skip("Original workbook fixture not present")

    # Stage 1: import original
    result1 = excel_import.import_workbook(original_workbook)
    with get_session() as session:
        excel_import.persist(session, result1)

    # Stage 2: export to new file
    out = tmp_path / "round_trip.xlsx"
    with get_session() as session:
        launches_before = list(session.query(Launch).order_by(Launch.id).all())
        events_before = list(session.query(Event).order_by(Event.id).all())
        for obj in launches_before + events_before:
            session.expunge(obj)
    excel_export.export_workbook(out, launches_before, events_before)

    # Stage 3: re-import the exported file
    result2 = excel_import.import_workbook(out)

    assert len(result2.launches) == len(launches_before)
    assert len(result2.events) == len(events_before)
    assert result2.launches[0].ref == launches_before[0].ref
    assert result2.launches[0].vehicle == launches_before[0].vehicle
    assert result2.launches[0].vehicle_satno == launches_before[0].vehicle_satno
    assert result2.events[0].ref == events_before[0].ref
    assert result2.events[0].caveats == events_before[0].caveats
