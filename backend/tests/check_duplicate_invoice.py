from datetime import date
from decimal import Decimal

from app.database.connection import SessionLocal
from app.models.vendor import Vendor
from app.models.invoice import Invoice
from app.schemas.invoice_extraction import InvoiceExtraction
from app.services.extraction_validation_service import (
    validate_duplicate_invoice
)


with SessionLocal() as db:
    try:
        vendor = db.get(Vendor, 2)

        if vendor is None:
            raise ValueError("Test vendor not found.")

        invoice = Invoice(
            invoice_number="INV-DUPLICATE-TEST",
            vendor_id=2,
            po_id=1,
            invoice_date=date(2026, 12, 1),
            due_date=date(2026, 12, 31),
            invoice_amount=Decimal("125000.00"),
            currency="INR",
            verification_status="pending"
        )

        db.add(invoice)
        db.flush()

        data = InvoiceExtraction(
            invoice_number="INV-DUPLICATE-TEST"
        )

        checks, errors = validate_duplicate_invoice(
            db, data, vendor
        )

        print("Total checks:", len(checks))
        print("Passed:", sum(c.passed for c in checks))
        print("Message:", checks[0].message)
        print("Errors:", errors)

        assert len(checks) == 1
        assert not checks[0].passed
        assert errors

        print("Duplicate detection test passed!")

    finally:
        db.rollback()
        print("Temporary transaction rolled back.")