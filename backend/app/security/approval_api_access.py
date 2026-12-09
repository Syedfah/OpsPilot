from fastapi import Depends, HTTPException

from app.database.connection import SessionLocal

from app.security.api_auth import require_reviewer

from app.security.reviewer_auth import ReviewerIdentity

from app.security.workflow_access import (
    authorize_workflow_access,
)

from app.services.approval_service import (
    ApprovalPermissionError,
)


def require_workflow_starter(
    reviewer: ReviewerIdentity = Depends(
        require_reviewer
    ),
) -> ReviewerIdentity:

    if reviewer.role != "finance_director":

        raise HTTPException(
            status_code=403,
            detail="Workflow initiation permission required.",
        )

    return reviewer


def require_workflow_reviewer(
    thread_id: str,
    reviewer: ReviewerIdentity = Depends(
        require_reviewer
    ),
) -> ReviewerIdentity:

    try:

        with SessionLocal() as db:

            authorize_workflow_access(
                db=db,
                workflow_id=thread_id,
                reviewer=reviewer,
            )

    except (LookupError, ApprovalPermissionError):

        raise HTTPException(
            status_code=404,
            detail="Approval workflow not found.",
        ) from None

    return reviewer
