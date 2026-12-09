import logging

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Header

from redis.exceptions import RedisError

from app.schemas.approval_workflow import ApprovalWorkflowStart
from app.schemas.background_task import BackgroundTaskResponse

from app.security.reviewer_auth import ReviewerIdentity
from app.security.approval_api_access import require_workflow_starter

from app.infrastructure.task_schema import WorkflowTask
from app.infrastructure.task_queue import TaskQueue
from app.infrastructure.redis_connection import create_redis_client

from app.services.background_task_service import (
    create_background_task,
    get_background_task,
)

from app.services.approval_service import ApprovalConflictError


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/tasks",
    tags=["Background Workflow Tasks"],
)


@router.post(
    "/approval",
    response_model=BackgroundTaskResponse,
    status_code=202,
)
def submit_task(
    request: ApprovalWorkflowStart,
    idempotency_key: UUID = Header(alias="Idempotency-Key"),
    reviewer: ReviewerIdentity = Depends(require_workflow_starter),
):

    task = WorkflowTask(
        task_id=idempotency_key,
        document_id=request.document_id,
        policy_document_id=request.policy_document_id,
        execution_mode=request.execution_mode,
        requested_by=reviewer.reviewer_id,
    )

    try:

        record = create_background_task(task)

    except ApprovalConflictError:

        raise HTTPException(
            status_code=409,
            detail="Task ID already used.",
        ) from None

    if record.status == "queued":

        client = create_redis_client()

        try:

            queue = TaskQueue(client)
            queue.initialize()
            queue.enqueue(task)

        except RedisError:

            logger.warning(
                "Redis dispatch unavailable. Task remains durable."
            )

        finally:

            client.close()

    return record


@router.get(
    "/{task_id}",
    response_model=BackgroundTaskResponse,
)
def retrieve_task(
    task_id: UUID,
    reviewer: ReviewerIdentity = Depends(require_workflow_starter),
):

    try:

        return get_background_task(
            str(task_id),
            reviewer.reviewer_id,
        )

    except LookupError:

        raise HTTPException(
            status_code=404,
            detail="Task not found.",
        ) from None
