from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.approval import ApprovalRequest
from app.models.approval_audit import ApprovalAuditEvent


def record_approval_audit_event(
    db: Session,
    approval: ApprovalRequest,
    event_type: str,
    previous_status: str | None,
    actor_id: str,
    actor_role: str,
    details: dict | None = None,
) -> ApprovalAuditEvent:

    transitions = {
        "approval_requested": (None, "pending"),
        "approval_approved": ("pending", "approved"),
        "approval_rejected": ("pending", "rejected"),
    }

    if event_type not in transitions:
        raise ValueError("Unsupported approval audit event.")

    expected_previous, expected_new = transitions[event_type]

    if previous_status != expected_previous:
        raise ValueError("Invalid previous approval status.")

    if approval.status != expected_new:
        raise ValueError("Invalid new approval status.")

    if not actor_id.strip() or not actor_role.strip():
        raise ValueError("Audit actor information is required.")

    event = ApprovalAuditEvent(
        approval_id=approval.approval_id,
        workflow_id=approval.workflow_id,
        event_type=event_type,
        previous_status=previous_status,
        new_status=approval.status,
        actor_id=actor_id,
        actor_role=actor_role,
        details=details or {},
    )

    db.add(event)
    db.flush()

    return event


def get_approval_audit_history(
    db: Session,
    workflow_id: str,
) -> list[ApprovalAuditEvent]:

    if not workflow_id.strip():
        raise ValueError("Workflow ID is required.")

    statement = (
        select(ApprovalAuditEvent)
        .where(
            ApprovalAuditEvent.workflow_id == workflow_id
        )
        .order_by(ApprovalAuditEvent.event_id)
    )

    return list(db.scalars(statement).all())
