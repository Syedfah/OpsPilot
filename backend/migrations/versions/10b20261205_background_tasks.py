from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "10b20261205"
down_revision = "5044e33cd06b"
branch_labels = None
depends_on = None


def upgrade():

    op.create_table(
        "background_tasks",
        sa.Column("task_id", sa.String(36), primary_key=True),
        sa.Column("workflow_id", sa.String(100), nullable=False, unique=True),
        sa.Column("requested_by", sa.String(100), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column("result", JSONB(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("error", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed', 'needs_reconciliation')",
            name="ck_background_task_status",
        ),
        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_background_task_attempts",
        ),
    )

    op.create_index(
        "ix_background_tasks_requested_by",
        "background_tasks",
        ["requested_by"],
    )

    op.create_index(
        "ix_background_tasks_status",
        "background_tasks",
        ["status"],
    )

    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON background_tasks TO opspilot_app"
    )


def downgrade():

    op.drop_table("background_tasks")
