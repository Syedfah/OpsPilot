import json
import secrets

from uuid import uuid4
from fakeredis import FakeRedis
from app.models.background_task import BackgroundTask
from app.workers.workflow_worker import process_task

from unittest.mock import patch

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import delete

from app.main import app
from app.database.connection import SessionLocal

from app.models.approval import ApprovalRequest
from app.models.approval_audit import ApprovalAuditEvent

from app.security.reviewer_auth import hash_token

from app.persistence.approval_runtime import (
    persistent_approval_supervisor,
)


BASE = "/api/v1/workflows/approval"


def mock_document(state):

    return {
        "document_text": "Integration test invoice",
        "status": "processing",
        "current_step": "document_processing",
        "completed_steps": ["document_processing"],
    }


def mock_extraction(state):

    return {
        "extraction_id": 8,
        "extracted_data": {
            "invoice_amount": 125000,
            "currency": "INR",
        },
        "status": "processing",
        "current_step": "invoice_extraction",
        "completed_steps": ["invoice_extraction"],
    }


def mock_validation(state):

    return {
        "validation_result": {
            "status": "valid",
            "errors": [],
            "warnings": [],
        },
        "status": "processing",
        "current_step": "invoice_validation",
        "completed_steps": ["invoice_validation"],
    }


def mock_policy(state):

    return {
        "policy_result": {
            "status": "answered",
            "answer": "Finance manager approval required.",
        },
        "status": "processing",
        "current_step": "policy_analysis",
        "completed_steps": ["policy_analysis"],
    }


@pytest.fixture
def reviewer_headers(monkeypatch):

    registry = {}
    headers = {}

    for role in (
        "procurement_manager",
        "finance_manager",
        "finance_director",
    ):

        token = secrets.token_urlsafe(32)

        registry[f"integration-{role}"] = {
            "role": role,
            "token_hash": hash_token(token),
        }

        headers[role] = {
            "Authorization": f"Bearer {token}"
        }

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps(registry),
    )

    return headers


