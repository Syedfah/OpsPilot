from datetime import datetime, timedelta, timezone
from threading import Event
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest

from sqlalchemy import delete
from fakeredis import FakeRedis

from app.database.connection import SessionLocal
from app.models.background_task import BackgroundTask

from app.infrastructure.task_schema import WorkflowTask
from app.infrastructure.task_queue import TaskQueue

from app.services.background_task_service import (
    create_background_task,
    get_background_task,
)

from app.services.task_recovery_service import (
    calculate_backoff,
    recover_interrupted_task,
    recover_stale_tasks,
    list_dead_letter_tasks,
)

from app.workers.workflow_worker import process_task


@pytest.fixture
def task():

    task = WorkflowTask(
        document_id=11,
        policy_document_id=8,
        requested_by="recovery-test-director",
    )

    create_background_task(task)

    yield task

    with SessionLocal() as db:

        db.execute(
            delete(BackgroundTask).where(
                BackgroundTask.task_id == str(task.task_id)
            )
        )

        db.commit()


@pytest.mark.parametrize(
    "attempt, expected",
    [
        (0, 1),
        (1, 2),
        (2, 4),
        (3, 8),
        (4, 16),
        (5, 30),
        (100, 30),
    ],
)
def test_exponential_backoff(attempt, expected):

    assert calculate_backoff(attempt) == expected


def test_invalid_backoff():

    with pytest.raises(ValueError):
        calculate_backoff(-1)


def test_pending_message_recovery(task):

    client = FakeRedis(decode_responses=True)

    try:

        queue = TaskQueue(client)
        queue.initialize()

        message_id = queue.enqueue(task)

        queue.receive("worker-original")

        assert queue.pending_count() == 1

        # Ensure the message meets the minimum idle time.
        import time
        time.sleep(0.02)

        cursor, recovered = queue.reclaim_pending(
            "worker-recovery",
            min_idle_ms=1,
        )

        assert len(recovered) == 1
        assert recovered[0][0] == message_id
        assert recovered[0][1] == task

        assert queue.acknowledge(message_id)
        assert queue.pending_count() == 0

    finally:

        client.close()


def test_interrupted_task_recovery(task):

    task_id = str(task.task_id)

    with SessionLocal() as db:

        record = db.get(BackgroundTask, task_id)
        record.status = "running"
        record.attempts = 1
        db.commit()

    assert recover_interrupted_task(task_id) == (
        "needs_reconciliation"
    )

    result = get_background_task(
        task_id,
        task.requested_by,
    )

    assert result.attempts == 1
    assert result.error is not None


def test_stale_task_recovery(task):

    task_id = str(task.task_id)

    with SessionLocal() as db:

        record = db.get(BackgroundTask, task_id)
        record.status = "running"

        record.updated_at = (
            datetime.now(timezone.utc)
            - timedelta(minutes=10)
        )

        db.commit()

    # Restrict this test to its own task so it cannot
    # reconcile unrelated application records.
    with patch(
        "app.services.task_recovery_service.SessionLocal"
    ) as session_factory:

        session = session_factory.return_value.__enter__.return_value

        session.scalars.return_value.all.return_value = [
            task_id
        ]

        with patch(
            "app.services.task_recovery_service.recover_interrupted_task",
            return_value="needs_reconciliation",
        ) as recovery:

            result = recover_stale_tasks()

            assert result[task_id] == "needs_reconciliation"

            recovery.assert_called_once_with(task_id)


def test_queued_task_not_reconciled(task):

    assert recover_interrupted_task(
        str(task.task_id)
    ) == "queued"


def test_dead_letter_storage(task):

    task_id = str(task.task_id)

    with SessionLocal() as db:

        record = db.get(BackgroundTask, task_id)
        record.status = "failed"
        record.error = "Controlled test failure"
        db.commit()

    records = list_dead_letter_tasks(limit=1000)

    assert any(
        item["task_id"] == task_id
        and item["status"] == "failed"
        for item in records
    )


def test_concurrent_worker_protection(task):

    task_id = str(task.task_id)

    entered = Event()
    release = Event()

    def controlled_workflow(**kwargs):

        entered.set()

        if not release.wait(timeout=20):
            raise TimeoutError("Test worker timeout")

        return {
            "status": "awaiting_approval",
            "thread_id": kwargs["thread_id"],
            "payment_authorized": False,
        }

    with (
        patch(
            "app.workers.workflow_worker.get_approval_workflow_state",
            side_effect=LookupError,
        ),
        patch(
            "app.workers.workflow_worker.start_approval_workflow",
            side_effect=controlled_workflow,
        ) as workflow,
        ThreadPoolExecutor(max_workers=2) as executor,
    ):

        first = executor.submit(process_task, task_id)

        try:

            assert entered.wait(timeout=20)

            second = executor.submit(process_task, task_id)

            assert second.result(timeout=20) == "busy"

            assert recover_interrupted_task(task_id) == "busy"

        finally:

            release.set()

        assert first.result(timeout=20) == "completed"

        workflow.assert_called_once()

    result = get_background_task(
        task_id,
        task.requested_by,
    )

    assert result.attempts == 1


def test_reconciliation_prevents_automatic_restart(task):

    task_id = str(task.task_id)

    with SessionLocal() as db:

        record = db.get(BackgroundTask, task_id)
        record.status = "needs_reconciliation"
        db.commit()

    with patch(
        "app.workers.workflow_worker.start_approval_workflow"
    ) as workflow:

        assert process_task(task_id) == "needs_reconciliation"

        workflow.assert_not_called()
