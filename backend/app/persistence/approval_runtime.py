from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore

from app.persistence.connection import (
    checkpoint_connection_pool,
)

from app.workflows.approval_supervisor import (
    build_approval_supervisor,
)


@contextmanager
def persistent_approval_supervisor():

    with checkpoint_connection_pool() as pool:

        checkpointer = PostgresSaver(pool)

        store = PostgresStore(pool)

        graph = build_approval_supervisor(
            checkpointer=checkpointer,
            store=store,
        )

        yield graph, checkpointer, store
