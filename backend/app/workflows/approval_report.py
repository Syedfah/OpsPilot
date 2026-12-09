from app.workflows.invoice_graph import aggregate_report

from app.workflows.native_state import NativeWorkflowState


def aggregate_approval_report(
    state: NativeWorkflowState,
) -> dict:

    report_state = dict(state)

    approval_status = state.get(
        "approval_status",
        "ineligible",
    )

    if (
        report_state.get("status") != "failed"
        and approval_status != "approved"
    ):

        report_state["status"] = "needs_review"

    result = aggregate_report(report_state)

    result["final_report"].update({
        "approval_required": True,
        "approval_status": approval_status,
        "approval": state.get("approval_result"),
        "approval_policy_hash": state.get(
            "approval_policy_hash"
        ),
        "approval_policy_document_id": state.get(
            "approval_policy_document_id"
        ),
        "payment_authorized": False,
        "advisory_only": True,
    })

    return result
