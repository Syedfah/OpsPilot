from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    Index,
    text,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Invoice(Base):
    __tablename__ = "invoices"

    invoice_id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    invoice_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True
    )

    vendor_id: Mapped[int] = mapped_column(
        ForeignKey("vendors.vendor_id"),
        nullable=False,
        index=True
    )

    po_id: Mapped[int | None] = mapped_column(
        ForeignKey("purchase_orders.po_id"),
        nullable=True,
        index=True
    )

    invoice_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    due_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    invoice_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False
    )

    verification_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    document_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    vendor: Mapped["Vendor"] = relationship(
        back_populates="invoices"
    )

    purchase_order: Mapped["PurchaseOrder | None"] = relationship(
        back_populates="invoices"
    )

    __table_args__ = (
        Index(
            "uq_invoices_vendor_invoice_number",
            vendor_id,
            text("lower(TRIM(BOTH FROM invoice_number))"),
            unique=True
        ),
    )
