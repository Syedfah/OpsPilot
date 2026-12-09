from typing import Literal

from pydantic import BaseModel, Field


class ExtractionValidationCheck(BaseModel):
    field: str
    passed: bool
    message: str


class ExtractionValidationResponse(BaseModel):
    extraction_id: int
    document_id: int

    vendor_id: int | None = None
    purchase_order_id: int | None = None

    status: Literal["valid", "needs_review"]

    checks: list[ExtractionValidationCheck] = Field(
        default_factory=list
    )

    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)