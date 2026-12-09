import hashlib

from app.database.connection import SessionLocal
from app.models.document import Document


def get_current_policy_hashes(
    document_ids: set[int],
) -> dict[int, str]:

    if not document_ids:
        return {}

    with SessionLocal() as db:

        documents = (
            db.query(Document)
            .filter(
                Document.document_id.in_(document_ids),
                Document.document_type == "policy",
                Document.processing_status == "completed",
            )
            .all()
        )

        return {
            document.document_id: hashlib.sha256(
                document.extracted_text.encode("utf-8")
            ).hexdigest()
            for document in documents
            if document.extracted_text
        }
