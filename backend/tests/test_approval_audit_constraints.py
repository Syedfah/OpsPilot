from uuid import uuid4

import pytest

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.models.approval import ApprovalRequest
from app.models.approval_audit import ApprovalAuditEvent
from app.schemas.approval import ApprovalDecision

from app.services.approval_service import (
    create_approval_request,
    record_approval_decision,
)

from app.services.approval_audit_service import (
    get_approval_audit_history,
)


@pytest.fixture
def workflow_id():

    identifier = f"audit-db-test-{uuid4()}"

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


@pytest.mark.parametrize(
    "existing_status, attempted_event, expected_constraint",
    [
        (
            "pending",
            "approval_requested",
            "uq_approval_audit_request",
        ),
        (
            "approved",
            "approval_approved",
            "uq_approval_audit_terminal_decision",
        ),
        (
            "approved",
            "approval_rejected",
            "uq_approval_audit_terminal_decision",
        ),
        (
            "rejected",
            "approval_approved",
            "uq_approval_audit_terminal_decision",
        ),
        (
            "rejected",
            "approval_rejected",
            "uq_approval_audit_terminal_decision",
        ),
    ],
)
def test_database_rejects_duplicate_audit(
    workflow_id,
    existing_status,
    attempted_event,
    expected_constraint,
):

    with SessionLocal() as db:

        approval = create_approval_request(
            db=db,
            workflow_id=workflow_id,
            document_id=11,
            extraction_id=8,
        )

        if existing_status != "pending":

            record_approval_decision(
                db=db,
                workflow_id=workflow_id,
                reviewer_id="database-test-reviewer",
                reviewer_role="finance_manager",
                decision=ApprovalDecision(
                    decision=existing_status,
                    comments="Database uniqueness test",
                ),
            )

        transitions = {
            "approval_requested": (None, "pending"),
            "approval_approved": ("pending", "approved"),
            "approval_rejected": ("pending", "rejected"),
        }

        previous_status, new_status = transitions[
            attempted_event
        ]

        event = ApprovalAuditEvent(
            approval_id=approval.approval_id,
            workflow_id=workflow_id,
            event_type=attempted_event,
            previous_status=previous_status,
            new_status=new_status,
            actor_id="database-test",
            actor_role=(
                "system"
                if attempted_event == "approval_requested"
                else "finance_manager"
            ),
            details={
                "test": True,
                "payment_authorized": False,
            },
        )

        db.add(event)

        with pytest.raises(IntegrityError) as error:

            db.flush()

        original = error.value.orig

        assert original.sqlstate == "23505"

        assert (
            original.diag.constraint_name
            == expected_constraint
        )

        db.rollback()

        events = get_approval_audit_history(
            db,
            workflow_id,
        )

        expected_count = (
            1 if existing_status == "pending" else 2
        )

        assert len(events) == expected_count

        print(
            f"DATABASE BLOCKED: "
            f"{existing_status} -> {attempted_event}"
        )

        print("CORRECT UNIQUE INDEX VERIFIED")
        print("EXISTING AUDIT HISTORY PRESERVED")
