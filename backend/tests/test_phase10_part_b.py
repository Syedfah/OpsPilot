import json
import secrets

from uuid import uuid4
from unittest.mock import patch

import pytest

from sqlalchemy import delete
from fastapi.testclient import TestClient
from fakeredis import FakeRedis

from app.main import app
from app.database.connection import SessionLocal
from app.models.background_task import BackgroundTask

from app.infrastructure.task_schema import WorkflowTask

from app.security.reviewer_auth import hash_token

from app.services.approval_service import ApprovalConflictError

from app.services.background_task_service import (
    create_background_task,
    get_background_task,
)

from app.workers.workflow_worker import process_task


@pytest.fixture
def task():

    task = WorkflowTask(
        document_id=11,
        policy_document_id=8,
        requested_by="test-director",
    )

    yield task

    with SessionLocal() as db:

        db.execute(
            delete(BackgroundTask).where(
                BackgroundTask.task_id == str(task.task_id)
            )
        )

        db.commit()


@pytest.fixture
def headers(monkeypatch):

    token = secrets.token_urlsafe(32)

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps({
            "test-director": {
                "role": "finance_director",
                "token_hash": hash_token(token),
            }
        }),
    )

    return {"Authorization": f"Bearer {token}"}


def test_durable_task_creation(task):

    result = create_background_task(task)

    assert result.status == "queued"
    assert result.attempts == 0

    assert result.workflow_id == f"approval-{task.task_id}"


def test_idempotent_submission(task):

    first = create_background_task(task)
    second = create_background_task(task)

    assert first == second


def test_conflicting_submission(task):

    create_background_task(task)

    changed = task.model_copy(
        update={"document_id": 999}
    )

    with pytest.raises(ApprovalConflictError):

        create_background_task(changed)


def test_task_ownership(task):

    create_background_task(task)

    with pytest.raises(LookupError):

        get_background_task(
            str(task.task_id),
            "different-director",
        )


def test_background_execution(task):

    record = create_background_task(task)

    with (
        patch(
            "app.workers.workflow_worker.get_approval_workflow_state",
            side_effect=LookupError,
        ),
        patch(
            "app.workers.workflow_worker.start_approval_workflow",
            return_value={
                "status": "awaiting_approval",
                "thread_id": record.workflow_id,
                "payment_authorized": False,
            },
        ) as workflow,
    ):

        assert process_task(str(task.task_id)) == "completed"

        assert process_task(str(task.task_id)) == "completed"

        workflow.assert_called_once()

        assert workflow.call_args.kwargs["thread_id"] == (
            record.workflow_id
        )

    result = get_background_task(
        str(task.task_id),
        task.requested_by,
    )

    assert result.attempts == 1
    assert result.status == "completed"


def test_existing_checkpoint_reused(task):

    record = create_background_task(task)

    with (
        patch(
            "app.workers.workflow_worker.get_approval_workflow_state",
            return_value={
                "status": "awaiting_approval",
                "thread_id": record.workflow_id,
            },
        ),
        patch(
            "app.workers.workflow_worker.start_approval_workflow"
        ) as workflow,
    ):

        assert process_task(str(task.task_id)) == "completed"

        workflow.assert_not_called()


def test_execution_failure_requires_reconciliation(task):

    create_background_task(task)

    with (
        patch(
            "app.workers.workflow_worker.get_approval_workflow_state",
            side_effect=LookupError,
        ),
        patch(
            "app.workers.workflow_worker.start_approval_workflow",
            side_effect=RuntimeError("Sensitive failure"),
        ),
    ):

        assert process_task(str(task.task_id)) == (
            "needs_reconciliation"
        )

    result = get_background_task(
        str(task.task_id),
        task.requested_by,
    )

    assert result.status == "needs_reconciliation"
    assert "Sensitive failure" not in result.error


def test_missing_task():

    assert process_task(str(uuid4())) == "missing"


def test_background_api_authentication():

    with TestClient(app) as client:

        response = client.post(
            "/api/v1/tasks/approval",
            headers={"Idempotency-Key": str(uuid4())},
            json={
                "document_id": 11,
                "policy_document_id": 8,
            },
        )

        assert response.status_code == 401


def test_background_api_submission(task, headers):

    redis_client = FakeRedis(decode_responses=True)

    request_headers = {
        **headers,
        "Idempotency-Key": str(task.task_id),
    }

    with (
        patch(
            "app.api.background_tasks.create_redis_client",
            return_value=redis_client,
        ),
        TestClient(app) as client,
    ):

        response = client.post(
            "/api/v1/tasks/approval",
            headers=request_headers,
            json={
                "document_id": 11,
                "policy_document_id": 8,
            },
        )

        assert response.status_code == 202, response.text

        result = response.json()

        assert result["status"] == "queued"
        assert result["payment_authorized"] is False

        response = client.get(
            f"/api/v1/tasks/{task.task_id}",
            headers=headers,
        )

        assert response.status_code == 200
        assert response.json()["task_id"] == str(task.task_id)


def test_background_api_redis_unavailable(task, headers):

    from redis.exceptions import ConnectionError

    redis_client = FakeRedis(decode_responses=True)

    with (
        patch(
            "app.api.background_tasks.create_redis_client",
            return_value=redis_client,
        ),
        patch(
            "app.infrastructure.task_queue.TaskQueue.initialize",
            side_effect=ConnectionError("Unavailable"),
        ),
        TestClient(app) as client,
    ):

        response = client.post(
            "/api/v1/tasks/approval",
            headers={
                **headers,
                "Idempotency-Key": str(task.task_id),
            },
            json={
                "document_id": 11,
                "policy_document_id": 8,
            },
        )

        assert response.status_code == 202

        result = get_background_task(
            str(task.task_id),
            task.requested_by,
        )

        assert result.status == "queued"
