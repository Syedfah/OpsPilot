import json
import secrets

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

import pytest

from sqlalchemy import delete, select

from app.database.connection import SessionLocal

from app.models.approval import ApprovalRequest
from app.models.approval_audit import ApprovalAuditEvent

from app.schemas.approval import ApprovalDecision

from app.security.reviewer_auth import hash_token

from app.persistence.approval_runtime import (
    persistent_approval_supervisor,
)

from app.services.approval_service import (
    ApprovalConflictError,
)

from app.services.authenticated_approval_service import (
    submit_authenticated_decision,
)

from app.services.approval_workflow_service import (
    start_approval_workflow,
    get_approval_workflow_state,
    resume_approval_workflow,
)

from app.workflows.approval_interrupt import (
    human_approval_node,
)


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


def test_persistent_concurrent_approval_resume(monkeypatch):

    thread_id = None

    entered = Event()
    release = Event()

    token = secrets.token_urlsafe(32)

    registry = {
        "concurrency-test-reviewer": {
            "role": "finance_manager",
            "token_hash": hash_token(token),
        }
    }

    monkeypatch.setenv(
        "OPSPILOT_REVIEWERS_JSON",
        json.dumps(registry),
    )

    def controlled_approval(state):

        entered.set()

        if not release.wait(timeout=30):

            raise TimeoutError(
                "Approval integration test timed out."
            )

        return human_approval_node(state)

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
        ):

            started = start_approval_workflow(
                document_id=11,
                policy_document_id=8,
                execution_mode="sequential",
            )

            thread_id = started["thread_id"]

            assert started["status"] == "awaiting_approval", started
            assert started["approval_status"] == "pending"
            assert started["interrupts"]
            assert started["payment_authorized"] is False

            recovered = get_approval_workflow_state(
                thread_id
            )

            assert recovered["approval_id"] == started["approval_id"]

            with SessionLocal() as db:

                decision = submit_authenticated_decision(
                    db=db,
                    workflow_id=thread_id,
                    token=token,
                    decision=ApprovalDecision(
                        decision="approved",
                        comments="Concurrency integration test.",
                    ),
                )

            assert decision.status == "approved"

            with patch(
                "app.workflows.approval_supervisor.human_approval_node",
                controlled_approval,
            ):

                with ThreadPoolExecutor(max_workers=2) as executor:

                    first = executor.submit(
                        resume_approval_workflow,
                        thread_id,
                    )

                    try:

                        assert entered.wait(timeout=20)

                        second = executor.submit(
                            resume_approval_workflow,
                            thread_id,
                        )

                        with pytest.raises(
                            ApprovalConflictError,
                            match="already being resumed",
                        ):

                            second.result(timeout=15)

                    finally:

                        release.set()

                    completed = first.result(timeout=30)

            assert completed["status"] == "completed", completed

            assert completed["approval_status"] == "approved"

            assert completed["payment_authorized"] is False

            assert not completed["interrupts"]
            assert not completed["next_nodes"]

            assert completed["completed_steps"].count(
                "human_approval"
            ) == 1

            assert completed["completed_steps"].count(
                "report_aggregation"
            ) == 1

            persisted = get_approval_workflow_state(
                thread_id
            )

            repeated = resume_approval_workflow(
                thread_id
            )

            assert persisted == completed
            assert repeated == completed

            with SessionLocal() as db:

                events = db.scalars(
                    select(ApprovalAuditEvent)
                    .where(
                        ApprovalAuditEvent.workflow_id
                        == thread_id
                    )
                    .order_by(
                        ApprovalAuditEvent.event_id
                    )
                ).all()

                assert [
                    event.event_type
                    for event in events
                ] == [
                    "approval_requested",
                    "approval_approved",
                ]

                assert events[-1].actor_id == (
                    "concurrency-test-reviewer"
                )

    finally:

        release.set()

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

                db.commit()
