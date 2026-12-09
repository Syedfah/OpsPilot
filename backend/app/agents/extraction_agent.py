from app.database.connection import SessionLocal
from app.services.invoice_extraction_service import (
    extract_invoice_information,
)
from app.services.invoice_extraction_record_service import (
    save_invoice_extraction,
)
from app.workflows.state import InvoiceWorkflowState


def extraction_agent(state: InvoiceWorkflowState) -> dict:

    try:

        extracted = extract_invoice_information(
            state["document_text"]
        )

        with SessionLocal() as db:

            record = save_invoice_extraction(
                db,
                state["document_id"],
                extracted,
            )

            extraction_id = record.extraction_id

        return {
            "extraction_id": extraction_id,
            "extracted_data": extracted.model_dump(mode="json"),
            "current_step": "invoice_extraction",
            "completed_steps": ["invoice_extraction"],
            "status": "processing",
        }

    except Exception:

        return {
            "status": "failed",
            "current_step": "invoice_extraction",
            "errors": ["Invoice extraction failed."],
        }
