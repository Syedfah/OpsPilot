from sqlalchemy import select, text
from app.models.approval import ApprovalRequest
from sqlalchemy.dialects.postgresql import insert

from app.database.connection import SessionLocal
from app.models.background_task import BackgroundTask
from app.schemas.background_task import BackgroundTaskResponse
from app.infrastructure.task_schema import WorkflowTask
from app.services.approval_service import ApprovalConflictError


def create_background_task(task: WorkflowTask):

    task_id = str(task.task_id)
    payload = task.model_dump(mode="json")

    with SessionLocal() as db:

        db.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": -7000000000000000000 + task.document_id},
        )

        existing = db.get(BackgroundTask, task_id)

        if existing is not None:
            if existing.payload != payload:
                raise ApprovalConflictError("Task ID already used.")

            return BackgroundTaskResponse.model_validate(existing)

        conflicting_task = db.scalar(
            select(BackgroundTask.task_id)
            .where(
                BackgroundTask.payload["document_id"].as_integer()
                == task.document_id,
                BackgroundTask.status.in_(
                    ["queued", "running", "needs_reconciliation"]
                ),
            )
            .limit(1)
        )

        conflicting_approval = db.scalar(
            select(ApprovalRequest.approval_id)
            .where(
                ApprovalRequest.document_id == task.document_id,
                ApprovalRequest.status.in_(["pending", "approved"]),
            )
            .limit(1)
        )

        if conflicting_task or conflicting_approval:
            raise ApprovalConflictError(
                "Document already has an active task or approval."
            )

        statement = insert(BackgroundTask).values(
            task_id=task_id,
            workflow_id=f"approval-{task_id}",
            requested_by=task.requested_by,
            status="queued",
            payload=payload,
            attempts=0,
        ).on_conflict_do_nothing(
            index_elements=["task_id"]
        )

        db.execute(statement)

        record = db.get(BackgroundTask, task_id)

        if record.payload != payload:
            raise ApprovalConflictError(
                "Task ID already used."
            )

        db.commit()
        db.refresh(record)

        return BackgroundTaskResponse.model_validate(record)


def get_background_task(task_id: str, requested_by: str):

    with SessionLocal() as db:

        record = db.get(BackgroundTask, task_id)

        if record is None or record.requested_by != requested_by:
            raise LookupError("Task not found.")

        return BackgroundTaskResponse.model_validate(record)


def list_queued_tasks(limit: int = 20):

    with SessionLocal() as db:

        records = db.scalars(
            select(BackgroundTask)
            .where(BackgroundTask.status == "queued")
            .order_by(BackgroundTask.created_at)
            .limit(limit)
        ).all()

        return [record.task_id for record in records]
