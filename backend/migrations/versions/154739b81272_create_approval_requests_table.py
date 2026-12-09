"""create approval requests table

Revision ID: 154739b81272
Revises: 26145e4c5ecf
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "154739b81272"

down_revision: Union[str, Sequence[str], None] = (
    "26145e4c5ecf"
)

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_table(
        "approval_requests",

        sa.Column(
            "approval_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "workflow_id",
            sa.String(100),
            nullable=False,
        ),

        sa.Column(
            "document_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "extraction_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "required_role",
            sa.String(50),
            nullable=False,
        ),

        sa.Column(
            "invoice_amount",
            sa.Numeric(12, 2),
            nullable=False,
        ),

        sa.Column(
            "currency",
            sa.String(3),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(20),
            server_default="pending",
            nullable=False,
        ),

        sa.Column(
            "reviewer_id",
            sa.String(100),
            nullable=True,
        ),

        sa.Column(
            "reviewer_role",
            sa.String(50),
            nullable=True,
        ),

        sa.Column(
            "comments",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.CheckConstraint(
            "invoice_amount > 0 "
            "AND invoice_amount < 'Infinity'::numeric",
            name="ck_approval_positive_amount",
        ),

        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_approval_status",
        ),

        sa.CheckConstraint(
            "required_role IN ("
            "'procurement_manager', "
            "'finance_manager', "
            "'finance_director')",
            name="ck_approval_required_role",
        ),

        sa.CheckConstraint(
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

        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.document_id"],
        ),

        sa.ForeignKeyConstraint(
            ["extraction_id"],
            ["invoice_extractions.extraction_id"],
        ),

        sa.PrimaryKeyConstraint("approval_id"),

        sa.UniqueConstraint("workflow_id"),
    )

    op.create_index(
        "ix_approval_requests_document_id",
        "approval_requests",
        ["document_id"],
        unique=False,
    )

    op.create_index(
        "ix_approval_requests_status",
        "approval_requests",
        ["status"],
        unique=False,
    )


def downgrade() -> None:

    op.drop_index(
        "ix_approval_requests_status",
        table_name="approval_requests",
    )

    op.drop_index(
        "ix_approval_requests_document_id",
        table_name="approval_requests",
    )

    op.drop_table("approval_requests")
