"""Main application window."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTableView,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from events_app.audit import AuditAction, audit
from events_app.gui.entry_dialog import EVENT_FIELDS, LAUNCH_FIELDS, EntryDialog
from events_app.gui.table_model import EVENT_COLUMNS, LAUNCH_COLUMNS, EntityTableModel
from events_app.logging_setup import get_app_logger, with_correlation_id
from events_app.models import Event, Launch, get_session, init_db
from events_app.security import PathSecurityError
from events_app.services import excel_export, excel_import
from events_app.services import repository as repo

_log = get_app_logger()


class TablePanel(QWidget):
    """A tab body holding a labelled table."""

    def __init__(self, title: str, columns: list[Any], parent: Any = None) -> None:
        super().__init__(parent)
        self._title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        self.summary = QLabel(f"{title}: 0 entries")
        layout.addWidget(self.summary)

        self.model = EntityTableModel(columns)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setSortingEnabled(True)
        self.view.setAlternatingRowColors(True)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.view.verticalHeader().setDefaultSectionSize(22)
        self.view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.view.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.view)

    def set_rows(self, rows: list[Any]) -> None:
        """Refresh the table contents."""
        self.model.set_rows(rows)
        self.summary.setText(f"{self._title}: {len(rows)} entries")
        self.view.resizeColumnsToContents()

    def selected_row(self):
        """Return the selected ORM row, or None."""
        sel = self.view.selectionModel()
        if sel is None:
            return None
        idxs = sel.selectedRows()
        if not idxs:
            return None
        return self.model.row_at(idxs[0].row())


class MainWindow(QMainWindow):
    """Top-level application window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Bluestaq Events Workbook Tool")
        self.resize(1400, 800)

        init_db()
        audit(AuditAction.APP_STARTED)

        self.tabs = QTabWidget()
        self.launches_panel = TablePanel("Launches", LAUNCH_COLUMNS)
        self.events_panel = TablePanel("Events", EVENT_COLUMNS)
        self.tabs.addTab(self.launches_panel, "Launches")
        self.tabs.addTab(self.events_panel, "Events")
        self.setCentralWidget(self.tabs)

        self.launches_panel.view.doubleClicked.connect(lambda _: self._on_edit())
        self.events_panel.view.doubleClicked.connect(lambda _: self._on_edit())

        self._build_toolbar()
        self.setStatusBar(QStatusBar())
        self._refresh_all()

    def closeEvent(self, event):
        """Record APP_STOPPED audit event on close."""
        audit(AuditAction.APP_STOPPED)
        super().closeEvent(event)

    # ---- Helpers ----
    def _current_panel(self) -> TablePanel:
        return self.launches_panel if self.tabs.currentIndex() == 0 else self.events_panel

    def _current_is_launches(self) -> bool:
        return self.tabs.currentIndex() == 0

    def _current_model_cls(self) -> type:
        return Launch if self._current_is_launches() else Event

    def _editable_attrs(self) -> set[str]:
        fields = LAUNCH_FIELDS if self._current_is_launches() else EVENT_FIELDS
        return {f.attr for f in fields}

    # ---- Toolbar ----
    def _build_toolbar(self) -> None:
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)

        actions = [
            ("Add", "Ctrl+N", self._on_add),
            ("Edit", "Ctrl+E", self._on_edit),
            ("Delete", "Delete", self._on_delete),
        ]
        for label, shortcut, handler in actions:
            act = QAction(label, self)
            act.setShortcut(QKeySequence(shortcut))
            act.triggered.connect(handler)
            tb.addAction(act)

        tb.addSeparator()

        for label, shortcut, handler in [
            ("Import .xlsx", "Ctrl+I", self._on_import),
            ("Export .xlsx", "Ctrl+S", self._on_export),
            ("Refresh", "F5", self._refresh_all),
        ]:
            act = QAction(label, self)
            act.setShortcut(QKeySequence(shortcut))
            act.triggered.connect(handler)
            tb.addAction(act)

        tb.addSeparator()

        quit_act = QAction("Quit", self)
        quit_act.setShortcut(QKeySequence.StandardKey.Quit)
        quit_act.triggered.connect(self.close)
        tb.addAction(quit_act)

    # ---- CRUD handlers ----
    def _on_add(self) -> None:
        with with_correlation_id():
            dlg = (
                EntryDialog.for_launch(self)
                if self._current_is_launches()
                else EntryDialog.for_event(self)
            )
            if not dlg.exec():
                return
            values = dlg.values()
            try:
                with get_session() as session:
                    repo.create(session, self._current_model_cls(), **values)
            except Exception as exc:
                _log.exception("add.failed")
                QMessageBox.critical(self, "Add failed", str(exc))
                return
            self.statusBar().showMessage("Entry added", 3000)
            self._refresh_all()

    def _on_edit(self) -> None:
        with with_correlation_id():
            panel = self._current_panel()
            row = panel.selected_row()
            if row is None:
                QMessageBox.information(self, "Nothing selected", "Select a row to edit.")
                return

            model_cls = self._current_model_cls()
            with get_session() as session:
                fresh = session.get(model_cls, row.id)
                if fresh is None:
                    QMessageBox.warning(self, "Row vanished", "That row no longer exists.")
                    self._refresh_all()
                    return
                session.expunge(fresh)

            dlg = (
                EntryDialog.for_launch(self, existing=fresh)
                if self._current_is_launches()
                else EntryDialog.for_event(self, existing=fresh)
            )
            if not dlg.exec():
                return

            values = dlg.values()
            try:
                with get_session() as session:
                    result = repo.update(
                        session,
                        model_cls,
                        row.id,
                        values,
                        blank_unspecified=True,
                        blankable_attrs=self._editable_attrs(),
                    )
                    if result is None:
                        QMessageBox.warning(self, "Row vanished", "That row no longer exists.")
                        self._refresh_all()
                        return
            except Exception as exc:
                _log.exception("edit.failed")
                QMessageBox.critical(self, "Edit failed", str(exc))
                return

            self.statusBar().showMessage("Entry saved", 3000)
            self._refresh_all()

    def _on_delete(self) -> None:
        with with_correlation_id():
            panel = self._current_panel()
            row = panel.selected_row()
            if row is None:
                QMessageBox.information(self, "Nothing selected", "Select a row to delete.")
                return
            ref = getattr(row, "ref", None) or f"id {row.id}"
            resp = QMessageBox.question(
                self,
                "Confirm delete",
                f"Delete entry {ref}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if resp != QMessageBox.StandardButton.Yes:
                return

            try:
                with get_session() as session:
                    repo.delete(session, self._current_model_cls(), row.id)
            except Exception as exc:
                _log.exception("delete.failed")
                QMessageBox.critical(self, "Delete failed", str(exc))
                return

            self.statusBar().showMessage("Entry deleted", 3000)
            self._refresh_all()

    # ---- Import/Export ----
    def _on_import(self) -> None:
        with with_correlation_id():
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Import workbook",
                str(Path.home()),
                "Excel Workbook (*.xlsx)",
            )
            if not path:
                return
            try:
                result = excel_import.import_workbook(path)
                with get_session() as session:
                    excel_import.persist(session, result)
            except PathSecurityError as exc:
                QMessageBox.warning(self, "Import refused", str(exc))
                _log.warning("import.refused", extra={"reason": str(exc)})
                return
            except Exception as exc:
                _log.exception("import.failed")
                QMessageBox.critical(self, "Import failed", str(exc))
                return

            self.statusBar().showMessage(
                f"Imported {len(result.launches)} launch(es), {len(result.events)} event(s)",
                5000,
            )
            self._refresh_all()

    def _on_export(self) -> None:
        with with_correlation_id():
            stamp = datetime.now().strftime("%Y%m%d")
            default_name = f"Events_workbook_{stamp}.xlsx"
            path, _ = QFileDialog.getSaveFileName(
                self,
                "Export workbook",
                str(Path.home() / default_name),
                "Excel Workbook (*.xlsx)",
            )
            if not path:
                return
            try:
                with get_session() as session:
                    launches = repo.list_all(session, Launch, descending=False)
                    events = repo.list_all(session, Event, descending=False)
                    for obj in launches + events:
                        session.expunge(obj)
                excel_export.export_workbook(path, launches, events)
            except Exception as exc:
                _log.exception("export.failed")
                QMessageBox.critical(self, "Export failed", str(exc))
                return

            self.statusBar().showMessage(
                f"Exported {len(launches)} launches, {len(events)} events", 5000
            )

    def _refresh_all(self) -> None:
        with get_session() as session:
            launches = repo.list_all(session, Launch)
            events = repo.list_all(session, Event)
            for obj in launches + events:
                session.expunge(obj)
        self.launches_panel.set_rows(launches)
        self.events_panel.set_rows(events)
