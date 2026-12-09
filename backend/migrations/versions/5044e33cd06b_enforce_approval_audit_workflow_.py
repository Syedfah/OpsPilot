"""enforce approval audit workflow integrity

Revision ID: 5044e33cd06b
Revises: ab820f161b60
Create Date: 2026-12-05 12:37:25.142095

"""

from typing import Sequence, Union

from alembic import op


revision: str = "5044e33cd06b"

down_revision: Union[str, Sequence[str], None] = "ab820f161b60"

branch_labels: Union[str, Sequence[str], None] = None

depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    op.create_unique_constraint(
        "uq_approval_id_workflow_id",
        "approval_requests",
        ["approval_id", "workflow_id"],
    )

    op.create_foreign_key(
        "fk_approval_audit_workflow",
        "approval_audit_events",
        "approval_requests",
        ["approval_id", "workflow_id"],
        ["approval_id", "workflow_id"],
    )

    op.drop_constraint(
        op.f("approval_audit_events_approval_id_fkey"),
        "approval_audit_events",
        type_="foreignkey",
    )


def downgrade() -> None:

    op.create_foreign_key(
        op.f("approval_audit_events_approval_id_fkey"),
        "approval_audit_events",
        "approval_requests",
        ["approval_id"],
        ["approval_id"],
    )

    op.drop_constraint(
        "fk_approval_audit_workflow",
        "approval_audit_events",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_approval_id_workflow_id",
        "approval_requests",
        type_="unique",
    )
