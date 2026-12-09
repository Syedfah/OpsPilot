
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class InvoiceCreate(BaseModel):
    invoice_number: str = Field(min_length=2, max_length=50)
    vendor_id: int = Field(gt=0)
    po_id: int | None = Field(default=None, gt=0)
    invoice_date: date
    due_date: date | None = None
    invoice_amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    verification_status: str = Field(default="pending", max_length=30)


class InvoiceUpdate(BaseModel):
    invoice_number: str | None = Field(
        default=None,
        min_length=2,
        max_length=50
    )
    vendor_id: int | None = Field(default=None, gt=0)
    po_id: int | None = Field(default=None, gt=0)
    invoice_date: date | None = None
    due_date: date | None = None
    invoice_amount: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2
    )
    currency: str | None = Field(
        default=None,
        pattern=r"^[A-Z]{3}$"
    )
    verification_status: str | None = Field(
        default=None,
        max_length=30
    )


class InvoiceResponse(BaseModel):
    invoice_id: int
    invoice_number: str
    vendor_id: int
    po_id: int | None
    invoice_date: date
    due_date: date | None
    invoice_amount: Decimal
    currency: str
    verification_status: str
    document_path: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
