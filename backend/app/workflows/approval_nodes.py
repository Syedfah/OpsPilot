from app.database.connection import SessionLocal

from app.workflows.native_state import NativeWorkflowState

from app.services.approval_eligibility_service import (
    verify_approval_eligibility,
    ApprovalEligibilityError,
)

from app.services.approval_service import (
    create_approval_request,
)


def approval_eligibility_node(
    state: NativeWorkflowState,
) -> dict:

    if (
        state.get("status") != "processing"
        or state.get("validation_result", {}).get("status")
        != "valid"
        or state.get("policy_result", {}).get("status")
        != "answered"
        or state.get("errors")
    ):

        return {
            "status": "needs_review",
            "approval_status": "ineligible",
            "current_step": "approval_eligibility",
            "errors": [
                "Workflow analysis has not passed."
            ],
            "payment_authorized": False,
        }

    try:

        with SessionLocal() as db:

            result = verify_approval_eligibility(
                db=db,
                document_id=state["document_id"],
                extraction_id=state["extraction_id"],
                policy_document_id=state["policy_document_id"],
            )

        return {
            "approval_required": True,
            "approval_policy_hash": result["policy_hash"],
            "approval_policy_document_id": (
                result["policy_document_id"]
            ),
            "current_step": "approval_eligibility",
            "completed_steps": ["approval_eligibility"],
            "payment_authorized": False,
        }

    except ApprovalEligibilityError as exc:

        return {
            "status": "needs_review",
            "approval_status": "ineligible",
            "current_step": "approval_eligibility",
            "errors": [str(exc)],
            "payment_authorized": False,
        }


def approval_request_node(
    state: NativeWorkflowState,
) -> dict:

    if (
        state.get("approval_required") is not True
        or state.get("status") != "processing"
        or state.get("errors")
        or "approval_eligibility"
        not in state.get("completed_steps", [])
    ):

        return {
            "status": "needs_review",
            "approval_status": "ineligible",
            "errors": [
                "Approval eligibility is not established."
            ],
            "payment_authorized": False,
        }

    try:

        with SessionLocal() as db:

            eligibility = verify_approval_eligibility(
                db=db,
                document_id=state["document_id"],
                extraction_id=state["extraction_id"],
                policy_document_id=state["policy_document_id"],
            )

            if (
                eligibility["policy_hash"]
                != state.get("approval_policy_hash")
                or eligibility["policy_document_id"]
                != state.get("approval_policy_document_id")
            ):

                raise ApprovalEligibilityError(
                    "Approval policy version mismatch."
                )

            approval = create_approval_request(
                db=db,
                workflow_id=state["workflow_id"],
                document_id=state["document_id"],
                extraction_id=state["extraction_id"],
            )

        return {
            "approval_id": approval.approval_id,
            "approval_status": approval.status,
            "approval_result": approval.model_dump(
                mode="json"
            ),
            "current_step": "approval_request",
            "completed_steps": ["approval_request"],
            "payment_authorized": False,
        }

    except ApprovalEligibilityError as exc:

        return {
            "status": "needs_review",
            "approval_status": "ineligible",
            "errors": [str(exc)],
            "payment_authorized": False,
        }
