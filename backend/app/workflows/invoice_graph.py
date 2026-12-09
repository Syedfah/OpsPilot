from langgraph.graph import StateGraph, START, END

from app.workflows.state import InvoiceWorkflowState

from app.agents.document_agent import document_agent
from app.agents.extraction_agent import extraction_agent
from app.agents.validation_agent import validation_agent
from app.agents.policy_agent import policy_agent

from app.workflows.routing import (
    route_after_document,
    route_after_extraction,
    route_after_validation,
)


def aggregate_report(state: InvoiceWorkflowState) -> dict:

    status = state.get("status", "failed")

    if status == "processing":

        if (
            state.get("validation_result", {}).get("status")
            == "valid"
            and state.get("policy_result", {}).get("status")
            == "answered"
        ):
            status = "completed"
        else:
            status = "needs_review"

    if status not in {
        "completed",
        "needs_review",
        "failed",
    }:
        status = "failed"

    report = {
        "document_id": state.get("document_id"),
        "extraction_id": state.get("extraction_id"),
        "status": status,
        "extracted_data": state.get("extracted_data"),
        "validation": state.get("validation_result"),
        "policy": state.get("policy_result"),
        "completed_steps": (
            state.get("completed_steps", [])
            + ["report_aggregation"]
        ),
        "errors": state.get("errors", []),
        "payment_authorized": False,
        "advisory_only": True,
    }

    return {
        "status": status,
        "current_step": "report_aggregation",
        "completed_steps": ["report_aggregation"],
        "final_report": report,
        "payment_authorized": False,
    }


def build_invoice_graph():

    builder = StateGraph(InvoiceWorkflowState)

    builder.add_node("document", document_agent)
    builder.add_node("extract", extraction_agent)
    builder.add_node("validate", validation_agent)
    builder.add_node("policy", policy_agent)
    builder.add_node("report", aggregate_report)

    builder.add_edge(START, "document")

    builder.add_conditional_edges(
        "document",
        route_after_document,
        {
            "extract": "extract",
            "report": "report",
        },
    )

    builder.add_conditional_edges(
        "extract",
        route_after_extraction,
        {
            "validate": "validate",
            "report": "report",
        },
    )

    builder.add_conditional_edges(
        "validate",
        route_after_validation,
        {
            "policy": "policy",
            "report": "report",
        },
    )

    builder.add_edge("policy", "report")
    builder.add_edge("report", END)

    return builder.compile()


invoice_graph = build_invoice_graph()


def run_invoice_workflow(
    document_id: int,
    policy_document_id: int | None = None,
) -> dict:

    if document_id <= 0:
        raise ValueError("Invalid document ID.")

    if (
        policy_document_id is not None
        and policy_document_id <= 0
    ):
        raise ValueError("Invalid policy document ID.")

    initial_state: InvoiceWorkflowState = {
        "document_id": document_id,
        "policy_document_id": policy_document_id,
        "status": "pending",
        "current_step": "start",
        "completed_steps": [],
        "errors": [],
        "payment_authorized": False,
    }

    result = invoice_graph.invoke(initial_state)

    return result["final_report"]
