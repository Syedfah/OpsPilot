from uuid import uuid4

from app.persistence.native_runtime import (
    persistent_native_supervisor,
)

from app.services.memory_service import (
    get_department_preferences,
)


def native_workflow_config(thread_id: str) -> dict:

    if not thread_id or not thread_id.strip():

        raise ValueError("Thread ID is required.")

    return {
        "configurable": {
            "thread_id": thread_id,
        },
        "recursion_limit": 40,
    }


def start_native_workflow(
    document_id: int,
    policy_document_id: int,
    execution_mode: str | None = None,
    organization_id: str = "local",
    department_id: str = "finance",
) -> dict:

    if document_id <= 0 or policy_document_id <= 0:

        raise ValueError("Invalid document ID.")

    if execution_mode is None:

        preferences = get_department_preferences(
            organization_id,
            department_id,
        )

        execution_mode = preferences.execution_mode

    if execution_mode not in {
        "sequential", "parallel"
    }:

        raise ValueError("Invalid execution mode.")

    thread_id = str(uuid4())

    config = native_workflow_config(thread_id)

    initial_state = {
        "workflow_id": thread_id,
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

    with persistent_native_supervisor() as (
        graph,
        saver,
        store,
    ):

        graph.invoke(
            initial_state,
            config=config,
        )

        snapshot = graph.get_state(config)

        return serialize_snapshot(
            thread_id,
            snapshot,
        )


def serialize_snapshot(
    thread_id: str,
    snapshot,
) -> dict:

    state = snapshot.values

    return {
        "thread_id": thread_id,
        "document_id": state.get("document_id"),
        "policy_document_id": state.get(
            "policy_document_id"
        ),
        "execution_mode": state.get("execution_mode"),
        "status": state.get("status"),
        "current_step": state.get("current_step"),
        "completed_steps": state.get(
            "completed_steps", []
        ),
        "errors": state.get("errors", []),
        "node_metrics": state.get("node_metrics", []),
        "supervisor_decisions": state.get(
            "supervisor_decisions", []
        ),
        "next_nodes": list(snapshot.next),
        "final_report": state.get("final_report"),
        "payment_authorized": False,
        "advisory_only": True,
    }


def get_native_workflow_state(
    thread_id: str,
) -> dict:

    config = native_workflow_config(thread_id)

    with persistent_native_supervisor() as (
        graph,
        saver,
        store,
    ):

        snapshot = graph.get_state(config)

        if not snapshot.values:

            raise LookupError("Workflow thread not found.")

        return serialize_snapshot(
            thread_id,
            snapshot,
        )
