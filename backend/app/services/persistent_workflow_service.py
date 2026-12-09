from uuid import uuid4

from app.persistence.runtime import persistent_supervisor


def create_thread_id() -> str:

    return str(uuid4())


def workflow_config(thread_id: str) -> dict:

    if not thread_id or not thread_id.strip():

        raise ValueError("Thread ID is required.")

    return {
        "configurable": {
            "thread_id": thread_id,
        },
        "recursion_limit": 25,
    }


def start_persistent_workflow(
    document_id: int,
    policy_document_id: int,
    execution_mode: str = "sequential",
) -> dict:

    if document_id <= 0:

        raise ValueError("Invalid document ID.")

    if policy_document_id <= 0:

        raise ValueError("Invalid policy document ID.")

    if execution_mode not in {
        "sequential", "parallel"
    }:

        raise ValueError("Invalid execution mode.")

    thread_id = create_thread_id()

    config = workflow_config(thread_id)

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

    with persistent_supervisor() as (
        graph,
        checkpointer,
        store,
    ):

        result = graph.invoke(
            initial_state,
            config=config,
        )

        snapshot = graph.get_state(config)

        return {
            "thread_id": thread_id,
            "status": result.get("status"),
            "final_report": result.get("final_report"),
            "completed_steps": result.get(
                "completed_steps", []
            ),
            "node_metrics": result.get(
                "node_metrics", []
            ),
            "supervisor_decisions": result.get(
                "supervisor_decisions", []
            ),
            "next_nodes": list(snapshot.next),
            "payment_authorized": False,
        }


def get_persistent_workflow_state(
    thread_id: str,
) -> dict:

    config = workflow_config(thread_id)

    with persistent_supervisor() as (
        graph,
        checkpointer,
        store,
    ):

        snapshot = graph.get_state(config)

        if not snapshot.values:

            raise LookupError("Workflow thread not found.")

        state = snapshot.values

        return {
            "thread_id": thread_id,
            "workflow_id": state.get("workflow_id"),
            "document_id": state.get("document_id"),
            "status": state.get("status"),
            "current_step": state.get("current_step"),
            "completed_steps": state.get(
                "completed_steps", []
            ),
            "errors": state.get("errors", []),
            "next_nodes": list(snapshot.next),
            "final_report": state.get("final_report"),
            "payment_authorized": False,
        }
