from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.models.invoice import Invoice


def create_test_invoice(invoice_number: str) -> Invoice:
    return Invoice(
        invoice_number=invoice_number,
        vendor_id=2,
        po_id=1,
        invoice_date=date(2026, 12, 1),
        due_date=date(2026, 12, 31),
        invoice_amount=Decimal("125000.00"),
        currency="INR",
        verification_status="pending"
    )


with SessionLocal() as db:
    try:
        invoice_number = f"INV-TEST-{uuid4().hex[:12]}"

        first_invoice = create_test_invoice(invoice_number)

        db.add(first_invoice)
        db.flush()

        print("First invoice inserted successfully.")

        test_cases = [
            ("Exact duplicate", invoice_number),
            ("Case-insensitive duplicate", invoice_number.lower()),
            ("Whitespace duplicate", f"  {invoice_number}  ")
        ]

        for test_name, duplicate_number in test_cases:
            try:
                with db.begin_nested():
                    duplicate = create_test_invoice(
                        duplicate_number
                    )

                    db.add(duplicate)
                    db.flush()

            except IntegrityError as error:
                constraint_name = error.orig.diag.constraint_name

                if constraint_name != "uq_invoices_vendor_invoice_number":
                    raise

                print(f"{test_name}: PASSED - Duplicate rejected.")

            else:
                raise AssertionError(
                    f"{test_name}: FAILED - Duplicate accepted."
                )

        print("All database uniqueness tests passed!")

    finally:
        db.rollback()
        print("Temporary transaction rolled back.")