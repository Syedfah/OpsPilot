from sqlalchemy import (
    Index,
    text,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class ApprovalAuditEvent(Base):

    __tablename__ = "approval_audit_events"

    __table_args__ = (
        ForeignKeyConstraint(
            ["approval_id", "workflow_id"],
            [
                "approval_requests.approval_id",
                "approval_requests.workflow_id",
            ],
            name="fk_approval_audit_workflow",
        ),
        Index(
            "uq_approval_audit_request",
            "approval_id",
            unique=True,
            postgresql_where=text(
                "event_type = 'approval_requested'"
            ),
        ),
        Index(
            "uq_approval_audit_terminal_decision",
            "approval_id",
            unique=True,
            postgresql_where=text(
                "event_type IN "
                "('approval_approved', 'approval_rejected')"
            ),
        ),
        CheckConstraint(
            "event_type IN ("
            "'approval_requested', "
            "'approval_approved', "
            "'approval_rejected')",
            name="ck_approval_audit_event_type",
        ),
        CheckConstraint(
            "("
            "event_type = 'approval_requested' "
            "AND previous_status IS NULL "
            "AND new_status = 'pending'"
            ") OR ("
            "event_type = 'approval_approved' "
            "AND previous_status IS NOT NULL "
            "AND previous_status = 'pending' "
            "AND new_status = 'approved'"
            ") OR ("
            "event_type = 'approval_rejected' "
            "AND previous_status IS NOT NULL "
            "AND previous_status = 'pending' "
            "AND new_status = 'rejected'"
            ")",
            name="ck_approval_audit_status_transition",
        ),
    )

    event_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    approval_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )

    workflow_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    previous_status: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )

    new_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    actor_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    actor_role: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    details: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    created_at = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
