import hashlib

from decimal import Decimal

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.invoice import Invoice
from app.models.vendor import Vendor
from app.models.purchase_order import PurchaseOrder
from app.models.invoice_extraction import InvoiceExtractionRecord

from app.schemas.invoice_extraction import InvoiceExtraction

from app.security.approved_policy import (
    APPROVED_POLICY_DOCUMENT_ID,
    APPROVED_POLICY_SHA256,
    APPROVED_POLICY_VERSION,
)

from app.services.approval_rules import (
    get_required_approval_role,
)

from app.services.extraction_validation_service import (
    validate_invoice_extraction,
)


class ApprovalEligibilityError(Exception):
    pass


def verify_approved_policy(
    db: Session,
    policy_document_id: int,
) -> str:

    if policy_document_id != APPROVED_POLICY_DOCUMENT_ID:

        raise ApprovalEligibilityError(
            "Policy document is not approved for this workflow."
        )

    document = db.get(
        Document,
        policy_document_id,
    )

    if (
        document is None
        or document.document_type != "policy"
        or document.processing_status != "completed"
        or not document.extracted_text
    ):

        raise ApprovalEligibilityError(
            "Approved policy document is unavailable."
        )

    current_hash = hashlib.sha256(
        document.extracted_text.encode("utf-8")
    ).hexdigest()

    if current_hash != APPROVED_POLICY_SHA256:

        raise ApprovalEligibilityError(
            "Policy content has changed. Review required."
        )

    return current_hash


def verify_approval_eligibility(
    db: Session,
    document_id: int,
    extraction_id: int,
    policy_document_id: int,
) -> dict:

    policy_hash = verify_approved_policy(
        db,
        policy_document_id,
    )

    document = db.get(Document, document_id)

    if (
        document is None
        or document.document_type != "invoice"
        or document.processing_status != "completed"
        or document.invoice_id is not None
    ):

        raise ApprovalEligibilityError(
            "Invoice document is not eligible."
        )

    extraction = db.get(
        InvoiceExtractionRecord,
        extraction_id,
    )

    if (
        extraction is None
        or extraction.document_id != document_id
    ):

        raise ApprovalEligibilityError(
            "Invalid invoice extraction record."
        )

    data = InvoiceExtraction.model_validate(
        extraction.extracted_data
    )

    validation = validate_invoice_extraction(
        db,
        extraction_id,
    )

    if (
        validation.status != "valid"
        or validation.errors
    ):

        raise ApprovalEligibilityError(
            "Invoice validation has not passed."
        )

    if validation.warnings:

        raise ApprovalEligibilityError(
            "Invoice contains missing information."
        )

    if not data.vendor_tax_id or not data.vendor_tax_id.strip():

        raise ApprovalEligibilityError(
            "Vendor tax identification is required."
        )

    vendor = db.get(
        Vendor,
        validation.vendor_id,
    )

    if (
        vendor is None
        or not vendor.is_active
        or not vendor.tax_id
        or vendor.tax_id.strip().upper()
        != data.vendor_tax_id.strip().upper()
    ):

        raise ApprovalEligibilityError(
            "Vendor tax identification could not be matched."
        )

    purchase_order = db.get(
        PurchaseOrder,
        validation.purchase_order_id,
    )

    if (
        purchase_order is None
        or purchase_order.status.strip().lower()
        != "approved"
    ):

        raise ApprovalEligibilityError(
            "An approved purchase order is required."
        )

    if purchase_order.vendor_id != vendor.vendor_id:

        raise ApprovalEligibilityError(
            "Purchase order vendor mismatch."
        )

    if purchase_order.currency != data.currency:

        raise ApprovalEligibilityError(
            "Invoice and purchase order currency mismatch."
        )

    amount = data.invoice_amount

    if amount is None:

        raise ApprovalEligibilityError(
            "Invoice amount is required."
        )

    try:

        required_role = get_required_approval_role(
            amount,
            data.currency,
        )

    except ValueError as exc:

        raise ApprovalEligibilityError(str(exc)) from exc

    if (
        amount > Decimal("9999999999.99")
        or amount != amount.quantize(Decimal("0.01"))
    ):

        raise ApprovalEligibilityError(
            "Invoice amount exceeds supported precision."
        )

    billed_amount = db.scalar(
        select(
            func.coalesce(
                func.sum(Invoice.invoice_amount),
                0,
            )
        ).where(
            Invoice.po_id == purchase_order.po_id
        )
    )

    remaining_amount = (
        purchase_order.total_amount - billed_amount
    )

    if amount > remaining_amount:

        raise ApprovalEligibilityError(
            "Invoice exceeds remaining purchase order balance."
        )

    return {
        "eligible": True,
        "document_id": document_id,
        "extraction_id": extraction_id,
        "vendor_id": vendor.vendor_id,
        "purchase_order_id": purchase_order.po_id,
        "invoice_amount": str(amount),
        "currency": data.currency,
        "billed_amount": str(billed_amount),
        "remaining_amount": str(remaining_amount),
        "required_role": required_role,
        "policy_document_id": policy_document_id,
        "policy_hash": policy_hash,
        "policy_version": APPROVED_POLICY_VERSION,
        "payment_authorized": False,
    }
