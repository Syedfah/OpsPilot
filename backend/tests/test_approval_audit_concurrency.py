from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import delete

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


def test_concurrent_approval_audit():

    workflow_id = f"audit-concurrency-test-{uuid4()}"

    barrier = Barrier(2, timeout=15)

    def submit_decision(reviewer_id, decision_value):

        with SessionLocal() as db:

            barrier.wait()

            try:

                result = record_approval_decision(
                    db=db,
                    workflow_id=workflow_id,
                    reviewer_id=reviewer_id,
                    reviewer_role="finance_manager",
                    decision=ApprovalDecision(
                        decision=decision_value,
                        comments="Concurrent audit test",
                    ),
                )

                return {
                    "result": "success",
                    "reviewer_id": reviewer_id,
                    "decision": result.status,
                }

            except ApprovalConflictError:

                return {
                    "result": "conflict",
                    "reviewer_id": reviewer_id,
                    "decision": decision_value,
                }

    try:

        with SessionLocal() as db:

            create_approval_request(
                db=db,
                workflow_id=workflow_id,
                document_id=11,
                extraction_id=8,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:

            first = executor.submit(
                submit_decision,
                "reviewer-a",
                "approved",
            )

            second = executor.submit(
                submit_decision,
                "reviewer-b",
                "rejected",
            )

            results = [
                first.result(),
                second.result(),
            ]

        successful = [
            item for item in results
            if item["result"] == "success"
        ]

        conflicts = [
            item for item in results
            if item["result"] == "conflict"
        ]

        assert len(successful) == 1
        assert len(conflicts) == 1

        winner = successful[0]

        print("SINGLE SUCCESSFUL DECISION: PASS")
        print("CONCURRENT CONFLICT PROTECTION: PASS")

        with SessionLocal() as db:

            approval = get_approval_request(
                db,
                workflow_id,
            )

            events = get_approval_audit_history(
                db,
                workflow_id,
            )

            assert len(events) == 2

            request_event = events[0]
            decision_event = events[1]

            assert request_event.event_type == (
                "approval_requested"
            )

            assert decision_event.event_type == (
                f"approval_{winner['decision']}"
            )

            assert decision_event.previous_status == "pending"

            assert decision_event.new_status == winner["decision"]

            assert decision_event.actor_id == winner["reviewer_id"]

            assert approval.status == winner["decision"]

            assert approval.reviewer_id == winner["reviewer_id"]

            assert approval.payment_authorized is False

            assert decision_event.details[
                "payment_authorized"
            ] is False

            assert all(
                event.approval_id == approval.approval_id
                for event in events
            )

            print("EXACTLY TWO AUDIT EVENTS: PASS")
            print("NO DUPLICATE DECISION AUDIT: PASS")
            print("AUDIT AND APPROVAL CONSISTENCY: PASS")
            print("WINNING REVIEWER VERIFIED: PASS")
            print("PAYMENT SAFETY: PASS")

            print("\nWinning decision:", winner["decision"])
            print("Winning reviewer:", winner["reviewer_id"])

    finally:

        with SessionLocal() as db:

            db.execute(
                delete(ApprovalAuditEvent).where(
                    ApprovalAuditEvent.workflow_id == workflow_id
                )
            )

            db.execute(
                delete(ApprovalRequest).where(
                    ApprovalRequest.workflow_id == workflow_id
                )
            )

            db.commit()

        print("\nTEMPORARY AUDIT DATA CLEANED UP")
