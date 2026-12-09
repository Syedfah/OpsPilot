import os

from functools import lru_cache

import chromadb

from langchain_chroma import Chroma

from app.rag.config import (
    CHROMA_PERSIST_DIR,
    COLLECTION_NAME,
)

from app.rag.embeddings import get_embeddings


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:

    host = os.getenv("OPSPILOT_CHROMA_HOST", "").strip()

    options = {
        "collection_name": COLLECTION_NAME,
        "embedding_function": get_embeddings(),
        "collection_metadata": {
            "hnsw:space": "cosine"
        },
    }

    if host:
        client = chromadb.HttpClient(
            host=host,
            port=int(
                os.getenv("OPSPILOT_CHROMA_PORT", "8000")
            ),
        )

        client.heartbeat()

        return Chroma(
            client=client,
            **options,
        )

    CHROMA_PERSIST_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    return Chroma(
        persist_directory=str(CHROMA_PERSIST_DIR),
        **options,
    )
