from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.invoice import Invoice
from app.models.invoice_extraction import InvoiceExtractionRecord
from app.schemas.invoice_extraction import InvoiceExtraction
from app.schemas.invoice_registration import InvoiceRegistrationResponse
from app.services.extraction_validation_service import (
    validate_invoice_extraction
)


class InvoiceRegistrationError(Exception):
    pass


class InvoiceRegistrationNotFoundError(InvoiceRegistrationError):
    pass


def register_invoice_from_extraction(
    db: Session,
    extraction_id: int
) -> InvoiceRegistrationResponse:

    try:
        record = db.get(
            InvoiceExtractionRecord,
            extraction_id
        )

        if record is None:
            raise InvoiceRegistrationNotFoundError(
                "Invoice extraction record not found."
            )

        statement = (
            select(Document)
            .where(Document.document_id == record.document_id)
            .with_for_update()
        )

        document = db.scalars(statement).one_or_none()

        if document is None:
            raise InvoiceRegistrationNotFoundError(
                "Original document not found."
            )

        if document.document_type != "invoice":
            raise InvoiceRegistrationError(
                "Only invoice documents can be registered."
            )

        if document.processing_status != "completed":
            raise InvoiceRegistrationError(
                "Document processing is not completed."
            )

        if document.invoice_id is not None:
            raise InvoiceRegistrationError(
                "This document is already linked to an invoice."
            )

        validation = validate_invoice_extraction(
            db, extraction_id
        )

        if validation.status != "valid":
            raise InvoiceRegistrationError(
                "Invoice validation failed: "
                + "; ".join(validation.errors)
            )

        if (
            validation.vendor_id is None
            or validation.purchase_order_id is None
        ):
            raise InvoiceRegistrationError(
                "Vendor or purchase order could not be matched."
            )

        data = InvoiceExtraction.model_validate(
            record.extracted_data
        )

        invoice = Invoice(
            invoice_number=data.invoice_number.strip(),
            vendor_id=validation.vendor_id,
            po_id=validation.purchase_order_id,
            invoice_date=data.invoice_date,
            due_date=data.due_date,
            invoice_amount=data.invoice_amount,
            currency=data.currency,
            verification_status="pending",
            document_path=document.file_path
        )

        db.add(invoice)
        db.flush()

        document.invoice_id = invoice.invoice_id

        db.flush()
        db.refresh(invoice)

        response = InvoiceRegistrationResponse(
            extraction_id=record.extraction_id,
            document_id=document.document_id,
            invoice_id=invoice.invoice_id,
            invoice_number=invoice.invoice_number,
            vendor_id=invoice.vendor_id,
            purchase_order_id=invoice.po_id,
            status="registered",
            message="Invoice registered successfully.",
            warnings=validation.warnings,
            created_at=invoice.created_at
        )

        db.commit()

        return response

    except IntegrityError as error:
        db.rollback()

        constraint_name = getattr(
            getattr(error.orig, "diag", None),
            "constraint_name",
            None
        )

        error_messages = {
            "uq_invoices_vendor_invoice_number":
                "Duplicate invoice detected.",

            "ck_invoice_positive_amount":
                "Invoice amount must be positive.",

            "ck_invoice_po_balance":
                "Invoice exceeds remaining purchase order balance.",

            "ck_invoice_po_status":
                "Cannot invoice a cancelled purchase order.",

            "ck_invoice_po_vendor":
                "Invoice vendor does not match purchase order.",

            "ck_invoice_po_currency":
                "Invoice currency does not match purchase order."
        }

        if constraint_name in error_messages:
            raise InvoiceRegistrationError(
                error_messages[constraint_name]
            ) from None

        raise

    except Exception:
        db.rollback()
        raise
    