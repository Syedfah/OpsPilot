from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApprovalWorkflowStart(BaseModel):

    model_config = ConfigDict(extra="forbid")

    document_id: int = Field(gt=0)
    policy_document_id: int = Field(gt=0)

    execution_mode: Literal[
        "sequential",
        "parallel",
    ] = "sequential"


class ApprovalWorkflowResponse(BaseModel):

    thread_id: str
    document_id: int
    policy_document_id: int

    execution_mode: Literal[
        "sequential",
        "parallel",
    ]

    status: str
    current_step: str

    completed_steps: list[str] = Field(
        default_factory=list
    )

    errors: list[str] = Field(
        default_factory=list
    )

    node_metrics: list[dict] = Field(
        default_factory=list
    )

    supervisor_decisions: list[str] = Field(
        default_factory=list
    )

    next_nodes: list[str] = Field(
        default_factory=list
    )

    final_report: dict | None = None

    approval_required: Literal[True] = True

    approval_id: int | None = None

    approval_status: Literal[
        "not_required",
        "pending",
        "approved",
        "rejected",
        "ineligible",
    ] | None = None

    approval_result: dict | None = None

    interrupts: list[dict] = Field(
        default_factory=list
    )

    payment_authorized: Literal[False] = False
    advisory_only: Literal[True] = True


class ApprovalAuditResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    event_id: int
    approval_id: int
    workflow_id: str

    event_type: Literal[
        "approval_requested",
        "approval_approved",
        "approval_rejected",
    ]

    previous_status: str | None
    new_status: str

    actor_id: str
    actor_role: str

    details: dict
    created_at: datetime
