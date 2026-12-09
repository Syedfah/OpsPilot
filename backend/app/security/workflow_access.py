from sqlalchemy.orm import Session

from app.schemas.approval import ApprovalResponse

from app.security.reviewer_auth import ReviewerIdentity

from app.services.approval_rules import can_review_approval

from app.services.approval_service import (
    get_approval_request,
    ApprovalPermissionError,
)


def authorize_workflow_access(
    db: Session,
    workflow_id: str,
    reviewer: ReviewerIdentity,
) -> ApprovalResponse:

    if (
        not isinstance(workflow_id, str)
        or not workflow_id.startswith("approval-")
        or len(workflow_id) > 100
    ):

        raise LookupError("Approval workflow not found.")

    approval = get_approval_request(
        db,
        workflow_id,
    )

    if not can_review_approval(
        reviewer.role,
        approval.required_role,
    ):

        raise ApprovalPermissionError(
            "Reviewer cannot access this approval workflow."
        )

    return approval
