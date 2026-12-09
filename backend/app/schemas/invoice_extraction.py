from datetime import date
from decimal import Decimal
from datetime import datetime
from pydantic import ConfigDict

from pydantic import BaseModel, Field


class InvoiceExtraction(BaseModel):
    invoice_number: str | None = Field(
        default=None,
        description="Unique invoice reference number"
    )

    vendor_name: str | None = Field(
        default=None,
        description="Name of the vendor issuing the invoice"
    )

    vendor_tax_id: str | None = Field(
        default=None,
        description="Vendor GSTIN or tax identification number"
    )

    purchase_order_number: str | None = Field(
        default=None,
        description="Referenced purchase order number"
    )

    invoice_date: date | None = Field(
        default=None,
        description="Invoice issue date in YYYY-MM-DD format"
    )

    due_date: date | None = Field(
        default=None,
        description="Payment due date in YYYY-MM-DD format"
    )

    invoice_amount: Decimal | None = Field(
        default=None,
        description="Final total invoice amount including applicable taxes"
    )

    currency: str | None = Field(
        default=None,
        description="Three-letter currency code such as INR or USD"
    )
class InvoiceExtractionResponse(BaseModel):
    extraction_id: int
    document_id: int
    extracted_data: InvoiceExtraction
    model_name: str
    review_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
