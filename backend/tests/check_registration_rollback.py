from uuid import uuid4
from unittest.mock import patch

from sqlalchemy import select, func

from app.database.connection import SessionLocal
from app.models.document import Document
from app.models.invoice import Invoice
from app.models.invoice_extraction import InvoiceExtractionRecord
from app.services.invoice_registration_service import (
    register_invoice_from_extraction
)


with SessionLocal() as db:
    original = db.get(InvoiceExtractionRecord, 1)
    original_document = db.get(Document, 2)

    test_number = f"INV-ROLLBACK-{uuid4().hex[:10]}"

    document = Document(
        original_filename="rollback_test.pdf",
        stored_filename=f"{uuid4().hex}.pdf",
        file_path=original_document.file_path,
        document_type="invoice",
        content_type="application/pdf",
        file_size=original_document.file_size,
        processing_status="completed",
        extracted_text=original_document.extracted_text
    )

    db.add(document)
    db.flush()

    data = dict(original.extracted_data)
    data["invoice_number"] = test_number

    extraction = InvoiceExtractionRecord(
        document_id=document.document_id,
        extracted_data=data,
        model_name=original.model_name,
        review_status="pending_review"
    )

    db.add(extraction)
    db.flush()

    extraction_id = extraction.extraction_id
    document_id = document.document_id

    count_statement = select(func.count()).select_from(Invoice)
    count_before = db.scalar(count_statement)

    print("Invoice count before:", count_before)

    try:
        with patch.object(
            db,
            "commit",
            side_effect=RuntimeError("Simulated commit failure")
        ):
            register_invoice_from_extraction(
                db, extraction_id
            )

    except RuntimeError as error:
        assert str(error) == "Simulated commit failure"
        print("Simulated failure detected:", str(error))

    else:
        raise AssertionError(
            "Expected registration failure did not occur."
        )

    count_after = db.scalar(count_statement)

    invoice = db.scalar(
        select(Invoice).where(
            Invoice.invoice_number == test_number
        )
    )

    remaining_document = db.get(Document, document_id)

    remaining_extraction = db.get(
        InvoiceExtractionRecord,
        extraction_id
    )

    print("Invoice count after:", count_after)
    print("Invoice count unchanged:", count_before == count_after)
    print("Temporary invoice removed:", invoice is None)
    print("Temporary document removed:", remaining_document is None)
    print("Temporary extraction removed:", remaining_extraction is None)

    assert count_before == count_after
    assert invoice is None
    assert remaining_document is None
    assert remaining_extraction is None

    print("Registration rollback test passed!")
    