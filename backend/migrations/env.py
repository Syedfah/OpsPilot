from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.database.connection import Base

import app.models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


database_url = settings.DATABASE_URL.render_as_string(
    hide_password=False
)

config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%")
)

target_metadata = Base.metadata


LANGGRAPH_MANAGED_TABLES = {
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
    "checkpoint_migrations",
    "store",
    "store_migrations",
}


def include_object(
    obj,
    name,
    type_,
    reflected,
    compare_to,
):

    if type_ == "table":
        table_name = name
    else:
        table = getattr(obj, "table", None)
        table_name = getattr(table, "name", None)

    if table_name in LANGGRAPH_MANAGED_TABLES:
        return False

    return True


def run_migrations_offline():

    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():

    connectable = engine_from_config(
        config.get_section(
            config.config_ini_section, {}
        ),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    try:

        with connectable.connect() as connection:

            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                include_object=include_object,
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:

        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
