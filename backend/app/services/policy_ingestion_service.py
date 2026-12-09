from sqlalchemy.orm import Session

from app.models.document import Document
from app.rag.ingestion import ingest_policy_document
from app.schemas.rag import PolicyIngestionResponse


class PolicyDocumentNotFoundError(Exception):
    pass


class PolicyIngestionError(Exception):
    pass


def index_policy_document(
    db: Session,
    document_id: int,
) -> PolicyIngestionResponse:

    document = db.get(Document, document_id)

    if document is None:
        raise PolicyDocumentNotFoundError(
            "Document not found."
        )

    if document.document_type != "policy":
        raise PolicyIngestionError(
            "Only policy documents can be indexed."
        )

    if document.processing_status != "completed":
        raise PolicyIngestionError(
            "Process the document before indexing."
        )

    if not document.extracted_text or not document.extracted_text.strip():
        raise PolicyIngestionError(
            "Document contains no readable text."
        )

    filename = document.original_filename
    extracted_text = document.extracted_text

    # Release the database transaction before embedding.
    db.rollback()

    result = ingest_policy_document(
        document_id=document_id,
        filename=filename,
        extracted_text=extracted_text,
    )

    return PolicyIngestionResponse(**result)
