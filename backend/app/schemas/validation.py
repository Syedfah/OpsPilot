from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ValidationCheck(BaseModel):
    check: str
    passed: bool


class ValidationResponse(BaseModel):
    invoice_id: int
    purchase_order_id: int | None = None
    status: Literal["verified", "needs_review"]
    checks: list[ValidationCheck]
    issues: list[str]


class ValidationHistoryResponse(ValidationResponse):
    validation_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)