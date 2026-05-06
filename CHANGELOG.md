# Changelog

All notable changes to this project are documented here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-05-05

### Added

- Initial Phase 1 release of the Python desktop application.
- Two-tab GUI for Launches and Events with sortable, resizable columns.
- Add, Edit, and Delete operations through a shared entry dialog driven by a field spec.
- Paste-and-parse box that converts a slash-delimited operations title into form fields.
- Excel import supporting both the original slash-delimited format and the structured two-sheet format.
- Excel export producing a styled two-sheet workbook with Bluestaq navy and blue branding.
- SQLite database in `%APPDATA%\Bluestaq\EventsApp\events.db` with WAL mode and foreign-key enforcement.
- Structured JSON application logs and a separate audit log channel with thirteen-week retention.
- Correlation IDs propagated through every top-level user action.
- Security validators for workbook paths and user input.
- Repository service centralising all CRUD operations and emitting audit events.
- Alembic migration scaffolding for schema evolution.
- 66 tests with 92.5% coverage on non-GUI code.
- Pre-commit hooks: ruff, ruff-format, mypy, bandit, gitleaks, plus the standard pre-commit-hooks set.
- GitHub Actions: CI (lint, type-check, security, tests, coverage), CodeQL, dependency review, pre-commit, and release.
- Documentation: SECURITY.md, CONTRIBUTING.md, two ADRs covering the stack choice and audit design.
- Support for Windows 10, Windows 11, and headless Linux for CI.

### Security

- All file inputs validated for extension and size before reading.
- All database access uses parameterised queries via SQLAlchemy.
- Static security analysis enforced in CI through bandit and CodeQL.
- Dependency vulnerability scanning enforced in CI through pip-audit and the GitHub dependency review action.
