import logging
import time
import os

from uuid import uuid4

from sqlalchemy import select

from redis.exceptions import RedisError

from app.database.connection import SessionLocal
from app.models.background_task import BackgroundTask
from app.infrastructure.redis_connection import create_redis_client
from app.infrastructure.task_queue import TaskQueue
from app.infrastructure.task_schema import WorkflowTask

from app.persistence.workflow_lock import approval_workflow_lock

from app.services.approval_service import ApprovalConflictError

from app.services.approval_workflow_service import (
    start_approval_workflow,
    get_approval_workflow_state,
)

from app.services.background_task_service import list_queued_tasks


from app.services.task_recovery_service import (
    calculate_backoff,
    recover_stale_tasks,
)


logger = logging.getLogger(__name__)


def process_task(task_id: str):

    try:

        with approval_workflow_lock(f"task-{task_id}"):

            return _process_task(task_id)

    except ApprovalConflictError:

        return "busy"


def _process_task(task_id: str):

    with SessionLocal() as db:

        record = db.scalar(
            select(BackgroundTask)
            .where(BackgroundTask.task_id == task_id)
            .with_for_update()
        )

        if record is None:
            return "missing"

        if record.status != "queued":
            return record.status

        task = WorkflowTask.model_validate(record.payload)
        workflow_id = record.workflow_id

        record.status = "running"
        record.attempts += 1

        db.commit()

    try:

        # Never start a second workflow if a checkpoint already exists.
        try:

            result = get_approval_workflow_state(workflow_id)

        except LookupError:

            result = start_approval_workflow(
                document_id=task.document_id,
                policy_document_id=task.policy_document_id,
                execution_mode=task.execution_mode,
                thread_id=workflow_id,
            )

        status = result.get("status")

        if status == "failed":
            final_status = "failed"

        elif status == "awaiting_approval" or (
            status in {"completed", "needs_review"}
            and not result.get("next_nodes")
        ):
            final_status = "completed"

        else:
            final_status = "needs_reconciliation"

        with SessionLocal() as db:

            record = db.get(BackgroundTask, task_id)

            record.status = final_status
            record.result = result

            db.commit()

        return final_status

    except Exception as exc:

        logger.error(
            "Task execution interrupted: %s",
            type(exc).__name__,
        )

        with SessionLocal() as db:

            record = db.get(BackgroundTask, task_id)

            record.status = "needs_reconciliation"
            record.error = "Workflow outcome requires verification."

            db.commit()

        return "needs_reconciliation"


def run_worker():

    consumer = f"worker-{os.getpid()}-{uuid4().hex[:8]}"

    client = create_redis_client()
    queue = TaskQueue(client)

    failures = 0
    recovery_cursor = "0-0"
    last_recovery = float("-inf")

    print("OpsPilot background worker started.", flush=True)

    try:

        while True:

            try:

                queue.initialize()

                recovery_cursor, recovered = queue.reclaim_pending(
                    consumer,
                    start_id=recovery_cursor,
                )

                messages = recovered + queue.receive(consumer)

                for message_id, task in messages:

                    status = process_task(str(task.task_id))

                    if status not in {"busy", "running"}:
                        queue.acknowledge(message_id)

                failures = 0

            except RedisError:

                failures += 1

                logger.warning(
                    "Redis temporarily unavailable."
                )

            for task_id in list_queued_tasks():

                process_task(task_id)

            now = time.monotonic()

            if now - last_recovery >= 60:

                recovered = recover_stale_tasks()

                if recovered:
                    logger.info(
                        "Recovery scan processed %s tasks.",
                        len(recovered),
                    )

                last_recovery = now

            time.sleep(calculate_backoff(failures))

    except KeyboardInterrupt:

        print("Background worker stopped.")

    finally:

        client.close()


if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)

    run_worker()
