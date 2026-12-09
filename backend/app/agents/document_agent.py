from app.database.connection import SessionLocal
from app.models.document import Document
from app.services.document_service import process_document
from app.workflows.state import InvoiceWorkflowState


def document_agent(state: InvoiceWorkflowState) -> dict:

    try:

        with SessionLocal() as db:

            document = db.get(
                Document,
                state["document_id"],
            )

            if document is None:
                return {
                    "status": "failed",
                    "current_step": "document_processing",
                    "errors": ["Document not found."],
                }

            if document.document_type != "invoice":
                return {
                    "status": "failed",
                    "current_step": "document_processing",
                    "errors": ["Only invoice documents are supported."],
                }

            if document.invoice_id is not None:
                return {
                    "status": "needs_review",
                    "current_step": "document_processing",
                    "errors": [
                        "Document is already linked to an invoice."
                    ],
                }

            if document.processing_status != "completed":

                document = process_document(
                    db,
                    state["document_id"],
                )

            if (
                document.processing_status != "completed"
                or not document.extracted_text
            ):

                return {
                    "status": "failed",
                    "current_step": "document_processing",
                    "errors": ["Document processing unsuccessful."],
                }

            text = document.extracted_text

        return {
            "document_text": text,
            "status": "processing",
            "current_step": "document_processing",
            "completed_steps": ["document_processing"],
        }

    except Exception:

        return {
            "status": "failed",
            "current_step": "document_processing",
            "errors": ["Document processing failed."],
        }
