from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

from app.workflows.native_state import NativeWorkflowState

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

from app.workflows.monitoring import (
    monitored_node,
    log_event,
)

from app.workflows.invoice_graph import aggregate_report


def native_supervisor(
    state: NativeWorkflowState,
) -> Command[Literal[
    "document_intelligence",
    "validation",
    "policy_intelligence",
    "parallel_analysis",
    "report",
]]:

    status = state.get("status", "pending")

    completed = state.get("completed_steps", [])

    mode = state.get("execution_mode", "sequential")

    if status in {"failed", "needs_review"}:

        target = "report"

    elif "invoice_extraction" not in completed:

        target = "document_intelligence"

    elif (
        mode == "parallel"
        and "invoice_validation" not in completed
        and "policy_analysis" not in completed
    ):

        target = "parallel_analysis"

    elif "invoice_validation" not in completed:

        target = "validation"

    elif "policy_analysis" not in completed:

        target = "policy_intelligence"

    else:

        target = "report"

    log_event(
        "native_supervisor_decision",
        workflow_id=state.get("workflow_id"),
        document_id=state.get("document_id"),
        target=target,
        status=status,
    )

    return Command(
        update={
            "supervisor_decisions": [target]
        },
        goto=target,
    )


def apply_validation(state: NativeWorkflowState):

    result = dict(
        state.get("validation_output") or {}
    )

    if not result:

        return {
            "status": "failed",
            "errors": ["Missing validation output."],
            "payment_authorized": False,
        }

    if (
        result.get("status") == "processing"
        and (
            result.get(
                "validation_result", {}
            ).get("status") != "valid"
            or result.get("errors")
        )
    ):

        result["status"] = "needs_review"

    return {
        **result,
        "payment_authorized": False,
    }


def apply_policy(state: NativeWorkflowState):

    result = dict(
        state.get("policy_output") or {}
    )

    if not result:

        return {
            "status": "failed",
            "errors": ["Missing policy output."],
            "payment_authorized": False,
        }

    if (
        result.get("status") == "processing"
        and (
            result.get(
                "policy_result", {}
            ).get("status") != "answered"
            or result.get("errors")
        )
    ):

        result["status"] = "needs_review"

    return {
        **result,
        "payment_authorized": False,
    }


def apply_parallel(state: NativeWorkflowState):

    result = state.get("analysis_output")

    if not result:

        return {
            "status": "failed",
            "errors": ["Missing parallel output."],
            "payment_authorized": False,
        }

    return {
        **result,
        "payment_authorized": False,
    }


def build_native_supervisor(
    checkpointer=None,
    store=None,
):

    builder = StateGraph(NativeWorkflowState)

    builder.add_node(
        "supervisor",
        native_supervisor,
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
        "report",
        monitored_node(
            "report_aggregation",
            aggregate_report,
        ),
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

    builder.add_edge("report", END)

    return builder.compile(
        checkpointer=checkpointer,
        store=store,
    )
