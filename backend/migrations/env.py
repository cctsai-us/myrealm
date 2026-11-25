"""Alembic environment for myrealm (as yoii).

Connects through MIGRATION_DATABASE_URL (the role that may create objects), never the runtime DATABASE_URL.
"""
import os                                                            # MIGRATION_DATABASE_URL from env
from logging.config import fileConfig                                # alembic.ini logging

from alembic import context
from sqlalchemy import create_engine, pool

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from model.core import SCHEMAS, Base  # noqa: E402                   # registers every table

target_metadata = Base.metadata


def include_name(name, type_, parent_names):
    """Only manage our schemas; ignore public (alembic_version lives there)."""
    if type_ == "schema":
        return name in SCHEMAS
    return True


def _url() -> str:
    url = os.getenv("MIGRATION_DATABASE_URL")
    if not url:
        raise RuntimeError("MIGRATION_DATABASE_URL is not set (see envs/.env.example)")
    return url


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        include_name=include_name,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_schemas=True,
            include_name=include_name,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
