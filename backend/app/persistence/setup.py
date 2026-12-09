from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore

from app.persistence.connection import (
    checkpoint_connection_pool,
)


def initialize_persistence():

    with checkpoint_connection_pool() as pool:

        checkpointer = PostgresSaver(pool)
        checkpointer.setup()

        store = PostgresStore(pool)
        store.setup()

        print("POSTGRES CHECKPOINTER INITIALIZED")
        print("POSTGRES MEMORY STORE INITIALIZED")


if __name__ == "__main__":

    initialize_persistence()

    print("PERSISTENCE SETUP COMPLETED")
