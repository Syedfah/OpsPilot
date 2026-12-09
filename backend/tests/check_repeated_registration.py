from sqlalchemy import select, func

from app.database.connection import SessionLocal
from app.models.invoice import Invoice
from app.models.document import Document
from app.services.invoice_registration_service import (
    register_invoice_from_extraction,
    InvoiceRegistrationError
)


with SessionLocal() as db:
    statement = select(func.count()).select_from(Invoice)

    count_before = db.scalar(statement)

    print("Invoice count before:", count_before)

    try:
        register_invoice_from_extraction(db, 1)

    except InvoiceRegistrationError as error:
        print("Registration rejected:", str(error))

        assert str(error) == (
            "This document is already linked to an invoice."
        )

    else:
        raise AssertionError(
            "Repeated registration was incorrectly accepted."
        )

    count_after = db.scalar(statement)
    document = db.get(Document, 2)

    print("Invoice count after:", count_after)
    print("Linked invoice ID:", document.invoice_id)
    print("Invoice count unchanged:", count_before == count_after)

    assert count_before == count_after
    assert document.invoice_id == 6

    print("Repeated registration test passed!")