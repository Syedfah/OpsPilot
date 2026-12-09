import time

from uuid import uuid4
from typing import Literal

from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

from app.workflows.supervisor_state import SupervisorState
from app.workflows.monitoring import log_event, monitored_node
from app.workflows.parallel import execute_parallel_branches
from app.workflows.invoice_graph import aggregate_report

from app.workflows.subgraphs.document_graph import document_graph
from app.workflows.subgraphs.validation_graph import validation_graph
from app.workflows.subgraphs.policy_graph import policy_graph


def supervisor(
    state: SupervisorState,
) -> Command[
    Literal[
        "document_intelligence",
        "validation",
        "policy_intelligence",
        "parallel_analysis",
        "report",
    ]
]:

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
        "supervisor_decision",
        workflow_id=state.get("workflow_id"),
        document_id=state.get("document_id"),
        target=target,
        status=status,
        execution_mode=mode,
    )

    return Command(
        update={"supervisor_decisions": [target]},
        goto=target,
    )


def execute_subgraph(graph, state):

    reducer_fields = {
        "completed_steps",
        "errors",
        "node_metrics",
        "supervisor_decisions",
    }

    child_input = dict(state)

    for field in reducer_fields:
        child_input[field] = []

    result = graph.invoke(child_input)

    updates = {}

    for key, value in result.items():

        if key in reducer_fields:
            updates[key] = value

        elif key == "status" or key not in state or value != state[key]:
            updates[key] = value

    return updates


def document_subgraph_node(state: SupervisorState):

    return execute_subgraph(document_graph, state)


def validation_subgraph_node(state: SupervisorState):

    return execute_subgraph(validation_graph, state)


def policy_subgraph_node(state: SupervisorState):

    return execute_subgraph(policy_graph, state)


def parallel_analysis_node(state: SupervisorState):

    started = time.perf_counter()

    log_event(
        "parallel_analysis_started",
        workflow_id=state.get("workflow_id"),
        document_id=state.get("document_id"),
    )

    result = execute_parallel_branches(
        state,
        validation_subgraph_node,
        policy_subgraph_node,
    )

    log_event(
        "parallel_analysis_finished",
        workflow_id=state.get("workflow_id"),
        document_id=state.get("document_id"),
        status=result["status"],
        duration_seconds=round(
            time.perf_counter() - started, 4
        ),
    )

    return result


def build_supervisor_graph(checkpointer=None, store=None):

    builder = StateGraph(SupervisorState)

    builder.add_node("supervisor", supervisor)

    builder.add_node(
        "document_intelligence",
        document_subgraph_node,
    )

    builder.add_node(
        "validation",
        validation_subgraph_node,
    )

    builder.add_node(
        "policy_intelligence",
        policy_subgraph_node,
    )

    builder.add_node(
        "parallel_analysis",
        parallel_analysis_node,
    )

    builder.add_node(
        "report",
        monitored_node(
            "report_aggregation",
            aggregate_report,
        ),
    )

    builder.add_edge(START, "supervisor")

    for node in [
        "document_intelligence",
        "validation",
        "policy_intelligence",
        "parallel_analysis",
    ]:

        builder.add_edge(node, "supervisor")

    builder.add_edge("report", END)

    return builder.compile(checkpointer=checkpointer, store=store)


supervisor_graph = build_supervisor_graph()


def run_supervised_workflow(
    document_id: int,
    policy_document_id: int | None = None,
    execution_mode: Literal[
        "sequential", "parallel"
    ] = "sequential",
):

    if document_id <= 0:
        raise ValueError("Invalid document ID.")

    if (
        policy_document_id is not None
        and policy_document_id <= 0
    ):
        raise ValueError("Invalid policy document ID.")

    if execution_mode not in {
        "sequential", "parallel"
    }:
        raise ValueError("Invalid execution mode.")

    workflow_id = str(uuid4())
    started = time.perf_counter()

    log_event(
        "workflow_started",
        workflow_id=workflow_id,
        document_id=document_id,
        execution_mode=execution_mode,
    )

    initial_state: SupervisorState = {
        "workflow_id": workflow_id,
        "document_id": document_id,
        "policy_document_id": policy_document_id,
        "execution_mode": execution_mode,
        "status": "pending",
        "current_step": "start",
        "completed_steps": [],
        "errors": [],
        "node_metrics": [],
        "supervisor_decisions": [],
        "payment_authorized": False,
    }

    try:

        result = supervisor_graph.invoke(
            initial_state,
            config={"recursion_limit": 25},
        )

        report = {
            **result["final_report"],
            "workflow_id": workflow_id,
            "execution_mode": execution_mode,
            "node_metrics": result.get("node_metrics", []),
            "supervisor_decisions": result.get(
                "supervisor_decisions", []
            ),
            "execution_time_seconds": round(
                time.perf_counter() - started, 4
            ),
            "payment_authorized": False,
            "advisory_only": True,
        }

    except Exception as exc:

        log_event(
            "workflow_failed",
            workflow_id=workflow_id,
            error_type=type(exc).__name__,
        )

        raise

    log_event(
        "workflow_finished",
        workflow_id=workflow_id,
        status=report["status"],
        duration_seconds=report["execution_time_seconds"],
    )

    return report


