from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class WorkflowTask(BaseModel):

    model_config = ConfigDict(extra="forbid")

    task_id: UUID = Field(default_factory=uuid4)

    task_type: Literal["approval_workflow"] = (
        "approval_workflow"
    )

    document_id: int = Field(gt=0)

    policy_document_id: int = Field(gt=0)

    execution_mode: Literal[
        "sequential",
        "parallel",
    ] = "sequential"

    requested_by: str = Field(
        min_length=1,
        max_length=100,
    )