@pytest.mark.parametrize(
    "decision,execution_mode,expected_status",
    [
        ("approved", "sequential", "completed"),
        ("rejected", "parallel", "needs_review"),
    ],
)
def test_authenticated_approval_lifecycle(
    reviewer_headers,
    decision,
    execution_mode,
    expected_status,
):

    task_id = str(uuid4())
    thread_id = f"approval-{task_id}"
    redis_client = FakeRedis(decode_responses=True)

    director = reviewer_headers["finance_director"]
    manager = reviewer_headers["finance_manager"]
    procurement = reviewer_headers["procurement_manager"]

    try:

        with (
            patch(
                "app.workflows.native_document.document_agent",
                mock_document,
            ),
            patch(
                "app.workflows.native_document.extraction_agent",
                mock_extraction,
            ),
            patch(
                "app.workflows.isolated_subgraphs.validation_agent",
                mock_validation,
            ),
            patch(
                "app.workflows.isolated_subgraphs.policy_agent",
                mock_policy,
            ),
            patch(
                "app.api.background_tasks.create_redis_client",
                return_value=redis_client,
            ),
            TestClient(app) as client,
        ):

            # 1. Start authenticated background workflow

            payload = {
                "document_id": 11,
                "policy_document_id": 8,
                "execution_mode": execution_mode,
            }

            response = client.post(
                "/api/v1/tasks/approval",
                headers={
                    **director,
                    "Idempotency-Key": task_id,
                },
                json=payload,
            )

            assert response.status_code == 202
            submitted = response.json()

            assert submitted["task_id"] == task_id
            assert submitted["workflow_id"] == thread_id
            assert submitted["status"] == "queued"

            # Verify repeated submission with the same key.

            response = client.post(
                "/api/v1/tasks/approval",
                headers={
                    **director,
                    "Idempotency-Key": task_id,
                },
                json=payload,
            )

            assert response.status_code == 202
            assert response.json()["task_id"] == task_id

            # Verify different key cannot duplicate this document.

            response = client.post(
                "/api/v1/tasks/approval",
                headers={
                    **director,
                    "Idempotency-Key": str(uuid4()),
                },
                json=payload,
            )

            assert response.status_code == 409

            # Execute the actual worker without a live Redis worker.

            assert process_task(task_id) == "completed"

            response = client.get(
                f"/api/v1/tasks/{task_id}",
                headers=director,
            )

            assert response.status_code == 200
            assert response.json()["status"] == "completed"
            assert response.json()["attempts"] == 1

            response = client.get(
                f"{BASE}/{thread_id}",
                headers=manager,
            )

            assert response.status_code == 200
            started = response.json()

            assert started["status"] == "awaiting_approval"
            assert started["approval_status"] == "pending"
            assert started["payment_authorized"] is False
            assert started["advisory_only"] is True
            assert started["interrupts"]

            url = f"{BASE}/{thread_id}"

            # 2. Retrieve persisted workflow

            response = client.get(
                url,
                headers=manager,
            )

            assert response.status_code == 200
            assert response.json() == started

            # 3. Retrieve approval request

            response = client.get(
                f"{url}/request",
                headers=manager,
            )

            assert response.status_code == 200

            approval = response.json()

            assert approval["status"] == "pending"
            assert approval["required_role"] == "finance_manager"
            assert approval["payment_authorized"] is False

            # 4. Verify cross-role access denial

            for unauthorized in (director, procurement):

                for suffix in ("", "/request", "/audit"):

                    response = client.get(
                        url + suffix,
                        headers=unauthorized,
                    )

                    assert response.status_code == 404

                response = client.post(
                    f"{url}/decision",
                    headers=unauthorized,
                    json={
                        "decision": "approved",
                        "comments": "Unauthorized attempt.",
                    },
                )

                assert response.status_code == 404

                response = client.post(
                    f"{url}/resume",
                    headers=unauthorized,
                )

                assert response.status_code == 404

            # 5. Block premature resume

            response = client.post(
                f"{url}/resume",
                headers=manager,
            )

            assert response.status_code == 409

            # 6. Verify initial audit history

            response = client.get(
                f"{url}/audit",
                headers=manager,
            )

            assert response.status_code == 200

            assert [
                event["event_type"]
                for event in response.json()
            ] == ["approval_requested"]

            # 7. Reject blank comments

            response = client.post(
                f"{url}/decision",
                headers=manager,
                json={
                    "decision": decision,
                    "comments": "   ",
                },
            )

            assert response.status_code == 422

            # 8. Record authorized decision

            response = client.post(
                f"{url}/decision",
                headers=manager,
                json={
                    "decision": decision,
                    "comments": "Integration test decision.",
                },
            )

            assert response.status_code == 200, response.text

            recorded = response.json()

            assert recorded["status"] == decision
            assert recorded["reviewer_id"] == (
                "integration-finance_manager"
            )

            assert recorded["payment_authorized"] is False

            # 9. Prevent duplicate decisions

            response = client.post(
                f"{url}/decision",
                headers=manager,
                json={
                    "decision": decision,
                    "comments": "Duplicate decision.",
                },
            )

            assert response.status_code == 409

            # 10. Resume actual LangGraph workflow

            response = client.post(
                f"{url}/resume",
                headers=manager,
            )

            assert response.status_code == 200, response.text

            completed = response.json()

            assert completed["status"] == expected_status
            assert completed["approval_status"] == decision
            assert completed["payment_authorized"] is False
            assert completed["advisory_only"] is True
            assert completed["final_report"]

            assert not completed["interrupts"]
            assert not completed["next_nodes"]

            assert completed["completed_steps"].count(
                "human_approval"
            ) == 1

            assert completed["completed_steps"].count(
                "report_aggregation"
            ) == 1

            # 11. Verify repeated resume

            response = client.post(
                f"{url}/resume",
                headers=manager,
            )

            assert response.status_code == 200
            assert response.json() == completed

            # 12. Verify final persisted state

            response = client.get(
                url,
                headers=manager,
            )

            assert response.status_code == 200
            assert response.json() == completed

            # 13. Verify complete audit history

            response = client.get(
                f"{url}/audit",
                headers=manager,
            )

            assert response.status_code == 200

            events = response.json()

            assert [
                event["event_type"]
                for event in events
            ] == [
                "approval_requested",
                f"approval_{decision}",
            ]

            assert events[-1]["actor_id"] == (
                "integration-finance_manager"
            )

            assert events[-1]["new_status"] == decision

    finally:

        if thread_id is not None:

            with persistent_approval_supervisor() as (
                graph, saver, store
            ):

                saver.delete_thread(thread_id)

            with SessionLocal() as db:

                db.execute(
                    delete(ApprovalAuditEvent).where(
                        ApprovalAuditEvent.workflow_id
                        == thread_id
                    )
                )

                db.execute(
                    delete(ApprovalRequest).where(
                        ApprovalRequest.workflow_id
                        == thread_id
                    )
                )

                db.execute(
                    delete(BackgroundTask).where(
                        BackgroundTask.task_id == task_id,
                        BackgroundTask.requested_by
                        == "integration-finance_director",
                    )
                )

                db.commit()


def test_direct_approval_submission_disabled(reviewer_headers):

    with TestClient(app) as client:

        response = client.post(
            f"{BASE}/start",
            headers=reviewer_headers["finance_director"],
            json={
                "document_id": 11,
                "policy_document_id": 8,
                "execution_mode": "parallel",
            },
        )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Use the background approval task endpoint."
        )
