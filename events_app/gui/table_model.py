"""Qt table model bound to a list of SQLAlchemy entities.

A snapshot model: holds a list of detached ORM instances, exposes them
to a ``QTableView``. Refresh from the database is explicit.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt


@dataclass(frozen=True, slots=True)
class Column:
    """A single column in the table view."""

    label: str
    attr: str
    formatter: Callable[[Any], str] | None = None


def _fmt_datetime(value: Any) -> str:
    """Render a datetime as e.g. ``21 Apr 26, 15:30``."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d %b %y, %H:%M")
    return str(value)


LAUNCH_COLUMNS: list[Column] = [
    Column("Ref ID", "ref"),
    Column("Date", "date"),
    Column("Time (UTC)", "time_utc"),
    Column("Launch Vehicle", "vehicle"),
    Column("Vehicle SATNO", "vehicle_satno"),
    Column("Payload", "payload"),
    Column("Payload SATNO", "payload_satno"),
    Column("Launch Site", "site"),
    Column("Orbit Regime", "orbit"),
    Column("What's Happened", "happened"),
    Column("Next: Type of Event", "next_type"),
    Column("Next Date & Time", "next_datetime", _fmt_datetime),
    Column("Apogee (km)", "ap_km"),
    Column("Perigee (km)", "pe_km"),
    Column("Ascending Node", "ascending_node"),
    Column("Descending Node", "descending_node"),
    Column("Notes", "notes"),
]

EVENT_COLUMNS: list[Column] = [
    Column("Ref ID", "ref"),
    Column("Caveats", "caveats"),
    Column("Description", "description"),
    Column("Object SATNOs", "object_satnos"),
    Column("Time Window", "time_window"),
    Column("Orbit Regime", "orbit"),
    Column("What's Happened", "happened"),
    Column("Next: Type of Event", "next_type"),
    Column("Next Date & Time", "next_datetime", _fmt_datetime),
    Column("Apogee (km)", "ap_km"),
    Column("Perigee (km)", "pe_km"),
    Column("Ascending Node", "ascending_node"),
    Column("Descending Node", "descending_node"),
    Column("Notes", "notes"),
]


class EntityTableModel(QAbstractTableModel):
    """Snapshot table model for ORM entity lists."""

    def __init__(
        self, columns: list[Column], rows: list[Any] | None = None, parent: Any = None
    ) -> None:
        super().__init__(parent)
        self._columns = columns
        self._rows: list[Any] = rows or []

    # ---- Population ----
    def set_rows(self, rows: list[Any]) -> None:
        """Replace the displayed rows. Resets the model."""
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def row_at(self, index: int) -> Any:
        """Return the ORM row at ``index`` or None if out of range."""
        if 0 <= index < len(self._rows):
            return self._rows[index]
        return None

    # ---- Qt interface ----
    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._columns)

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return self._columns[section].label
        return section + 1

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role not in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
            Qt.ItemDataRole.EditRole,
        ):
            return None
        row = self._rows[index.row()]
        col = self._columns[index.column()]
        value = getattr(row, col.attr, None)
        if col.formatter:
            return col.formatter(value)
        return "" if value is None else str(value)
