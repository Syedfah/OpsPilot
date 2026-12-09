from sqlalchemy.orm import Session

from app.services import invoice_service
from app.services import purchase_order_service
from app.services.validation_history_service import create_validation_history


def validate_invoice(db: Session, invoice_id: int) -> dict:
    invoice = invoice_service.get_invoice(db, invoice_id)

    if invoice is None:
        raise ValueError("Invoice not found.")

    checks = []
    issues = []

    if invoice.po_id is None:
        issues.append(
            "No purchase order is linked to this invoice."
        )

    else:
        purchase_order = purchase_order_service.get_purchase_order(
            db, invoice.po_id
        )

        if purchase_order is None:
            raise ValueError("Linked purchase order not found.")

        vendor_match = invoice.vendor_id == purchase_order.vendor_id

        checks.append({
            "check": "vendor_match",
            "passed": vendor_match
        })

        if not vendor_match:
            issues.append(
                "Invoice vendor does not match purchase order vendor."
            )

        amount_match = (
            invoice.invoice_amount == purchase_order.total_amount
        )

        checks.append({
            "check": "amount_match",
            "passed": amount_match
        })

        if not amount_match:
            issues.append(
                f"Amount mismatch: Invoice amount is "
                f"{invoice.invoice_amount}, but purchase order amount is "
                f"{purchase_order.total_amount}."
            )

        currency_match = invoice.currency == purchase_order.currency

        checks.append({
            "check": "currency_match",
            "passed": currency_match
        })

        if not currency_match:
            issues.append(
                "Invoice currency does not match purchase order currency."
            )

        po_active = purchase_order.status != "cancelled"

        checks.append({
            "check": "purchase_order_status",
            "passed": po_active
        })

        if not po_active:
            issues.append(
                "The linked purchase order has been cancelled."
            )

    validation_status = "needs_review" if issues else "verified"

    result = {
        "invoice_id": invoice.invoice_id,
        "purchase_order_id": invoice.po_id,
        "status": validation_status,
        "checks": checks,
        "issues": issues
    }

    try:
        invoice.verification_status = validation_status

        create_validation_history(db, result)

        db.commit()

    except Exception:
        db.rollback()
        raise

    return result