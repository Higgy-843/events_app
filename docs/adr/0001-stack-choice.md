# ADR-0001: Choice of Python desktop stack

- Status: Accepted
- Date: 2026-05-05
- Author: Technical Director (Space)

## Context

The HTML prototype of the Events Workbook Tool reached the limits of what a browser can do: localStorage caps, audio permission friction, no background notifications, no integration with UDL or NSDC. Phase 1 of the Transition Plan called for a Python desktop application. This ADR records the technology choices behind that build.

## Decision

The Phase 1 application uses:

- **Python 3.11+** as the language.
- **PySide6** (Qt for Python, LGPL) as the GUI framework.
- **SQLAlchemy 2.0** as the ORM, with **SQLite** as the data store.
- **Alembic** for schema migrations.
- **openpyxl** for Excel import and export.
- **PyInstaller** for Windows packaging.
- **pytest**, **pytest-qt**, **pytest-cov** for testing.
- **ruff**, **black**, **mypy --strict**, **bandit**, **pip-audit** for code quality.
- **GitHub Actions** for CI/CD, with **CodeQL** for static analysis.

## Rationale

**Python over .NET / C++ / Electron**. Existing Bluestaq tooling and team experience are Python-heavy. Python gives us reach into UDL APIs, scientific libraries, and operational scripts without language-bridge overhead. The runtime cost is acceptable for a single-user desktop tool.

**PySide6 over PyQt6, Tkinter, Flet, or web-in-a-window**. PySide6 is officially supported by The Qt Company under LGPL, which permits commercial use without licence fees when dynamically linked (the PyInstaller default). PyQt6 has a more restrictive licence. Tkinter is too primitive for a sortable, resizable, themed table view. Flet and web-in-a-window introduce a browser dependency we are explicitly trying to leave behind.

**SQLite over Postgres**. Phase 1 is single-user. SQLite has zero deployment footprint, native Windows support, and is fast enough for tens of thousands of rows. The plan explicitly gates a move to Postgres on user count exceeding five concurrent operators.

**Alembic from day one**. Schema changes are inevitable. Adding migrations later is more work than starting with them, and the cost in this iteration is one configuration file plus an env script.

**Strict mypy over no typing**. The codebase is small enough that strict typing pays back the upfront cost in confidence and refactoring speed. The GUI module is a pragmatic exception.

## Consequences

- The CI pipeline runs five distinct quality jobs on every push, taking three to five minutes per run. Acceptable.
- Distribution requires producing a signed Windows .exe per release. Signing requires a code-signing certificate held by Bluestaq.
- The dev environment requires roughly 400 MB of dependencies after `pip install -e ".[dev]"`. Acceptable for developer machines.
- Operators on machines without administrator rights can run the .exe but cannot perform file association or system-tray registration. Phase 2 deals with this.

## Alternatives considered

- **Web app with Flask/FastAPI backend**. Rejected for Phase 1 because it requires server hosting and authentication. Reconsidered in Phase 3 if user count grows.
- **Stay with the HTML tool**. Rejected because the browser constraints already block the use cases this tool needs to serve.
