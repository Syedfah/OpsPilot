from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.database.connection import SessionLocal
from app.models.approval import ApprovalRequest
from app.models.approval_audit import ApprovalAuditEvent
from app.schemas.approval import ApprovalDecision

from app.services.approval_service import (
    create_approval_request,
    get_approval_request,
    record_approval_decision,
    ApprovalConflictError,
)

from app.services.approval_audit_service import (
    get_approval_audit_history,
)


@pytest.fixture
def approval_pair():
    workflow_ids = [
        f"phase14-cross-workflow-{uuid4()}",
        f"phase14-cross-workflow-{uuid4()}",
    ]

    document_id = 11
    extraction_id = 8

    try:
        with SessionLocal() as db:
            existing = db.scalar(
                select(ApprovalRequest.approval_id)
                .where(
                    ApprovalRequest.document_id == document_id,
                    ApprovalRequest.status == "approved",
                )
                .limit(1)
            )

            assert existing is None, (
                "Test document already has an approved request."
            )

            for workflow_id in workflow_ids:
                approval = create_approval_request(
                    db=db,
                    workflow_id=workflow_id,
                    document_id=document_id,
                    extraction_id=extraction_id,
                )

                assert approval.status == "pending"
                assert approval.required_role == "finance_manager"

        yield workflow_ids

    finally:
        with SessionLocal() as db:
            db.execute(
                delete(ApprovalAuditEvent).where(
                    ApprovalAuditEvent.workflow_id.in_(
                        workflow_ids
                    )
                )
            )

            db.execute(
                delete(ApprovalRequest).where(
                    ApprovalRequest.workflow_id.in_(
                        workflow_ids
                    )
                )
            )

            db.commit()


def decide(workflow_id, status="approved"):
    with SessionLocal() as db:
        return record_approval_decision(
            db=db,
            workflow_id=workflow_id,
            reviewer_id="phase14-test-reviewer",
            reviewer_role="finance_manager",
            decision=ApprovalDecision(
                decision=status,
                comments="Synthetic duplicate protection test",
            ),
        )


def test_sequential_cross_workflow_approval(approval_pair):
    first, second = approval_pair

    result = decide(first)

    assert result.status == "approved"
    assert result.payment_authorized is False

    with pytest.raises(
        ApprovalConflictError,
        match="Another approval",
    ):
        decide(second)

    with SessionLocal() as db:
        blocked = get_approval_request(db, second)

        assert blocked.status == "pending"
        assert blocked.reviewer_id is None
        assert blocked.decided_at is None


def test_concurrent_cross_workflow_approval(approval_pair):
    barrier = Barrier(2, timeout=15)

    def submit(workflow_id):
        barrier.wait()

        try:
            result = decide(workflow_id)

            assert result.payment_authorized is False

            return "approved"

        except ApprovalConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(submit, workflow_id)
            for workflow_id in approval_pair
        ]

        results = [
            future.result(timeout=30)
            for future in futures
        ]

    assert sorted(results) == ["approved", "conflict"]

    with SessionLocal() as db:
        statuses = [
            get_approval_request(db, workflow_id).status
            for workflow_id in approval_pair
        ]

        assert sorted(statuses) == ["approved", "pending"]


def test_duplicate_pending_rejection_allowed(approval_pair):
    first, second = approval_pair

    assert decide(first).status == "approved"

    rejected = decide(second, "rejected")

    assert rejected.status == "rejected"
    assert rejected.payment_authorized is False

    with SessionLocal() as db:
        assert get_approval_request(db, first).status == "approved"
        assert get_approval_request(db, second).status == "rejected"


def test_blocked_approval_preserves_audit(approval_pair):
    first, second = approval_pair

    decide(first)

    with pytest.raises(ApprovalConflictError):
        decide(second)

    with SessionLocal() as db:
        first_events = get_approval_audit_history(
            db, first
        )

        second_events = get_approval_audit_history(
            db, second
        )

        assert [
            event.event_type for event in first_events
        ] == [
            "approval_requested",
            "approval_approved",
        ]

        assert [
            event.event_type for event in second_events
        ] == [
            "approval_requested",
        ]

        assert first_events[-1].details[
            "payment_authorized"
        ] is False

    decide(second, "rejected")

    with SessionLocal() as db:
        events = get_approval_audit_history(db, second)

        assert [
            event.event_type for event in events
        ] == [
            "approval_requested",
            "approval_rejected",
        ]
