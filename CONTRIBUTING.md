# Contributing

Thanks for taking time to improve the Events Workbook Tool.

## Setting up

```bash
git clone https://github.com/bluestaq-uk/events-app.git
cd events-app
python -m venv .venv
.\.venv\Scripts\activate          # PowerShell
pip install -e ".[dev]"
pre-commit install
```

## Running locally

```bash
python -m events_app                 # standard
python -m events_app --debug         # verbose logging
```

## Quality gates

Before opening a PR, run the full local check:

```bash
ruff check events_app/ tests/
ruff format --check events_app/ tests/
mypy events_app/
bandit -c pyproject.toml -r events_app/
pytest --cov=events_app
```

Or run the lot via:

```bash
make check
```

## Branching and commits

- Branch from `develop` for new work; `develop` rolls into `main` for releases.
- One logical change per commit. Use Conventional Commits format:
  - `feat(scope): summary` for new features
  - `fix(scope): summary` for bug fixes
  - `chore(scope): summary` for maintenance
  - `docs(scope): summary` for documentation
  - `refactor(scope): summary` for non-behavioural changes
  - `test(scope): summary` for test-only changes
- PRs target `develop`. The CI gate must pass before review.

## Code style

- Python 3.11 minimum.
- Type hints on every public function and method. Strict mypy outside `events_app/gui/`.
- Google-style docstrings on every public symbol.
- UK English in user-facing strings, Bluestaq house style: no em-dashes, plain language, active voice.
- Audit any new state-changing operation through `events_app.audit`.
- Validate any new external input through `events_app.security.validators`.

## Tests

- Unit tests in `tests/unit/` must run in under 100 ms each, with no I/O.
- Integration tests in `tests/integration/` may touch the database and filesystem; use the `isolated_db` and `isolated_logging` fixtures.
- GUI tests in `tests/gui/` use `pytest-qt`. Run with `QT_QPA_PLATFORM=offscreen` in CI.
- Coverage threshold is 80% on non-GUI code; CI fails below this.

## Adding a new entity field

1. Update the SQLAlchemy model in `events_app/models/`.
2. Generate an Alembic migration: `alembic revision --autogenerate -m "add <field>"`.
3. Review the generated migration script and edit if needed.
4. Update the import and export column maps in `events_app/services/excel_*`.
5. Update the form in `events_app/gui/entry_dialog.py` and the table column list in `events_app/gui/table_model.py`.
6. Add tests for round-tripping the new field through import → persist → export → re-import.
7. Update CHANGELOG.md.

## Reporting security issues

See `SECURITY.md`. Do not open public issues for security defects.
