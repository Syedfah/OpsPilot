from langgraph.graph import StateGraph, START, END

from app.workflows.native_state import NativeWorkflowState
from app.workflows.monitoring import monitored_node

from app.agents.document_agent import document_agent
from app.agents.extraction_agent import extraction_agent
from app.agents.validation_agent import validation_agent
from app.agents.policy_agent import policy_agent


def route_document(state: NativeWorkflowState):

    if state.get("status") == "processing":
        return "extract"

    return "stop"


def validation_branch(state: NativeWorkflowState):

    result = validation_agent(state)

    status = result.pop("status", "failed")

    result.pop("current_step", None)
    result.pop("payment_authorized", None)

    return {
        **result,
        "validation_status": status,
    }


def policy_branch(state: NativeWorkflowState):

    result = policy_agent(state)

    status = result.pop("status", "failed")

    result.pop("current_step", None)
    result.pop("payment_authorized", None)

    return {
        **result,
        "policy_status": status,
    }


def build_native_document_graph():

    builder = StateGraph(NativeWorkflowState)

    builder.add_node(
        "process_document",
        monitored_node(
            "document_processing",
            document_agent,
        ),
    )

    builder.add_node(
        "extract_invoice",
        monitored_node(
            "invoice_extraction",
            extraction_agent,
        ),
    )

    builder.add_edge(START, "process_document")

    builder.add_conditional_edges(
        "process_document",
        route_document,
        {
            "extract": "extract_invoice",
            "stop": END,
        },
    )

    builder.add_edge("extract_invoice", END)

    return builder.compile()


def build_native_validation_graph():

    builder = StateGraph(NativeWorkflowState)

    builder.add_node(
        "validate_invoice",
        validation_branch,
    )

    builder.add_edge(START, "validate_invoice")
    builder.add_edge("validate_invoice", END)

    return builder.compile()


def build_native_policy_graph():

    builder = StateGraph(NativeWorkflowState)

    builder.add_node(
        "analyze_policy",
        policy_branch,
    )

    builder.add_edge(START, "analyze_policy")
    builder.add_edge("analyze_policy", END)

    return builder.compile()
