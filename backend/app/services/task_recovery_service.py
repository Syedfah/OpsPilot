from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.models.background_task import BackgroundTask
from app.persistence.workflow_lock import approval_workflow_lock
from app.services.approval_service import ApprovalConflictError


def calculate_backoff(attempt: int, maximum: int = 30):

    if attempt < 0 or maximum < 1:
        raise ValueError("Invalid retry configuration.")

    return min(2 ** min(attempt, 20), maximum)


def recover_interrupted_task(task_id: str):

    try:

        with approval_workflow_lock(f"task-{task_id}"):

            with SessionLocal() as db:

                record = db.scalar(
                    select(BackgroundTask)
                    .where(
                        BackgroundTask.task_id == task_id
                    )
                    .with_for_update()
                )

                if record is None:
                    return "missing"

                if record.status != "running":
                    return record.status

                record.status = "needs_reconciliation"

                record.error = (
                    "Worker execution was interrupted. "
                    "Verify workflow checkpoint before retrying."
                )

                db.commit()

                return "needs_reconciliation"

    except ApprovalConflictError:

        return "busy"


def recover_stale_tasks(
    stale_seconds: int = 300,
    limit: int = 100,
):

    if stale_seconds < 1 or not 1 <= limit <= 1000:
        raise ValueError("Invalid recovery configuration.")

    cutoff = datetime.now(timezone.utc) - timedelta(
        seconds=stale_seconds
    )

    with SessionLocal() as db:

        task_ids = db.scalars(
            select(BackgroundTask.task_id)
            .where(
                BackgroundTask.status == "running",
                BackgroundTask.updated_at <= cutoff,
            )
            .order_by(BackgroundTask.updated_at)
            .limit(limit)
        ).all()

    return {
        task_id: recover_interrupted_task(task_id)
        for task_id in task_ids
    }


def list_dead_letter_tasks(limit: int = 100):

    if not 1 <= limit <= 1000:
        raise ValueError("Invalid result limit.")

    with SessionLocal() as db:

        records = db.scalars(
            select(BackgroundTask)
            .where(
                BackgroundTask.status.in_(
                    ["failed", "needs_reconciliation"]
                )
            )
            .order_by(BackgroundTask.updated_at.desc())
            .limit(limit)
        ).all()

        return [
            {
                "task_id": record.task_id,
                "workflow_id": record.workflow_id,
                "status": record.status,
                "attempts": record.attempts,
                "error": record.error,
            }
            for record in records
        ]
