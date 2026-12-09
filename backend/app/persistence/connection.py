from contextlib import contextmanager

from psycopg_pool import ConnectionPool

from app.core.config import settings


def get_checkpoint_connection_string() -> str:

    url = settings.DATABASE_URL.set(
        drivername="postgresql"
    )

    return url.render_as_string(
        hide_password=False
    )


@contextmanager
def checkpoint_connection_pool():

    with ConnectionPool(
        conninfo=get_checkpoint_connection_string(),
        min_size=1,
        max_size=5,
        timeout=30,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
        },
        open=False,
    ) as pool:

        pool.wait(timeout=30)

        yield pool
