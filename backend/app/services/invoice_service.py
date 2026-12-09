
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.invoice import Invoice
from app.schemas.invoice import InvoiceCreate, InvoiceUpdate


def create_invoice(
    db: Session,
    invoice_data: InvoiceCreate
) -> Invoice:
    invoice = Invoice(**invoice_data.model_dump())

    db.add(invoice)
    db.commit()
    db.refresh(invoice)

    return invoice


def get_invoice(
    db: Session,
    invoice_id: int
) -> Invoice | None:
    return db.get(Invoice, invoice_id)


def get_invoices(
    db: Session,
    skip: int = 0,
    limit: int = 20
) -> list[Invoice]:
    statement = (
        select(Invoice)
        .order_by(Invoice.invoice_id)
        .offset(skip)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def update_invoice(
    db: Session,
    invoice: Invoice,
    invoice_data: InvoiceUpdate
) -> Invoice:
    update_data = invoice_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(invoice, field, value)

    db.commit()
    db.refresh(invoice)

    return invoice


def delete_invoice(
    db: Session,
    invoice: Invoice
) -> None:
    db.delete(invoice)
    db.commit()
