.PHONY: help install dev run check lint format type-check security test test-cov build clean

help:
	@echo "Common targets:"
	@echo "  install     Install the package"
	@echo "  dev         Install with development dependencies"
	@echo "  run         Launch the application"
	@echo "  check       Run all quality gates (lint, type, security, tests)"
	@echo "  lint        Ruff lint"
	@echo "  format      Ruff format and black"
	@echo "  type-check  Mypy"
	@echo "  security    Bandit and pip-audit"
	@echo "  test        Run pytest"
	@echo "  test-cov    Run pytest with coverage report"
	@echo "  build       Build a Windows .exe with PyInstaller"
	@echo "  clean       Remove build artefacts"

install:
	pip install -e .

dev:
	pip install -e ".[dev]"
	pre-commit install

run:
	python -m events_app

check: lint type-check security test-cov

lint:
	ruff check events_app/ tests/
	ruff format --check events_app/ tests/

format:
	ruff check events_app/ tests/ --fix
	ruff format events_app/ tests/
	black events_app/ tests/

type-check:
	mypy events_app/

security:
	bandit -c pyproject.toml -r events_app/
	pip-audit --desc

test:
	QT_QPA_PLATFORM=offscreen pytest

test-cov:
	QT_QPA_PLATFORM=offscreen pytest --cov=events_app --cov-report=term --cov-report=html

build:
	pyinstaller --noconfirm --clean --onefile --windowed \
		--name events-app events_app/__main__.py

clean:
	rm -rf build/ dist/ *.egg-info/ .pytest_cache/ .mypy_cache/ \
		.ruff_cache/ .coverage htmlcov/ coverage.xml
	find . -type d -name __pycache__ -exec rm -rf {} +
