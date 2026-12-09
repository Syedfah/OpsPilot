from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class InvoiceRegistrationResponse(BaseModel):
    extraction_id: int
    document_id: int
    invoice_id: int
    invoice_number: str
    vendor_id: int
    purchase_order_id: int

    status: Literal["registered"] = "registered"

    message: str
    warnings: list[str] = Field(default_factory=list)

    created_at: datetime