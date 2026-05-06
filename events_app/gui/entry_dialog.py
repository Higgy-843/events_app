"""Add/Edit dialog shared between Launches and Events.

A single QDialog renders a form for either entity, driven by a
``FieldSpec`` list. The dialog also offers a paste-and-parse box at the
top to populate identifier fields from a slash-delimited title.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from PySide6.QtCore import QDateTime
from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from events_app.models.event import Event
from events_app.models.launch import Launch
from events_app.services import paste_parser

ORBIT_CHOICES = ["", "LEO", "SSO", "MEO", "GEO", "GTO", "HEO", "Polar"]


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Form field specification."""

    attr: str
    label: str
    kind: str = "line"  # line | text | datetime | orbit
    placeholder: str = ""
    full_row: bool = False


LAUNCH_FIELDS: list[FieldSpec] = [
    FieldSpec("ref", "Ref ID", placeholder="e.g. 8b6b"),
    FieldSpec("date", "Date", placeholder="e.g. 17 Apr 26"),
    FieldSpec("time_utc", "Time (UTC)", placeholder="e.g. ~0410 UTC"),
    FieldSpec("orbit", "Orbit Regime", kind="orbit"),
    FieldSpec("vehicle", "Launch Vehicle", placeholder="e.g. LM-4C"),
    FieldSpec("vehicle_satno", "Vehicle SATNO", placeholder="e.g. 68761"),
    FieldSpec("payload", "Payload", placeholder="e.g. OBJECT A (DQ 2)"),
    FieldSpec("payload_satno", "Payload SATNO", placeholder="e.g. 68760"),
    FieldSpec("site", "Launch Site", placeholder="e.g. Jiuquan, China", full_row=True),
    FieldSpec("happened", "What's Happened", kind="text", full_row=True),
    FieldSpec("next_type", "Next: Type of Event"),
    FieldSpec("next_datetime", "Next Date & Time", kind="datetime"),
    FieldSpec("ap_km", "Apogee (km)"),
    FieldSpec("pe_km", "Perigee (km)"),
    FieldSpec("ascending_node", "Ascending Node"),
    FieldSpec("descending_node", "Descending Node"),
    FieldSpec("notes", "Notes", kind="text", full_row=True),
]

EVENT_FIELDS: list[FieldSpec] = [
    FieldSpec("ref", "Ref ID", placeholder="e.g. D:82de"),
    FieldSpec("orbit", "Orbit Regime", kind="orbit"),
    FieldSpec(
        "caveats",
        "Caveats",
        kind="text",
        full_row=True,
        placeholder="e.g. VERBALS ONLY, DO NOT OPEN SEPARATE THREAD",
    ),
    FieldSpec(
        "description", "Description", placeholder="e.g. NSDC State Update Search", full_row=True
    ),
    FieldSpec(
        "object_satnos",
        "Object SATNOs",
        placeholder="Comma-separated, e.g. 65546, 53370",
        full_row=True,
    ),
    FieldSpec("time_window", "Time Window", placeholder="e.g. 17 - 24Apr2359z", full_row=True),
    FieldSpec("happened", "What's Happened", kind="text", full_row=True),
    FieldSpec("next_type", "Next: Type of Event"),
    FieldSpec("next_datetime", "Next Date & Time", kind="datetime"),
    FieldSpec("ap_km", "Apogee (km)"),
    FieldSpec("pe_km", "Perigee (km)"),
    FieldSpec("ascending_node", "Ascending Node"),
    FieldSpec("descending_node", "Descending Node"),
    FieldSpec("notes", "Notes", kind="text", full_row=True),
]


