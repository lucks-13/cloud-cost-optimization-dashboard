import os
from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = None

def resolve_db_url() -> str:
    raw = os.environ.get("DATABASE_URL", "").strip()
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg://", 1)
    if raw.startswith("postgresql://"):
        return raw
    return config.get_main_option("sqlalchemy.url")

def run_migrations_offline() -> None:
    url = resolve_db_url()
    context.configure(url = url, target_metadata = target_metadata, literal_binds = True, dialect_opts = {"paramstyle" : "named"})
    