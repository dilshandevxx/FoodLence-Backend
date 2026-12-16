import os
import sys
from logging.config import fileConfig
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool

# Setup parent path so modules can be imported if needed
PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))

# Load .env / .env.local from project root without overriding explicit shell env vars
load_dotenv(PROJECT_ROOT / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env.local", override=False)

# Alembic Config object
config = context.config

# Interpret the config file for Python logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Overwrite sqlalchemy.url from env (prefer direct/unpooled URL for Neon migrations)
db_url = (
    os.getenv("DATABASE_URL_UNPOOLED")
    or os.getenv("DATABASE_URL")
    or os.getenv("NEON_DATABASE_URL")
)
if not db_url:
    raise RuntimeError("Set DATABASE_URL or DATABASE_URL_UNPOOLED for migrations")
# Ensure postgresql:// prefix (some providers use postgres://)
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql://", 1)
# Ensure standard psycopg2 / psycopg driver for synchronous migrations
if "+asyncpg" in db_url:
    db_url = db_url.replace("+asyncpg", "")
# Neon best practice: run migrations over direct endpoint (without -pooler)
parsed = urlparse(db_url)
if parsed.hostname and "-pooler." in parsed.hostname and "neon.tech" in parsed.hostname:
    direct_host = parsed.hostname.replace("-pooler.", ".", 1)
    netloc = parsed.netloc.replace(parsed.hostname, direct_host, 1)
    db_url = urlunparse(parsed._replace(netloc=netloc))
config.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))

target_metadata = None


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    Configures the context with just a URL and not an Engine. Calls to
    context.execute() emit the given string to the script output.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_schemas=True,
        version_table_schema="public",
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    Creates an Engine and associates a connection with the context.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,            # Crucial: enables kb, app, audit schemas
            version_table_schema="public",   # Alembic revision table lives in public
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
