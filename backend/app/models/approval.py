from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Numeric,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    func,
)

from app.database.connection import Base


class ApprovalRequest(Base):

    __tablename__ = "approval_requests"

    approval_id = Column(
        Integer,
        primary_key=True,
    )

    workflow_id = Column(
        String(100),
        nullable=False,
        unique=True,
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.document_id"),
        nullable=False,
        index=True,
    )

    extraction_id = Column(
        Integer,
        ForeignKey(
            "invoice_extractions.extraction_id"
        ),
        nullable=False,
    )

    required_role = Column(
        String(50),
        nullable=False,
    )

    invoice_amount = Column(
        Numeric(12, 2),
        nullable=False,
    )

    currency = Column(
        String(3),
        nullable=False,
    )

    status = Column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
        index=True,
    )

    reviewer_id = Column(
        String(100),
        nullable=True,
    )

    reviewer_role = Column(
        String(50),
        nullable=True,
    )

    comments = Column(
        Text,
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    decided_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (

        UniqueConstraint(
            "approval_id",
            "workflow_id",
            name="uq_approval_id_workflow_id",
        ),

        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_approval_status",
        ),

        CheckConstraint(
            "invoice_amount > 0 "
            "AND invoice_amount < 'Infinity'::numeric",
            name="ck_approval_positive_amount",
        ),

        CheckConstraint(
            "required_role IN ("
            "'procurement_manager', "
            "'finance_manager', "
            "'finance_director')",
            name="ck_approval_required_role",
        ),

        CheckConstraint(
            "("
            "status = 'pending' "
            "AND reviewer_id IS NULL "
            "AND reviewer_role IS NULL "
            "AND decided_at IS NULL"
            ") OR ("
            "status IN ('approved', 'rejected') "
            "AND reviewer_id IS NOT NULL "
            "AND reviewer_role IS NOT NULL "
            "AND decided_at IS NOT NULL"
            ")",
            name="ck_approval_decision_consistency",
        ),
    )
