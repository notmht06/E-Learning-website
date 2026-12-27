import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import create_engine, pool

from alembic import context

# Add repository root to Python path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Import SQLAlchemy Base and application models
from backend.app.models.database import Base
import backend.app.models.models  # Ensures all tables are registered with Base.metadata
from backend.app.core.config import settings

# this is the Alembic Config object
config = context.config

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def _normalize_sync_url(url: str) -> str:
    normalized = url.replace("+asyncpg", "").replace("+aiosqlite", "").strip()
    if normalized.startswith("postgres://"):
        return "postgresql+psycopg2://" + normalized[len("postgres://"):]
    if normalized.startswith("postgresql://"):
        return "postgresql+psycopg2://" + normalized[len("postgresql://"):]
    return normalized


def _resolve_sync_database_url() -> str:
    x_args = context.get_x_argument(as_dictionary=True)
    if x_args.get("sqlalchemy_url"):
        return _normalize_sync_url(str(x_args["sqlalchemy_url"]))
    configured_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    default_ini_url = "sqlite:///./zanjirzan_platform.db"
    if configured_url and configured_url != default_ini_url:
        return _normalize_sync_url(configured_url)
    explicit_sync = os.getenv("SYNC_DATABASE_URL", "").strip()
    if explicit_sync:
        return _normalize_sync_url(explicit_sync)
    async_url = os.getenv("DATABASE_URL", "").strip()
    if async_url:
        return _normalize_sync_url(async_url)
    return _normalize_sync_url(settings.SYNC_DATABASE_URL)


SYNC_DB_URL = _resolve_sync_database_url()
config.set_main_option("sqlalchemy.url", SYNC_DB_URL.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    context.configure(
        url=SYNC_DB_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = create_engine(
        SYNC_DB_URL,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=(connection.dialect.name == "sqlite"),  # Needed only for SQLite ALTER limitations
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
