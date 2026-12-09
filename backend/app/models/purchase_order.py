
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    String,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    po_id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    po_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
        index=True
    )

    vendor_id: Mapped[int] = mapped_column(
        ForeignKey("vendors.vendor_id"),
        nullable=False,
        index=True
    )

    order_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    expected_delivery_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        default="INR",
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    vendor: Mapped["Vendor"] = relationship(
        back_populates="purchase_orders"
    )

    invoices: Mapped[list["Invoice"]] = relationship(
        back_populates="purchase_order"
    )
