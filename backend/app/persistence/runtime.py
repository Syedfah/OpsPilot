from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore

from app.persistence.connection import (
    checkpoint_connection_pool,
)

from app.workflows.supervisor import (
    build_supervisor_graph,
)


@contextmanager
def persistent_supervisor():

    with checkpoint_connection_pool() as pool:

        checkpointer = PostgresSaver(pool)

        store = PostgresStore(pool)

        graph = build_supervisor_graph(
            checkpointer=checkpointer,
            store=store,
        )

        yield graph, checkpointer, store
