from app.models.approval_audit import ApprovalAuditEvent
import json
import secrets

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from unittest.mock import patch

from sqlalchemy import delete

from app.database.connection import SessionLocal
from app.models.approval import ApprovalRequest
from app.schemas.approval import ApprovalDecision

from app.security.reviewer_auth import hash_token

from app.services.approval_service import (
    create_approval_request,
    get_approval_request,
    ApprovalConflictError,
)

from app.services.authenticated_approval_service import (
    submit_authenticated_decision,
)


def test_concurrent_approval_decisions():

    workflow_id = f"concurrency-test-{uuid4()}"

    token_a = secrets.token_urlsafe(32)
    token_b = secrets.token_urlsafe(32)

    registry = {
        "concurrent-reviewer-a": {
            "role": "finance_manager",
            "token_hash": hash_token(token_a),
        },
        "concurrent-reviewer-b": {
            "role": "finance_manager",
            "token_hash": hash_token(token_b),
        },
    }

    barrier = Barrier(2)

    def submit_decision(token, status):

        with SessionLocal() as db:

            decision = ApprovalDecision(
                decision=status,
                comments=f"Concurrency test: {status}",
            )

            barrier.wait(timeout=10)

            try:

                result = submit_authenticated_decision(
                    db=db,
                    workflow_id=workflow_id,
                    token=token,
                    decision=decision,
                )

                return {
                    "outcome": "success",
                    "status": result.status,
                    "reviewer_id": result.reviewer_id,
                    "payment_authorized": (
                        result.payment_authorized
                    ),
                }

            except ApprovalConflictError:

                return {
                    "outcome": "conflict",
                    "status": status,
                }

    try:

        with patch.dict(
            "os.environ",
            {
                "OPSPILOT_REVIEWERS_JSON": (
                    json.dumps(registry)
                )
            },
        ):

            with SessionLocal() as db:

                approval = create_approval_request(
                    db,
                    workflow_id,
                    document_id=11,
                    extraction_id=8,
                )

                assert approval.status == "pending"

                print("\nPENDING APPROVAL CREATED")

            with ThreadPoolExecutor(
                max_workers=2
            ) as executor:

                future_a = executor.submit(
                    submit_decision,
                    token_a,
                    "approved",
                )

                future_b = executor.submit(
                    submit_decision,
                    token_b,
                    "rejected",
                )

                results = [
                    future_a.result(timeout=30),
                    future_b.result(timeout=30),
                ]

            successes = [
                result
                for result in results
                if result["outcome"] == "success"
            ]

            conflicts = [
                result
                for result in results
                if result["outcome"] == "conflict"
            ]

            assert len(successes) == 1
            assert len(conflicts) == 1

            winner = successes[0]

            print("CONCURRENT REQUESTS: 2")
            print("SUCCESSFUL DECISIONS: 1")
            print("CONFLICTING DECISIONS BLOCKED: 1")

            with SessionLocal() as db:

                final = get_approval_request(
                    db,
                    workflow_id,
                )

                assert final.status == winner["status"]

                assert (
                    final.reviewer_id
                    == winner["reviewer_id"]
                )

                assert final.decided_at is not None

                assert final.payment_authorized is False

                assert (
                    winner["payment_authorized"] is False
                )

                print(
                    f"FINAL STATUS: {final.status}"
                )

                print(
                    f"WINNING REVIEWER: {final.reviewer_id}"
                )

                print("DATABASE CONSISTENCY VERIFIED")
                print("PAYMENT AUTHORIZATION REMAINS FALSE")

    finally:

        with SessionLocal() as db:

            db.execute(
                delete(ApprovalAuditEvent).where(
                    ApprovalAuditEvent.workflow_id
                    == workflow_id
                )
            )

            db.execute(
                delete(ApprovalRequest).where(
                    ApprovalRequest.workflow_id
                    == workflow_id
                )
            )

            db.commit()

            print("TEMPORARY APPROVAL CLEANED UP")

    print("CONCURRENT APPROVAL TEST PASSED")
