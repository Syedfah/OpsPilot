from uuid import uuid4

from langgraph.types import Command

from app.persistence.workflow_lock import (
    approval_workflow_lock,
)

from app.database.connection import SessionLocal

from app.persistence.approval_runtime import (
    persistent_approval_supervisor,
)

from app.services.native_workflow_service import (
    native_workflow_config,
    serialize_snapshot,
)

from app.services.approval_service import (
    get_approval_request,
    ApprovalConflictError,
)


def serialize_approval_snapshot(thread_id, snapshot):

    result = serialize_snapshot(
        thread_id,
        snapshot,
    )

    state = snapshot.values

    interrupts = []

    for task in snapshot.tasks:

        for item in task.interrupts:

            interrupts.append(item.value)

    result.update({
        "approval_required": True,
        "approval_id": state.get("approval_id"),
        "approval_status": state.get("approval_status"),
        "approval_result": state.get("approval_result"),
        "interrupts": interrupts,
        "payment_authorized": False,
    })

    if interrupts and "human_approval" in snapshot.next:

        result["status"] = "awaiting_approval"

    return result


def start_approval_workflow(
    document_id: int,
    policy_document_id: int,
    execution_mode: str = "sequential",
    thread_id: str | None = None,
) -> dict:

    if document_id <= 0 or policy_document_id <= 0:

        raise ValueError("Invalid document ID.")

    if execution_mode not in {
        "sequential", "parallel"
    }:

        raise ValueError("Invalid execution mode.")

    if thread_id is None:
        thread_id = f"approval-{uuid4()}"

    if not thread_id.startswith("approval-") or len(thread_id) > 100:
        raise ValueError("Invalid workflow ID.")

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
        "approval_required": True,
        "payment_authorized": False,
    }

    with persistent_approval_supervisor() as (
        graph, saver, store
    ):

        graph.invoke(
            initial_state,
            config=config,
        )

        snapshot = graph.get_state(config)

        return serialize_approval_snapshot(
            thread_id,
            snapshot,
        )


def verify_workflow_snapshot(thread_id, snapshot):

    if not snapshot.values:

        raise LookupError(
            "Approval workflow not found."
        )

    if (
        not thread_id.startswith("approval-")
        or snapshot.values.get("workflow_id") != thread_id
        or snapshot.values.get("approval_required") is not True
    ):

        raise ValueError(
            "Invalid approval workflow."
        )


def get_approval_workflow_state(
    thread_id: str,
) -> dict:

    config = native_workflow_config(thread_id)

    with persistent_approval_supervisor() as (
        graph, saver, store
    ):

        snapshot = graph.get_state(config)

        verify_workflow_snapshot(
            thread_id,
            snapshot,
        )

        return serialize_approval_snapshot(
            thread_id,
            snapshot,
        )


def resume_approval_workflow(
    thread_id: str,
) -> dict:

    with approval_workflow_lock(thread_id):

        return _resume_approval_workflow(thread_id)


def _resume_approval_workflow(
    thread_id: str,
) -> dict:

    config = native_workflow_config(thread_id)

    with persistent_approval_supervisor() as (
        graph, saver, store
    ):

        snapshot = graph.get_state(config)

        verify_workflow_snapshot(
            thread_id,
            snapshot,
        )

        if not snapshot.next:

            return serialize_approval_snapshot(
                thread_id,
                snapshot,
            )

        if tuple(snapshot.next) != ("human_approval",):

            raise ApprovalConflictError(
                "Workflow is not waiting for human approval."
            )

        if not any(
            task.interrupts
            for task in snapshot.tasks
        ):

            raise ApprovalConflictError(
                "Workflow has no active approval interrupt."
            )

        with SessionLocal() as db:

            approval = get_approval_request(
                db,
                thread_id,
            )

        if approval.status == "pending":

            raise ApprovalConflictError(
                "Human approval decision is still pending."
            )

        if (
            approval.approval_id
            != snapshot.values.get("approval_id")
            or approval.document_id
            != snapshot.values.get("document_id")
            or approval.extraction_id
            != snapshot.values.get("extraction_id")
        ):

            raise ApprovalConflictError(
                "Approval record does not match workflow."
            )

        graph.invoke(
            Command(resume="decision_recorded"),
            config=config,
        )

        snapshot = graph.get_state(config)

        return serialize_approval_snapshot(
            thread_id,
            snapshot,
        )
