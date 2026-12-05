"""Alembic environment for the configured MedGuard database."""
from alembic import context
from sqlalchemy import create_engine, pool
from app.core.config import get_settings
from app.models import Base  # imports all mapped tables

target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    url = get_settings().database_url.replace("postgres://", "postgresql://", 1)
    options = {"pool_pre_ping": True, "poolclass": pool.NullPool}
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **options)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
