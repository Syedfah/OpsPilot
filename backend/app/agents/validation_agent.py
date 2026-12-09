from app.database.connection import SessionLocal
from app.services.extraction_validation_service import (
    validate_invoice_extraction,
)
from app.workflows.state import InvoiceWorkflowState


def validation_agent(state: InvoiceWorkflowState) -> dict:

    try:

        with SessionLocal() as db:

            result = validate_invoice_extraction(
                db,
                state["extraction_id"],
            )

            validation = result.model_dump(mode="json")

        return {
            "validation_result": validation,
            "current_step": "invoice_validation",
            "completed_steps": ["invoice_validation"],
            "status": (
                "processing"
                if result.status == "valid"
                else "needs_review"
            ),
            "errors": list(result.errors),
        }

    except Exception:

        return {
            "status": "failed",
            "current_step": "invoice_validation",
            "errors": ["Invoice validation failed."],
        }
