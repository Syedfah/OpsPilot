from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.invoice_extraction import InvoiceExtractionRecord
from app.schemas.invoice_extraction import InvoiceExtraction


def save_invoice_extraction(
    db: Session,
    document_id: int,
    extracted_data: InvoiceExtraction
) -> InvoiceExtractionRecord:

    record = InvoiceExtractionRecord(
        document_id=document_id,
        extracted_data=extracted_data.model_dump(mode="json"),
        model_name=settings.GROQ_MODEL,
        review_status="pending_review"
    )

    try:
        db.add(record)
        db.flush()
        db.refresh(record)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return record


def get_invoice_extraction(
    db: Session,
    extraction_id: int
) -> InvoiceExtractionRecord | None:

    return db.get(InvoiceExtractionRecord, extraction_id)


def get_document_extractions(
    db: Session,
    document_id: int,
    skip: int = 0,
    limit: int = 20
) -> list[InvoiceExtractionRecord]:

    statement = (
        select(InvoiceExtractionRecord)
        .where(
            InvoiceExtractionRecord.document_id == document_id
        )
        .order_by(
            InvoiceExtractionRecord.created_at.desc(),
            InvoiceExtractionRecord.extraction_id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())