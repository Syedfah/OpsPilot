
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PurchaseOrderCreate(BaseModel):
    po_number: str = Field(min_length=2, max_length=50)
    vendor_id: int = Field(gt=0)
    order_date: date
    expected_delivery_date: date | None = None
    total_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    status: str = Field(default="pending", max_length=30)


class PurchaseOrderUpdate(BaseModel):
    po_number: str | None = Field(default=None, min_length=2, max_length=50)
    vendor_id: int | None = Field(default=None, gt=0)
    order_date: date | None = None
    expected_delivery_date: date | None = None
    total_amount: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=2
    )
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    status: str | None = Field(default=None, max_length=30)


class PurchaseOrderResponse(BaseModel):
    po_id: int
    po_number: str
    vendor_id: int
    order_date: date
    expected_delivery_date: date | None
    total_amount: Decimal
    currency: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
