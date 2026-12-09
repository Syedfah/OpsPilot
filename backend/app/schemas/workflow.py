from typing import Literal

from pydantic import BaseModel, Field


class WorkflowRequest(BaseModel):

    document_id: int = Field(gt=0)

    policy_document_id: int = Field(gt=0)

    execution_mode: Literal[
        "sequential", "parallel"
    ] = "sequential"


class NodeMetric(BaseModel):

    node: str

    status: str

    duration_seconds: float = Field(ge=0)


class WorkflowResponse(BaseModel):

    workflow_id: str

    document_id: int

    extraction_id: int | None = None

    execution_mode: Literal["sequential", "parallel"]

    status: Literal[
        "completed", "failed", "needs_review"
    ]

    extracted_data: dict | None = None

    validation: dict | None = None

    policy: dict | None = None

    completed_steps: list[str] = Field(
        default_factory=list
    )

    errors: list[str] = Field(default_factory=list)

    supervisor_decisions: list[str] = Field(
        default_factory=list
    )

    node_metrics: list[NodeMetric] = Field(
        default_factory=list
    )

    execution_time_seconds: float = Field(ge=0)

    payment_authorized: Literal[False] = False

    advisory_only: Literal[True] = True
