import hashlib

from app.rag.chunking import create_policy_chunks
from app.rag.vector_store import get_vector_store


def ingest_policy_document(
    document_id: int,
    filename: str,
    extracted_text: str,
) -> dict:

    chunks = create_policy_chunks(
        document_id=document_id,
        filename=filename,
        extracted_text=extracted_text,
    )

    content_hash = hashlib.sha256(
        extracted_text.encode("utf-8")
    ).hexdigest()

    vector_store = get_vector_store()

    existing = vector_store.get(
        where={"document_id": document_id}
    )

    existing_ids = set(existing["ids"])

    chunk_ids = []

    for chunk in chunks:

        chunk.metadata["content_hash"] = content_hash

        chunk_id = (
            f"policy_{document_id}_"
            f"{content_hash}_"
            f"{chunk.metadata['chunk_index']}"
        )

        chunk_ids.append(chunk_id)

    if existing_ids == set(chunk_ids):

        return {
            "document_id": document_id,
            "filename": filename,
            "chunks_indexed": len(chunks),
            "status": "already_indexed",
        }

    vector_store.add_documents(
        documents=chunks,
        ids=chunk_ids
    )

    stale_ids = existing_ids - set(chunk_ids)

    if stale_ids:
        vector_store.delete(ids=list(stale_ids))

    return {
        "document_id": document_id,
        "filename": filename,
        "chunks_indexed": len(chunks),
        "status": "indexed",
    }
