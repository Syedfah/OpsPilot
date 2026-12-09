import logging

from fastapi import APIRouter, Depends, HTTPException

from app.database.connection import SessionLocal

from app.schemas.approval import (
    ApprovalDecision,
    ApprovalResponse,
)

from app.schemas.approval_workflow import (
    ApprovalWorkflowStart,
    ApprovalWorkflowResponse,
    ApprovalAuditResponse,
)

from app.security.reviewer_auth import ReviewerIdentity

from app.security.approval_api_access import (
    require_workflow_starter,
    require_workflow_reviewer,
)

from app.services.approval_service import (
    get_approval_request,
    record_approval_decision,
    ApprovalPermissionError,
    ApprovalConflictError,
)

from app.services.approval_workflow_service import (
    start_approval_workflow,
    get_approval_workflow_state,
    resume_approval_workflow,
)

from app.services.approval_audit_service import (
    get_approval_audit_history,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/workflows/approval",
    tags=["Human Approval Workflows"],
)


def handle_workflow_error(exc: Exception):

    if isinstance(
        exc,
        (LookupError, ApprovalPermissionError),
    ):

        raise HTTPException(
            status_code=404,
            detail="Approval workflow not found.",
        ) from None

    if isinstance(exc, ApprovalConflictError):

        raise HTTPException(
            status_code=409,
            detail="Approval workflow state conflict.",
        ) from None

    logger.exception("Approval workflow operation failed.")

    raise HTTPException(
        status_code=500,
        detail="Unable to complete approval workflow operation.",
    ) from None


@router.post(
    "/start",
    response_model=ApprovalWorkflowResponse,
    status_code=201,
)
def start_workflow(
    request: ApprovalWorkflowStart,
    reviewer: ReviewerIdentity = Depends(
        require_workflow_starter
    ),
):

    raise HTTPException(
        status_code=409,
        detail="Use the background approval task endpoint.",
    )


@router.get(
    "/{thread_id}",
    response_model=ApprovalWorkflowResponse,
)
def retrieve_workflow(
    thread_id: str,
    reviewer: ReviewerIdentity = Depends(
        require_workflow_reviewer
    ),
):

    try:

        return get_approval_workflow_state(thread_id)

    except Exception as exc:

        handle_workflow_error(exc)


@router.get(
    "/{thread_id}/request",
    response_model=ApprovalResponse,
)
def retrieve_approval_request(
    thread_id: str,
    reviewer: ReviewerIdentity = Depends(
        require_workflow_reviewer
    ),
):

    try:

        with SessionLocal() as db:

            return get_approval_request(
                db,
                thread_id,
            )

    except Exception as exc:

        handle_workflow_error(exc)


@router.post(
    "/{thread_id}/decision",
    response_model=ApprovalResponse,
)
def submit_decision(
    thread_id: str,
    decision: ApprovalDecision,
    reviewer: ReviewerIdentity = Depends(
        require_workflow_reviewer
    ),
):

    if not decision.comments.strip():

        raise HTTPException(
            status_code=422,
            detail="Approval comments cannot be blank.",
        )

    try:

        with SessionLocal() as db:

            return record_approval_decision(
                db=db,
                workflow_id=thread_id,
                reviewer_id=reviewer.reviewer_id,
                reviewer_role=reviewer.role,
                decision=decision,
            )

    except Exception as exc:

        handle_workflow_error(exc)


@router.post(
    "/{thread_id}/resume",
    response_model=ApprovalWorkflowResponse,
)
def resume_workflow(
    thread_id: str,
    reviewer: ReviewerIdentity = Depends(
        require_workflow_reviewer
    ),
):

    try:

        return resume_approval_workflow(thread_id)

    except Exception as exc:

        handle_workflow_error(exc)


@router.get(
    "/{thread_id}/audit",
    response_model=list[ApprovalAuditResponse],
)
def retrieve_audit_history(
    thread_id: str,
    reviewer: ReviewerIdentity = Depends(
        require_workflow_reviewer
    ),
):

    try:

        with SessionLocal() as db:

            events = get_approval_audit_history(
                db,
                thread_id,
            )

            return [
                ApprovalAuditResponse.model_validate(event)
                for event in events
            ]

    except Exception as exc:

        handle_workflow_error(exc)
