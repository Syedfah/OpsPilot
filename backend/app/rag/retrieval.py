import math

from app.rag.config import (
    RETRIEVAL_TOP_K,
    MAX_RETRIEVAL_TOP_K,
)
from app.rag.vector_store import get_vector_store
from app.rag.policy_integrity import get_current_policy_hashes


def retrieve_policy_context(
    question: str,
    top_k: int = RETRIEVAL_TOP_K,
    document_id: int | None = None,
) -> list[dict]:

    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    if len(question) > 2000:
        raise ValueError("Question exceeds maximum length.")

    if not 1 <= top_k <= MAX_RETRIEVAL_TOP_K:
        raise ValueError("Invalid retrieval limit.")

    if document_id is not None and document_id <= 0:
        raise ValueError("Invalid document ID.")

    filters = {"document_type": "policy"}

    if document_id is not None:
        filters = {
            "$and": [
                {"document_type": "policy"},
                {"document_id": document_id},
            ]
        }

    store = get_vector_store()

    results = store.similarity_search_with_score(
        question,
        k=MAX_RETRIEVAL_TOP_K,
        filter=filters,
    )

    document_ids = {
        doc.metadata["document_id"]
        for doc, _ in results
    }

    current_hashes = get_current_policy_hashes(document_ids)

    sources = []

    for document, distance in results:

        metadata = document.metadata
        distance = float(distance)

        if not math.isfinite(distance):
            continue

        current_hash = current_hashes.get(
            metadata["document_id"]
        )

        if not current_hash:
            continue

        if metadata.get("content_hash") != current_hash:
            continue

        sources.append({
            "source_id": f"S{len(sources) + 1}",
            "document_id": metadata["document_id"],
            "filename": metadata["filename"],
            "page_number": metadata["page_number"],
            "chunk_index": metadata["chunk_index"],
            "content": document.page_content,
            "distance": round(distance, 6),
            "similarity": round(1 - distance, 6),
        })

        if len(sources) >= top_k:
            break

    return sources
