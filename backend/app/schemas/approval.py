from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApprovalDecision(BaseModel):

    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]

    comments: str = Field(
        min_length=1,
        max_length=2000,
    )


class ApprovalResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    approval_id: int
    workflow_id: str
    document_id: int
    extraction_id: int
    required_role: str
    invoice_amount: Decimal
    currency: str

    status: Literal[
        "pending",
        "approved",
        "rejected",
    ]

    reviewer_id: str | None = None
    reviewer_role: str | None = None
    comments: str | None = None

    created_at: datetime
    decided_at: datetime | None = None

    payment_authorized: Literal[False] = False
