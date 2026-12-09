from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class BackgroundTaskResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    task_id: str
    workflow_id: str
    requested_by: str

    status: Literal[
        "queued",
        "running",
        "completed",
        "failed",
        "needs_reconciliation",
    ]

    attempts: int
    result: dict | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime

    payment_authorized: Literal[False] = False
    advisory_only: Literal[True] = True
