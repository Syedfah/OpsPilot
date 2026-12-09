from app.database.connection import SessionLocal
from app.models.invoice_extraction import InvoiceExtractionRecord
from app.services.extraction_validation_service import (
    validate_invoice_extraction
)


with SessionLocal() as db:
    try:
        original = db.get(InvoiceExtractionRecord, 1)

        if original is None:
            raise ValueError("Original extraction not found.")

        invalid_data = dict(original.extracted_data)

        invalid_data["invoice_amount"] = "150000.00"
        invalid_data["currency"] = "USD"

        record = InvoiceExtractionRecord(
            document_id=original.document_id,
            extracted_data=invalid_data,
            model_name=original.model_name,
            review_status="pending_review"
        )

        db.add(record)
        db.flush()

        result = validate_invoice_extraction(
            db, record.extraction_id
        )

        print("Validation status:", result.status)
        print("Total checks:", len(result.checks))
        print("Passed:", sum(c.passed for c in result.checks))
        print("Errors:", result.errors)
        print("Warnings:", result.warnings)

        assert result.status == "needs_review"
        assert len(result.errors) == 2

        print("Invalid invoice validation test passed!")

    finally:
        db.rollback()
        print("Temporary transaction rolled back.")