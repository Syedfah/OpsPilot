from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore

from app.persistence.connection import (
    checkpoint_connection_pool,
)

from app.workflows.native_supervisor import (
    build_native_supervisor,
)


@contextmanager
def persistent_native_supervisor():

    with checkpoint_connection_pool() as pool:

        checkpointer = PostgresSaver(pool)

        store = PostgresStore(pool)

        graph = build_native_supervisor(
            checkpointer=checkpointer,
            store=store,
        )

        yield graph, checkpointer, store
