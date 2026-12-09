from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

from app.workflows.native_state import NativeWorkflowState

from app.workflows.native_supervisor import (
    native_supervisor,
    apply_validation,
    apply_policy,
    apply_parallel,
)

from app.workflows.native_document import (
    build_native_document,
)

from app.workflows.isolated_subgraphs import (
    build_isolated_validation_graph,
    build_isolated_policy_graph,
)

from app.workflows.native_parallel import (
    build_native_parallel_graph,
)

from app.workflows.approval_nodes import (
    approval_eligibility_node,
    approval_request_node,
)

from app.workflows.approval_interrupt import (
    human_approval_node,
)

from app.workflows.approval_report import (
    aggregate_approval_report,
)

from app.workflows.monitoring import monitored_node


def approval_supervisor(state: NativeWorkflowState):

    command = native_supervisor(state)

    if (
        command.goto == "report"
        and state.get("status") == "processing"
    ):

        return Command(
            update={
                "supervisor_decisions": [
                    "approval_eligibility"
                ]
            },
            goto="approval_eligibility",
        )

    return command


def route_after_eligibility(state):

    if (
        state.get("approval_required") is True
        and state.get("status") == "processing"
        and not state.get("errors")
    ):

        return "approval_request"

    return "report"


def route_after_request(state):

    if (
        state.get("approval_status") in {
            "pending", "approved", "rejected"
        }
        and state.get("approval_id")
        and state.get("status") == "processing"
        and not state.get("errors")
    ):

        return "human_approval"

    return "report"


def build_approval_supervisor(
    checkpointer=None,
    store=None,
):

    if checkpointer is None:

        raise ValueError(
            "Approval workflow requires a checkpointer."
        )

    builder = StateGraph(NativeWorkflowState)

    builder.add_node(
        "supervisor",
        approval_supervisor,
        destinations=(
            "document_intelligence",
            "validation",
            "policy_intelligence",
            "parallel_analysis",
            "approval_eligibility",
            "report",
        ),
    )

    builder.add_node(
        "document_intelligence",
        build_native_document(),
    )

    builder.add_node(
        "validation",
        build_isolated_validation_graph(),
    )

    builder.add_node(
        "policy_intelligence",
        build_isolated_policy_graph(),
    )

    builder.add_node(
        "parallel_analysis",
        build_native_parallel_graph(
            restrict_output=True
        ),
    )

    builder.add_node(
        "apply_validation",
        apply_validation,
    )

    builder.add_node(
        "apply_policy",
        apply_policy,
    )

    builder.add_node(
        "apply_parallel",
        apply_parallel,
    )

    builder.add_node(
        "approval_eligibility",
        monitored_node(
            "approval_eligibility",
            approval_eligibility_node,
        ),
        input_schema=NativeWorkflowState,
    )

    builder.add_node(
        "approval_request",
        monitored_node(
            "approval_request",
            approval_request_node,
        ),
        input_schema=NativeWorkflowState,
    )

    builder.add_node(
        "human_approval",
        human_approval_node,
    )

    builder.add_node(
        "report",
        monitored_node(
            "report_aggregation",
            aggregate_approval_report,
        ),
        input_schema=NativeWorkflowState,
    )

    builder.add_edge(START, "supervisor")

    builder.add_edge(
        "document_intelligence",
        "supervisor",
    )

    builder.add_edge(
        "validation",
        "apply_validation",
    )

    builder.add_edge(
        "policy_intelligence",
        "apply_policy",
    )

    builder.add_edge(
        "parallel_analysis",
        "apply_parallel",
    )

    builder.add_edge(
        "apply_validation",
        "supervisor",
    )

    builder.add_edge(
        "apply_policy",
        "supervisor",
    )

    builder.add_edge(
        "apply_parallel",
        "supervisor",
    )

    builder.add_conditional_edges(
        "approval_eligibility",
        route_after_eligibility,
        {
            "approval_request": "approval_request",
            "report": "report",
        },
    )

    builder.add_conditional_edges(
        "approval_request",
        route_after_request,
        {
            "human_approval": "human_approval",
            "report": "report",
        },
    )

    builder.add_edge(
        "human_approval",
        "report",
    )

    builder.add_edge("report", END)

    return builder.compile(
        checkpointer=checkpointer,
        store=store,
    )
