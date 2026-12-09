from langgraph.types import interrupt

from app.database.connection import SessionLocal

from app.workflows.native_state import NativeWorkflowState

from app.services.approval_service import (
    get_approval_request,
)

from app.services.approval_eligibility_service import (
    verify_approval_eligibility,
    ApprovalEligibilityError,
)


def human_approval_node(
    state: NativeWorkflowState,
) -> dict:

    workflow_id = state["workflow_id"]

    def read_approval():

        with SessionLocal() as db:

            approval = get_approval_request(
                db,
                workflow_id,
            )

        if (
            approval.approval_id != state.get("approval_id")
            or approval.document_id != state.get("document_id")
            or approval.extraction_id != state.get("extraction_id")
        ):

            raise RuntimeError(
                "Approval record does not match workflow."
            )

        return approval

    if state.get("approval_status") not in {
        "pending", "approved", "rejected"
    }:

        raise RuntimeError(
            "Workflow has no valid approval request."
        )

    approval = read_approval()

    while True:

        interrupt({
            "type": "human_approval_required",
            "workflow_id": workflow_id,
            "approval_id": approval.approval_id,
            "document_id": approval.document_id,
            "invoice_amount": str(
                approval.invoice_amount
            ),
            "currency": approval.currency,
            "required_role": approval.required_role,
            "payment_authorized": False,
        })

        approval = read_approval()

        if approval.status in {
            "approved", "rejected"
        }:

            break

    result = {
        "approval_status": approval.status,
        "approval_result": approval.model_dump(
            mode="json"
        ),
        "current_step": "human_approval",
        "completed_steps": ["human_approval"],
        "payment_authorized": False,
    }

    if approval.status == "rejected":

        return {
            **result,
            "status": "needs_review",
        }

    try:

        with SessionLocal() as db:

            eligibility = verify_approval_eligibility(
                db=db,
                document_id=state["document_id"],
                extraction_id=state["extraction_id"],
                policy_document_id=state[
                    "policy_document_id"
                ],
            )

        if (
            eligibility["policy_hash"]
            != state.get("approval_policy_hash")
            or eligibility["policy_document_id"]
            != state.get("approval_policy_document_id")
            or eligibility["required_role"]
            != approval.required_role
            or eligibility["currency"]
            != approval.currency
        ):

            raise ApprovalEligibilityError(
                "Approval conditions have changed."
            )

        from decimal import Decimal

        if (
            Decimal(eligibility["invoice_amount"])
            != approval.invoice_amount
        ):

            raise ApprovalEligibilityError(
                "Approved invoice amount has changed."
            )

    except ApprovalEligibilityError as exc:

        return {
            **result,
            "status": "needs_review",
            "errors": [str(exc)],
        }

    return {
        **result,
        "status": "processing",
    }
