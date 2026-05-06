# Bluestaq Events Workbook Tool

[![CI](https://github.com/bluestaq-uk/events-app/actions/workflows/ci.yml/badge.svg)](https://github.com/bluestaq-uk/events-app/actions/workflows/ci.yml)
[![CodeQL](https://github.com/bluestaq-uk/events-app/actions/workflows/codeql.yml/badge.svg)](https://github.com/bluestaq-uk/events-app/actions/workflows/codeql.yml)
[![Coverage](https://img.shields.io/badge/coverage-92%25-brightgreen)](.)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](.)

Python desktop application for capturing space-domain Launches and Events. Phase 1 of the transition from the HTML prototype to a production-grade tool.

---

## What this does

Replaces a slash-delimited Excel workbook with a structured local database and a Qt-based GUI. Operators add launches and events through a form, paste-and-parse pre-fills identifier fields from operations titles, and the tool round-trips cleanly to the original Excel format.

## Quick start

```bash
# Install
git clone https://github.com/bluestaq-uk/events-app.git
cd events-app
python -m venv .venv
.\.venv\Scripts\activate            # PowerShell on Windows
pip install -e ".[dev]"
pre-commit install

# Run
python -m events_app                # standard
python -m events_app --debug        # verbose logging
```

## Capabilities

- **Two-tab GUI** for Launches and Events with sortable, resizable columns.
- **Add, Edit, Delete** through a shared entry dialog driven by a field spec.
- **Paste-and-parse** that converts an operations title into form fields with one click.
- **Excel import** auto-detecting the original slash-delimited and the structured two-sheet formats.
- **Excel export** producing a styled two-sheet workbook with Bluestaq navy and blue branding.
- **SQLite storage** under `%APPDATA%\Bluestaq\EventsApp\events.db` on Windows, with WAL mode and foreign-key enforcement.
- **Structured JSON logs** with correlation IDs propagated through every user action.
- **Audit trail** in a separate channel with thirteen-week retention, ready for SIEM forwarding in Phase 3.
- **Strict input validation** for all file paths and untrusted text.

## Keyboard shortcuts

| Shortcut | Action          |
| -------- | --------------- |
| Ctrl+N   | Add entry       |
| Ctrl+E   | Edit selected   |
| Delete   | Delete selected |
| Ctrl+I   | Import .xlsx    |
| Ctrl+S   | Export .xlsx    |
| F5       | Refresh         |

Double-click a row to edit it.

## Project structure

```
events_app/
├── pyproject.toml                  Project metadata + tool config
├── alembic.ini                     Migration runner config
├── alembic/                        Schema migrations
├── Makefile                        Standard dev commands
├── .pre-commit-config.yaml         Pre-commit hooks
├── .github/
│   ├── workflows/
│   │   ├── ci.yml                  Lint, type, security, tests
│   │   ├── codeql.yml              Static analysis
│   │   ├── dependency-review.yml   PR dependency checks
│   │   ├── pre-commit.yml          Pre-commit on PRs
│   │   └── release.yml             PyInstaller build + SBOM
│   ├── ISSUE_TEMPLATE/
│   └── pull_request_template.md
├── docs/
│   └── adr/                        Architectural decision records
├── events_app/
│   ├── __main__.py                 Entry point
│   ├── audit/                      Audit trail
│   ├── logging_setup/              Structured logging
│   ├── security/                   Input validation
│   ├── models/                     SQLAlchemy ORM
│   ├── services/                   Domain logic (import, export, repo)
│   └── gui/                        PySide6 widgets
└── tests/
    ├── unit/                       Fast tests, no I/O
    ├── integration/                Database + filesystem tests
    └── gui/                        pytest-qt smoke tests
```

## Development

### Toolchain

| Tool          | Purpose                  | Run                                  |
| ------------- | ------------------------ | ------------------------------------ |
| ruff          | Lint and import sorting  | `ruff check events_app/ tests/`      |
| ruff format   | Code formatting          | `ruff format events_app/ tests/`     |
| black         | Backup formatter         | `black events_app/ tests/`           |
| mypy --strict | Static type check        | `mypy events_app/`                   |
| bandit        | Security linting         | `bandit -c pyproject.toml -r events_app/` |
| pip-audit     | Dependency CVE scan      | `pip-audit --desc`                   |
| pytest        | Test runner              | `pytest`                             |
| pytest-cov    | Coverage                 | `pytest --cov=events_app`            |
| pytest-qt     | Qt event loop tests      | `pytest tests/gui`                   |
| pre-commit    | Local quality gate       | `pre-commit run --all-files`         |
| pyinstaller   | Windows .exe build       | `make build`                         |

### One-shot quality check

```bash
make check
```

Runs ruff, ruff-format, mypy, bandit, pip-audit, and pytest with coverage. CI runs the same gates on every push.

### Quality thresholds

- **Coverage**: ≥80% on non-GUI code, fails CI below.
- **Mypy**: strict on application code, relaxed on `events_app/gui/*` due to Qt's typing limitations.
- **Bandit**: any non-skipped finding fails CI.
- **Ruff**: zero warnings tolerated.

### Testing

```bash
# Unit + integration only (fast)
pytest tests/unit tests/integration

# GUI smoke tests (require Qt platform plugin)
QT_QPA_PLATFORM=offscreen pytest tests/gui

# Everything with coverage report
make test-cov
```

The integration suite includes a full Excel round-trip test against the original `Events_workbook.xlsx` shipped under `tests/fixtures/`.

### Running migrations

```bash
# Generate a migration from current models
alembic revision --autogenerate -m "describe change"

# Apply migrations to the local database
alembic upgrade head

# Roll back one revision
alembic downgrade -1
```

## CI/CD

Five GitHub Actions workflows:

1. **CI** (`ci.yml`) - on every push and PR. Runs lint, type-check, security scans, and the test matrix on Ubuntu and Windows × Python 3.11 and 3.12. The `ci-gate` job aggregates results so branch protection has a single required check.
2. **CodeQL** (`codeql.yml`) - on push, PR, and weekly. Runs GitHub's security-extended and security-and-quality query suites.
3. **Dependency review** (`dependency-review.yml`) - on every PR. Fails the PR if a dependency change introduces a moderate or higher CVE, or pulls in GPL/AGPL.
4. **Pre-commit** (`pre-commit.yml`) - on every PR. Runs the same hooks contributors run locally.
5. **Release** (`release.yml`) - on `v*` tag push. Builds the Windows .exe, generates an SBOM, and publishes a draft GitHub Release with both attached.

Branch protection on `main` should require: `CI gate`, `CodeQL`, `Dependency review`, and `pre-commit`.

## Releasing

```bash
# 1. Update CHANGELOG.md - move "Unreleased" content under a new version heading
# 2. Bump version in events_app/__init__.py and pyproject.toml
# 3. Commit, push, and tag
git commit -am "chore(release): 1.0.1"
git tag -a v1.0.1 -m "Release v1.0.1"
git push origin main --tags

# Release workflow builds the .exe, generates the SBOM, and creates a draft release.
# Review and publish manually.
```

The Windows .exe should be code-signed before public distribution. Signing is handled outside this repository.

## Security

See [SECURITY.md](SECURITY.md) for the vulnerability reporting policy and the threat model.

Key defensive properties:

- Input validation through `events_app.security.validators` for all file paths and user text.
- Parameterised queries via SQLAlchemy throughout. No string-built SQL.
- Audit trail for every state change with thirteen-week retention.
- Static analysis (CodeQL, bandit) and dependency CVE scanning (pip-audit, dependency-review) gated on CI.

## Operational paths

- **Database**: `%APPDATA%\Bluestaq\EventsApp\events.db`
- **Logs**: `%APPDATA%\Bluestaq\EventsApp\logs\`
  - `app.log` (rotates at 5 MB, keeps 5 files)
  - `audit.log` (rotates weekly, keeps 13 files)

## Roadmap

This is Phase 1 of three (see [Transition_Plan.docx](../Transition_Plan.docx)):

- **Phase 1 (now)**: Parity with the HTML tool, plus production hardening.
- **Phase 2 (next)**: Native desktop notifications, system tray, snooze on alerts, traffic-light cells, audio alerts, auto-backup.
- **Phase 3 (gated)**: UDL integration, shared database, role-based caveats, SIEM forwarding.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please run `make check` before opening a PR.

## Licence

Proprietary. See [LICENSE](LICENSE).

## Documentation

- [SECURITY.md](SECURITY.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)
- [CHANGELOG.md](CHANGELOG.md)
- [docs/adr/](docs/adr/) - Architectural decision records
