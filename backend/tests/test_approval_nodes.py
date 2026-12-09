from app.models.approval_audit import ApprovalAuditEvent
from uuid import uuid4

from sqlalchemy import select, delete, func

from app.database.connection import SessionLocal
from app.models.approval import ApprovalRequest

from app.workflows.approval_nodes import (
    approval_eligibility_node,
    approval_request_node,
)


def make_state():

    return {
        "workflow_id": f"node-test-{uuid4()}",
        "document_id": 11,
        "extraction_id": 8,
        "policy_document_id": 8,
        "status": "processing",
        "validation_result": {
            "status": "valid",
        },
        "policy_result": {
            "status": "answered",
        },
        "completed_steps": [
            "document_processing",
            "invoice_extraction",
            "invoice_validation",
            "policy_analysis",
        ],
        "errors": [],
        "payment_authorized": False,
    }


def merge_state(state, update):

    merged = {**state, **update}

    for key in ("completed_steps", "errors"):

        merged[key] = (
            state.get(key, [])
            + update.get(key, [])
        )

    return merged


def test_eligible_workflow():

    state = make_state()

    result = approval_eligibility_node(state)

    assert result["approval_required"] is True
    assert result["approval_policy_hash"]
    assert result["approval_policy_document_id"] == 8
    assert result["payment_authorized"] is False

    assert (
        "approval_eligibility"
        in result["completed_steps"]
    )


def test_failed_validation_blocks_approval():

    state = make_state()

    state["validation_result"] = {
        "status": "needs_review",
    }

    result = approval_eligibility_node(state)

    assert result["status"] == "needs_review"
    assert result["approval_status"] == "ineligible"


def test_insufficient_policy_evidence():

    state = make_state()

    state["policy_result"] = {
        "status": "insufficient_evidence",
    }

    result = approval_eligibility_node(state)

    assert result["approval_status"] == "ineligible"


def test_unapproved_policy():

    state = make_state()

    state["policy_document_id"] = 999999

    result = approval_eligibility_node(state)

    assert result["approval_status"] == "ineligible"


def test_request_without_eligibility():

    state = make_state()

    result = approval_request_node(state)

    assert result["approval_status"] == "ineligible"


def test_policy_hash_mismatch():

    state = make_state()

    state = merge_state(
        state,
        approval_eligibility_node(state),
    )

    state["approval_policy_hash"] = "invalid-hash"

    result = approval_request_node(state)

    assert result["approval_status"] == "ineligible"


def test_idempotent_approval_request():

    state = make_state()

    workflow_id = state["workflow_id"]

    try:

        state = merge_state(
            state,
            approval_eligibility_node(state),
        )

        first = approval_request_node(state)

        second = approval_request_node(state)

        assert first["approval_status"] == "pending"
        assert second["approval_status"] == "pending"

        assert (
            first["approval_id"]
            == second["approval_id"]
        )

        assert first["payment_authorized"] is False
        assert second["payment_authorized"] is False

        assert (
            first["approval_result"]["required_role"]
            == "finance_manager"
        )

        with SessionLocal() as db:

            count = db.scalar(
                select(func.count())
                .select_from(ApprovalRequest)
                .where(
                    ApprovalRequest.workflow_id
                    == workflow_id
                )
            )

            assert count == 1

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
