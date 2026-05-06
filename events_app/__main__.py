"""Application entry point.

Run with::

    python -m events_app                # standard
    python -m events_app --debug        # verbose logging
    python -m events_app --version      # print version and exit
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from events_app import __version__
from events_app.logging_setup import configure_logging, get_app_logger

# Bluestaq palette
_NAVY = "#162646"
_BLUE1 = "#385FAF"
_LIGHT = "#EEF1F7"
_BODY = "#2C3E50"
_PANEL = "#FFFFFF"


def _apply_bluestaq_theme(app) -> None:
    """Apply the Bluestaq palette to the Qt application."""
    from PySide6.QtGui import QColor, QPalette

    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(_LIGHT))
    palette.setColor(QPalette.ColorRole.Base, QColor(_PANEL))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#F7F9FD"))
    palette.setColor(QPalette.ColorRole.Text, QColor(_BODY))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(_BODY))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(_BLUE1))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.Button, QColor(_PANEL))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(_BODY))
    app.setPalette(palette)

    app.setStyleSheet(
        f"""
        QToolBar {{ background: {_NAVY}; padding: 4px; spacing: 4px; }}
        QToolBar QToolButton {{ color: white; padding: 4px 10px; border-radius: 3px; }}
        QToolBar QToolButton:hover {{ background: rgba(255,255,255,0.12); }}
        QTabBar::tab {{ padding: 8px 16px; }}
        QTabBar::tab:selected {{ color: {_NAVY}; font-weight: 600; }}
        QHeaderView::section {{
            background: {_LIGHT};
            color: {_NAVY};
            font-weight: 600;
            padding: 6px 8px;
            border: none;
            border-right: 1px solid #D7DCE5;
            border-bottom: 1px solid #D7DCE5;
        }}
        QTableView {{ gridline-color: #E5E7EB; }}
        QStatusBar {{ background: {_LIGHT}; color: {_BODY}; }}
        """
    )


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="events-app",
        description="Bluestaq Events Workbook Tool",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose debug logging",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"events-app {__version__}",
    )
    parser.add_argument(
        "--no-console-log",
        action="store_true",
        help="Suppress console logging (useful when launched from a shortcut)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Application entry point."""
    args = _parse_args(argv)
    configure_logging(
        level="DEBUG" if args.debug else "INFO",
        console=not args.no_console_log,
    )
    log = get_app_logger()
    log.info("app.starting", extra={"version": __version__, "debug": args.debug})

    # Defer Qt import so --version and --help work without an X server.
    from PySide6.QtWidgets import QApplication

    from events_app.gui.main_window import MainWindow

    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    app.setApplicationName("Bluestaq Events Workbook Tool")
    app.setOrganizationName("Bluestaq Limited")
    app.setApplicationVersion(__version__)
    _apply_bluestaq_theme(app)

    window = MainWindow()
    window.show()

    rc = app.exec()
    log.info("app.exiting", extra={"rc": rc})
    return rc


if __name__ == "__main__":
    sys.exit(main())
