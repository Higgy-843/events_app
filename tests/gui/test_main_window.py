"""GUI smoke tests using pytest-qt.

These tests construct widgets and exercise basic interactions. They
require a Qt platform plugin; in CI we use ``offscreen`` via the
``QT_QPA_PLATFORM`` environment variable. Locally on Linux without a
display, install ``xvfb`` or set ``QT_QPA_PLATFORM=offscreen``.
"""

from __future__ import annotations

import pytest

pytestmark = [pytest.mark.gui, pytest.mark.usefixtures("isolated_db", "isolated_logging")]

# Skip the entire module if PySide6 or pytest-qt are not available
pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")


def test_main_window_opens_with_two_tabs(qtbot) -> None:
    from events_app.gui.main_window import MainWindow

    window = MainWindow()
    qtbot.addWidget(window)
    assert window.tabs.count() == 2
    assert window.tabs.tabText(0) == "Launches"
    assert window.tabs.tabText(1) == "Events"


def test_table_panel_starts_empty(qtbot) -> None:
    from events_app.gui.main_window import MainWindow

    window = MainWindow()
    qtbot.addWidget(window)
    assert window.launches_panel.model.rowCount() == 0
    assert window.events_panel.model.rowCount() == 0
    assert "0 entries" in window.launches_panel.summary.text()


def test_launch_dialog_renders_all_fields(qtbot) -> None:
    from events_app.gui.entry_dialog import LAUNCH_FIELDS, EntryDialog

    dlg = EntryDialog.for_launch()
    qtbot.addWidget(dlg)
    # Every field spec should produce a widget
    assert len(dlg._widgets) == len(LAUNCH_FIELDS)


def test_event_dialog_renders_all_fields(qtbot) -> None:
    from events_app.gui.entry_dialog import EVENT_FIELDS, EntryDialog

    dlg = EntryDialog.for_event()
    qtbot.addWidget(dlg)
    assert len(dlg._widgets) == len(EVENT_FIELDS)


def test_dialog_paste_parse_populates_widgets(qtbot) -> None:
    from PySide6.QtWidgets import QLineEdit

    from events_app.gui.entry_dialog import EntryDialog

    dlg = EntryDialog.for_launch()
    qtbot.addWidget(dlg)

    dlg.paste_input.setPlainText(
        "8b6b / Launch / LM-4C (68761) / OBJECT A (68760) / Jiuquan / 17 Apr 26 / 0410 UTC / SSO"
    )

    # Stub QMessageBox to avoid blocking on the parse-result dialog
    from PySide6.QtWidgets import QMessageBox

    qtbot.mock = lambda *a, **k: None
    QMessageBox.information = lambda *a, **k: None  # type: ignore[assignment]

    dlg._on_parse()

    ref_widget = dlg._widgets["ref"]
    assert isinstance(ref_widget, QLineEdit)
    assert ref_widget.text() == "8b6b"

    veh_widget = dlg._widgets["vehicle"]
    assert isinstance(veh_widget, QLineEdit)
    assert veh_widget.text() == "LM-4C"


def test_dialog_values_returns_form_state(qtbot) -> None:
    from PySide6.QtWidgets import QLineEdit

    from events_app.gui.entry_dialog import EntryDialog

    dlg = EntryDialog.for_launch()
    qtbot.addWidget(dlg)

    ref = dlg._widgets["ref"]
    assert isinstance(ref, QLineEdit)
    ref.setText("MANUAL-1")

    out = dlg.values()
    assert out["ref"] == "MANUAL-1"