class EntryDialog(QDialog):
    """Shared editor for Launch and Event entities."""

    def __init__(
        self,
        fields: list[FieldSpec],
        parser: Callable[[str], dict[str, Any] | Any],
        schema_hint: str,
        title: str,
        existing: Any = None,
        parent: QWidget | None = None,
    ):
        """Initialise the dialog.

        Args:
            fields: Field specifications driving the form layout.
            parser: Paste-and-parse function for the entity type.
            schema_hint: Human-readable description of the slash format.
            title: Window title.
            existing: ORM instance to edit, or None to add new.
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(720, 640)

        self._fields = fields
        self._parser = parser
        self._widgets: dict[str, QWidget] = {}

        root = QVBoxLayout(self)

        # ---- Paste and parse ----
        paste_box = QGroupBox("Step 1: Paste full title to auto-populate (optional)")
        paste_layout = QVBoxLayout(paste_box)
        schema_label = QLabel(f"Expected: {schema_hint}")
        schema_label.setStyleSheet(
            "color: #6B7280; font-size: 11px; font-family: Consolas, Monaco, monospace;"
        )
        paste_layout.addWidget(schema_label)

        paste_row = QHBoxLayout()
        self.paste_input = QPlainTextEdit()
        self.paste_input.setPlaceholderText(
            "Paste slash-delimited title here, then click Parse to fields"
        )
        self.paste_input.setFixedHeight(48)
        paste_row.addWidget(self.paste_input, stretch=1)

        parse_btn = QPushButton("Parse to fields")
        parse_btn.clicked.connect(self._on_parse)
        paste_row.addWidget(parse_btn)
        paste_layout.addLayout(paste_row)

        root.addWidget(paste_box)

        # ---- Form grid ----
        form_group = QGroupBox("Step 2: Review and complete")
        form = QGridLayout(form_group)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)

        row = 0
        col = 0
        for spec in fields:
            widget = self._build_widget(spec)
            self._widgets[spec.attr] = widget

            container = QVBoxLayout()
            container.setSpacing(2)
            label = QLabel(spec.label)
            label.setStyleSheet("font-weight: 500; font-size: 12px;")
            container.addWidget(label)
            container.addWidget(widget)

            wrap = QWidget()
            wrap.setLayout(container)

            if spec.full_row:
                if col != 0:
                    row += 1
                    col = 0
                form.addWidget(wrap, row, 0, 1, 2)
                row += 1
                col = 0
            else:
                form.addWidget(wrap, row, col)
                col += 1
                if col >= 2:
                    col = 0
                    row += 1

        root.addWidget(form_group, stretch=1)

        # ---- Buttons ----
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        if existing is not None:
            self._populate_from(existing)

    # ---- Widget factory ----
    def _build_widget(self, spec: FieldSpec) -> QWidget:
        """Build the appropriate Qt widget for a field spec."""
        widget: QWidget
        if spec.kind == "text":
            te = QTextEdit()
            te.setAcceptRichText(False)
            te.setFixedHeight(60)
            widget = te
        elif spec.kind == "datetime":
            dt = QDateTimeEdit()
            dt.setCalendarPopup(True)
            dt.setDisplayFormat("yyyy-MM-dd HH:mm")
            dt.setDateTime(QDateTime.currentDateTimeUtc())
            dt.setMinimumDateTime(QDateTime(1970, 1, 1, 0, 0, 0))
            widget = dt
        elif spec.kind == "orbit":
            cb = QComboBox()
            cb.addItems(ORBIT_CHOICES)
            cb.setEditable(True)
            widget = cb
        else:
            le = QLineEdit()
            if spec.placeholder:
                le.setPlaceholderText(spec.placeholder)
            widget = le
        return widget

    # ---- IO ----
    def _populate_from(self, obj: Any) -> None:
        """Populate widgets from an existing ORM instance."""
        for spec in self._fields:
            value = getattr(obj, spec.attr, None)
            w = self._widgets[spec.attr]
            if value is None:
                continue
            if spec.kind == "text" and isinstance(w, QTextEdit):
                w.setPlainText(str(value))
            elif spec.kind == "datetime" and isinstance(w, QDateTimeEdit):
                if isinstance(value, datetime):
                    w.setDateTime(QDateTime(value))
            elif spec.kind == "orbit" and isinstance(w, QComboBox):
                idx = w.findText(str(value))
                if idx >= 0:
                    w.setCurrentIndex(idx)
                else:
                    w.setEditText(str(value))
            elif isinstance(w, QLineEdit):
                w.setText(str(value))

    def values(self) -> dict[str, Any]:
        """Return current field values, with blanks filtered out."""
        out: dict[str, Any] = {}
        for spec in self._fields:
            w = self._widgets[spec.attr]
            if spec.kind == "text" and isinstance(w, QTextEdit):
                text = w.toPlainText().strip()
                if text:
                    out[spec.attr] = text
            elif spec.kind == "datetime" and isinstance(w, QDateTimeEdit):
                out[spec.attr] = w.dateTime().toPython()
            elif spec.kind == "orbit" and isinstance(w, QComboBox):
                text = w.currentText().strip()
                if text:
                    out[spec.attr] = text
            elif isinstance(w, QLineEdit):
                text = w.text().strip()
                if text:
                    out[spec.attr] = text
        return out

    # ---- Paste parser ----
    def _on_parse(self) -> None:
        """Handle the Parse button click."""
        raw = self.paste_input.toPlainText().strip()
        if not raw:
            QMessageBox.information(
                self, "Nothing to parse", "Paste a slash-delimited title first."
            )
            return
        if "/" not in raw:
            QMessageBox.warning(
                self,
                "Cannot parse",
                "No slashes found. Expected slash-delimited fields.",
            )
            return
        parsed = self._parser(raw)
        filled = 0
        for attr, value in parsed.items():
            if not value:
                continue
            w = self._widgets.get(attr)
            if w is None:
                continue
            if isinstance(w, QLineEdit):
                w.setText(str(value))
                filled += 1
            elif isinstance(w, QComboBox):
                w.setEditText(str(value))
                filled += 1
        QMessageBox.information(
            self,
            "Parsed",
            f"Populated {filled} field(s). Review and adjust, then click Save.",
        )

    # ---- Factory methods ----
    @classmethod
    def for_launch(cls, parent=None, existing: Launch | None = None) -> EntryDialog:
        """Build a dialog configured for a Launch."""
        title = "Edit Launch" if existing else "Add Launch"
        return cls(
            LAUNCH_FIELDS,
            paste_parser.parse_launch_title,
            paste_parser.LAUNCH_SCHEMA,
            title,
            existing=existing,
            parent=parent,
        )

    @classmethod
    def for_event(cls, parent=None, existing: Event | None = None) -> EntryDialog:
        """Build a dialog configured for an Event."""
        title = "Edit Event" if existing else "Add Event"
        return cls(
            EVENT_FIELDS,
            paste_parser.parse_event_title,
            paste_parser.EVENT_SCHEMA,
            title,
            existing=existing,
            parent=parent,
        )
