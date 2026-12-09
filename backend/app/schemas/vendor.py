
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class VendorCreate(BaseModel):
    vendor_name: str = Field(min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    tax_id: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)


class VendorUpdate(BaseModel):
    vendor_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    tax_id: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)


class VendorResponse(BaseModel):
    vendor_id: int
    vendor_name: str
    email: str | None
    phone: str | None
    tax_id: str | None
    address: str | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
