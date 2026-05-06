"""Alembic environment.

Wires the application's ORM metadata into the migration runner so the
``--autogenerate`` flag detects model changes and so migrations apply to
the same SQLite file the app uses at runtime.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from events_app.models import Base, default_db_path
from events_app.models.event import Event  # noqa: F401  (imported for metadata)
from events_app.models.launch import Launch  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override the URL from the application's default location so migrations
# always target the production database. Tests pass an explicit URL via
# the ``-x url=...`` Alembic arg.
if not context.get_x_argument(as_dictionary=True).get("url"):
    config.set_main_option("sqlalchemy.url", f"sqlite:///{default_db_path()}")
else:
    config.set_main_option(
        "sqlalchemy.url", context.get_x_argument(as_dictionary=True)["url"]
    )

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without a live connection (emits SQL to stdout)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # SQLite needs batch mode for ALTER TABLE
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations with a live database connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
