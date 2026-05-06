# Security Policy

## Supported versions

Only the latest minor release receives security patches. Older versions are out of scope.

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a vulnerability

**Do not open a public issue for security vulnerabilities.**

Email **security@bluestaq.uk** with:

- A description of the vulnerability
- Steps to reproduce
- The version and environment affected
- Your assessment of severity and impact

You will receive an acknowledgement within two working days. We aim to triage within five working days, ship a fix within thirty days for high-severity issues, and credit you in the changelog if you wish.

## Scope

In scope:

- The events application source code
- Build artefacts published from this repository
- Configuration files in this repository

Out of scope:

- Vulnerabilities in third-party dependencies (report to the upstream project)
- Issues that require physical access to a logged-in operator's machine
- Social engineering of operators
- Denial-of-service from arbitrary local input (the app runs on trusted desktops)

## Hardening practices

The application is built with these defensive properties:

- **Input validation**: workbook paths and user input pass through `events_app.security.validators`. Files are checked for extension and size before any read.
- **SQL injection**: every database access uses SQLAlchemy parameterised queries. No string-built SQL anywhere in the codebase.
- **Audit trail**: every create, update, delete, import, and export emits a structured audit log entry retained for thirteen weeks.
- **Dependency scanning**: `pip-audit` and CodeQL run on every push. Dependency review runs on every PR.
- **Static analysis**: `bandit` runs on every push, fails CI on any non-skipped finding.
- **Type safety**: `mypy --strict` on every push, fails CI on any error outside the GUI shim.

## Threat model

The application is a single-user desktop tool running inside the Bluestaq corporate environment. The trust boundary is the operator's logged-in Windows session. Threats considered:

- **Malicious workbook**: an operator imports a hostile .xlsx. Mitigated by extension and size validation, openpyxl read-only mode, and SQLAlchemy escaping.
- **Local data exfiltration**: an attacker with local access reads the SQLite file. Out of scope. Use full-disk encryption on operator machines.
- **Audit log tampering**: an attacker with local access edits the audit log. Mitigated by retention policy and (in a future iteration) forwarding to a central SIEM.

Threats explicitly out of scope for the current single-user phase: multi-tenant isolation, network exposure, secrets management at scale. These will be revisited in Phase 3 (integration).
