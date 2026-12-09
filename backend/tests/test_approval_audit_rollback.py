from uuid import uuid4
from unittest.mock import patch

import pytest

from sqlalchemy import delete

from app.database.connection import SessionLocal
from app.models.approval import ApprovalRequest
from app.models.approval_audit import ApprovalAuditEvent
from app.schemas.approval import ApprovalDecision

from app.services.approval_service import (
    create_approval_request,
    get_approval_request,
    record_approval_decision,
)

from app.services.approval_audit_service import (
    get_approval_audit_history,
    record_approval_audit_event,
)


@pytest.fixture
def workflow_id():

    identifier = f"audit-rollback-test-{uuid4()}"

    yield identifier

    with SessionLocal() as db:

        db.execute(
            delete(ApprovalAuditEvent).where(
                ApprovalAuditEvent.workflow_id == identifier
            )
        )

        db.execute(
            delete(ApprovalRequest).where(
                ApprovalRequest.workflow_id == identifier
            )
        )

        db.commit()


def failing_audit(*args, **kwargs):

    record_approval_audit_event(*args, **kwargs)

    raise RuntimeError("Simulated audit failure")


def test_request_rollback_on_audit_failure(workflow_id):

    with SessionLocal() as db:

        with patch(
            "app.services.approval_service.record_approval_audit_event",
            side_effect=failing_audit,
        ):

            with pytest.raises(
                RuntimeError,
                match="Simulated audit failure",
            ):

                create_approval_request(
                    db=db,
                    workflow_id=workflow_id,
                    document_id=11,
                    extraction_id=8,
                )

    with SessionLocal() as db:

        with pytest.raises(LookupError):

            get_approval_request(db, workflow_id)

        assert get_approval_audit_history(
            db, workflow_id
        ) == []

        print("REQUEST AND AUDIT ROLLBACK: PASS")

        result = create_approval_request(
            db=db,
            workflow_id=workflow_id,
            document_id=11,
            extraction_id=8,
        )

        assert result.status == "pending"

        assert len(
            get_approval_audit_history(db, workflow_id)
        ) == 1

        print("REQUEST RETRY AFTER FAILURE: PASS")


@pytest.mark.parametrize(
    "decision_value",
    ["approved", "rejected"],
)
def test_decision_rollback_on_audit_failure(
    workflow_id,
    decision_value,
):

    with SessionLocal() as db:

        create_approval_request(
            db=db,
            workflow_id=workflow_id,
            document_id=11,
            extraction_id=8,
        )

        with patch(
            "app.services.approval_service.record_approval_audit_event",
            side_effect=failing_audit,
        ):

            with pytest.raises(
                RuntimeError,
                match="Simulated audit failure",
            ):

                record_approval_decision(
                    db=db,
                    workflow_id=workflow_id,
                    reviewer_id="rollback-test-reviewer",
                    reviewer_role="finance_manager",
                    decision=ApprovalDecision(
                        decision=decision_value,
                        comments="Simulated failure test",
                    ),
                )

    with SessionLocal() as db:

        recovered = get_approval_request(
            db, workflow_id
        )

        assert recovered.status == "pending"
        assert recovered.reviewer_id is None
        assert recovered.reviewer_role is None
        assert recovered.decided_at is None
        assert recovered.comments is None

        events = get_approval_audit_history(
            db, workflow_id
        )

        assert len(events) == 1
        assert events[0].event_type == "approval_requested"

        print("DECISION ROLLBACK: PASS")
        print("AUDIT HISTORY PRESERVED: PASS")

        result = record_approval_decision(
            db=db,
            workflow_id=workflow_id,
            reviewer_id="rollback-test-reviewer",
            reviewer_role="finance_manager",
            decision=ApprovalDecision(
                decision=decision_value,
                comments="Successful retry",
            ),
        )

        assert result.status == decision_value
        assert result.payment_authorized is False

        events = get_approval_audit_history(
            db, workflow_id
        )

        assert len(events) == 2

        assert events[1].event_type == (
            f"approval_{decision_value}"
        )

        print("DECISION RETRY AFTER FAILURE: PASS")
