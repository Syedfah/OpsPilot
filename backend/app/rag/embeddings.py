
from functools import lru_cache

from langchain_huggingface import HuggingFaceEmbeddings

from app.rag.config import (
    EMBEDDING_MODEL,
    EMBEDDING_DEVICE,
    MODEL_CACHE_DIR,
)


@lru_cache(maxsize=1)
def get_embeddings() -> HuggingFaceEmbeddings:

    MODEL_CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={
            "device": EMBEDDING_DEVICE
        },
        encode_kwargs={
            "normalize_embeddings": True
        },
        cache_folder=str(MODEL_CACHE_DIR)
    )
