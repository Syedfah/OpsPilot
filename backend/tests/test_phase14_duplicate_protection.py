from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.database.connection import SessionLocal
from app.models.background_task import BackgroundTask
from app.infrastructure.task_schema import WorkflowTask
from app.services.background_task_service import create_background_task
from app.services.approval_service import ApprovalConflictError


@pytest.fixture
def task_factory():
    ids = []
    document_id = 1000000000 + uuid4().int % 900000000

    def make(doc_id=None):
        task = WorkflowTask(
            task_id=uuid4(),
            document_id=doc_id or document_id,
            policy_document_id=1,
            execution_mode="parallel",
            requested_by="phase14-duplicate-test",
        )

        ids.append(str(task.task_id))
        return task

    yield make

    with SessionLocal() as db:
        db.execute(
            delete(BackgroundTask).where(
                BackgroundTask.task_id.in_(ids),
                BackgroundTask.requested_by
                == "phase14-duplicate-test",
            )
        )
        db.commit()


def test_same_key_returns_existing_task(task_factory):
    task = task_factory()

    first = create_background_task(task)
    second = create_background_task(task)

    assert first.task_id == second.task_id
    assert first.workflow_id == second.workflow_id


def test_different_key_same_document_blocked(task_factory):
    first = task_factory()
    second = task_factory()

    create_background_task(first)

    with pytest.raises(ApprovalConflictError):
        create_background_task(second)


def test_different_documents_allowed(task_factory):
    first = task_factory()
    second = task_factory(first.document_id + 1)

    a = create_background_task(first)
    b = create_background_task(second)

    assert a.task_id != b.task_id


@pytest.mark.parametrize(
    "status",
    ["running", "needs_reconciliation"],
)
def test_unresolved_task_blocks_submission(
    task_factory, status
):
    first = task_factory()
    second = task_factory()

    create_background_task(first)

    with SessionLocal() as db:
        record = db.get(
            BackgroundTask, str(first.task_id)
        )
        record.status = status
        db.commit()

    with pytest.raises(ApprovalConflictError):
        create_background_task(second)


def test_concurrent_submissions(task_factory):
    tasks = [task_factory(), task_factory()]
    barrier = Barrier(2)

    def submit(task):
        barrier.wait(timeout=15)

        try:
            create_background_task(task)
            return "accepted"
        except ApprovalConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(submit, tasks))

    assert sorted(results) == ["accepted", "conflict"]


def test_failed_task_allows_retry(task_factory):
    first = task_factory()
    second = task_factory()

    create_background_task(first)

    with SessionLocal() as db:
        record = db.get(
            BackgroundTask, str(first.task_id)
        )
        record.status = "failed"
        db.commit()

    result = create_background_task(second)

    assert str(result.task_id) == str(second.task_id)
