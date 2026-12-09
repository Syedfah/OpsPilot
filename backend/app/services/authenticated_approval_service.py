from sqlalchemy.orm import Session

from app.schemas.approval import (
    ApprovalDecision,
    ApprovalResponse,
)

from app.security.reviewer_auth import (
    authenticate_reviewer,
)

from app.services.approval_service import (
    record_approval_decision,
)


def submit_authenticated_decision(
    db: Session,
    workflow_id: str,
    token: str,
    decision: ApprovalDecision,
) -> ApprovalResponse:

    reviewer = authenticate_reviewer(token)

    return record_approval_decision(
        db=db,
        workflow_id=workflow_id,
        reviewer_id=reviewer.reviewer_id,
        reviewer_role=reviewer.role,
        decision=decision,
    )
