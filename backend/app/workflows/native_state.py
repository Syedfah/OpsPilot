from typing import Literal

from app.workflows.supervisor_state import SupervisorState


class NativeWorkflowState(SupervisorState, total=False):

    validation_status: Literal[
        "processing", "failed", "needs_review"
    ]

    policy_status: Literal[
        "processing", "failed", "needs_review"
    ]

    validation_output: dict
    policy_output: dict
    analysis_output: dict

    approval_required: bool

    approval_status: Literal[
        "not_required",
        "pending",
        "approved",
        "rejected",
        "ineligible",
    ]

    approval_id: int
    approval_result: dict
    approval_policy_hash: str
    approval_policy_document_id: int
